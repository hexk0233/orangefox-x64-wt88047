#!/usr/bin/env python3
"""Rewrite Linux 3.18 fs/overlayfs calls to the 3.10 compat helpers."""
import sys, io, os

root = sys.argv[1] if len(sys.argv) > 1 else "fs/overlayfs"

def patch(fn, subs):
    p = os.path.join(root, fn)
    s = io.open(p, encoding="utf-8").read()
    for old, new in subs:
        if old not in s:
            print("MISS", fn, repr(old[:60]))
            raise SystemExit(1)
        s = s.replace(old, new)
    io.open(p, "w", encoding="utf-8").write(s)
    print("ok", fn)

patch("overlayfs.h", [
    ("#include <linux/kernel.h>\n",
     "#include <linux/kernel.h>\n#include \"overlayfs_compat.h\"\n"),
    ("int err = vfs_unlink(dir, dentry, NULL);",
     "int err = ovl310_vfs_unlink(dir, dentry);"),
    ("int err = vfs_link(old_dentry, dir, new_dentry, NULL);",
     "int err = ovl310_vfs_link(old_dentry, dir, new_dentry);"),
    ("err = vfs_rename(olddir, olddentry, newdir, newdentry, NULL, flags);",
     "err = ovl310_vfs_rename(olddir, olddentry, newdir, newdentry, flags);"),
    ("int err = vfs_whiteout(dir, dentry);",
     "int err = ovl310_vfs_whiteout(dir, dentry);"),
])

patch("dir.c", [
    ("err = vfs_unlink(dir, upper, NULL);",
     "err = ovl310_vfs_unlink(dir, upper);"),
    ("err = vfs_rename(old_upperdir->d_inode, olddentry,\n\t\t\t\t new_upperdir->d_inode, newdentry,\n\t\t\t\t NULL, flags);",
     "err = ovl310_vfs_rename(old_upperdir->d_inode, olddentry,\n\t\t\t\t new_upperdir->d_inode, newdentry, flags);"),
])

patch("super.c", [
    ("clone_private_mount(&upperpath)", "ovl310_clone_private_mount(&upperpath)"),
    ("clone_private_mount(&lowerpath)", "ovl310_clone_private_mount(&lowerpath)"),
])


# --- dir.c: rename2/flags/check_sticky ---
p = os.path.join(root, "dir.c")
s = io.open(p, encoding="utf-8").read()
for old, new in [
    ("\t.rename2\t= ovl_rename2,", "\t.rename\t= ovl310_dir_rename,"),
    ("if (check_sticky(dir, inode))", "if (ovl310_check_sticky(dir, inode))"),
]:
    if old not in s:
        print("MISS dir.c", repr(old)); raise SystemExit(1)
    s = s.replace(old, new)
anchor = "const struct inode_operations ovl_dir_inode_operations = {"
if anchor not in s:
    print("MISS dir.c ops anchor"); raise SystemExit(1)
wrap = ("static int ovl310_dir_rename(struct inode *old_dir, struct dentry *old_dentry,\n"
        "\t\t\t     struct inode *new_dir, struct dentry *new_dentry)\n"
        "{\n"
        "\treturn ovl_rename2(old_dir, old_dentry, new_dir, new_dentry, 0);\n"
        "}\n\n")
if "ovl310_dir_rename(struct inode" not in s:
    s = s.replace(anchor, wrap + anchor)
io.open(p, "w", encoding="utf-8").write(s)
print("ok dir.c")


# --- generic: notify_change(dentry, attr, NULL) -> notify_change(dentry, attr) ---
import re as _re
for fn in sorted(os.listdir(root)):
    if not fn.endswith(".c"):
        continue
    q = os.path.join(root, fn)
    d = io.open(q, encoding="utf-8").read()
    d2, n = _re.subn(r"notify_change\(([^(),]+), ([^(),]+), NULL\)",
                     r"notify_change(\1, \2)", d)
    if n:
        io.open(q, "w", encoding="utf-8").write(d2)
        print("notify_change x%d in %s" % (n, fn))

print("overlayfs 3.10 compat patch applied")

# --- inode.c ---
p = os.path.join(root, "inode.c")
s = io.open(p, encoding="utf-8").read()
if "notify_change(upperdentry, attr, NULL)" not in s:
    print("MISS inode.c notify_change"); raise SystemExit(1)
s = s.replace("notify_change(upperdentry, attr, NULL)",
              "notify_change(upperdentry, attr)")
s = s.replace("__inode_permission(realinode, mask)",
              "inode_permission(realinode, mask)")
# drop .dentry_open ops member + its implementation (3.10 inode_operations has no such slot)
if ".dentry_open\t= ovl_dentry_open," not in s:
    print("MISS inode.c dentry_open member"); raise SystemExit(1)
s = s.replace("\t.dentry_open\t= ovl_dentry_open,\n", "")
i = s.find("static int ovl_dentry_open(")
if i < 0:
    print("MISS inode.c ovl_dentry_open def"); raise SystemExit(1)
j = s.find("\n}\n", i)
if j < 0:
    print("MISS inode.c ovl_dentry_open end"); raise SystemExit(1)
s = s[:i] + s[j + 3:]
io.open(p, "w", encoding="utf-8").write(s)
print("ok inode.c")

# --- fs/open.c: add vfs_open() helper right after do_dentry_open() ---
fsroot = sys.argv[2] if len(sys.argv) > 2 else "fs"
op = os.path.join(fsroot, "open.c")
if not os.path.isfile(op):
    op = "fs/open.c"
t = io.open(op, encoding="utf-8").read()
if "int vfs_open(const struct path *path" not in t:
    k = t.find("static int do_dentry_open(struct file *f,")
    if k < 0:
        print("MISS open.c do_dentry_open"); raise SystemExit(1)
    # find end of function by brace matching starting at the opening brace
    b = t.find("{", k)
    depth = 0
    e = b
    while e < len(t):
        if t[e] == "{":
            depth += 1
        elif t[e] == "}":
            depth -= 1
            if depth == 0:
                break
        e += 1
    helper = ("\n\nint vfs_open(const struct path *path, struct file *file,\n"
              "\t\tconst struct cred *cred)\n"
              "{\n"
              "\tint error;\n\n"
              "\tfile->f_path = *path;\n"
              "\terror = do_dentry_open(file, NULL, cred);\n"
              "\tif (error)\n"
              "\t\treturn error;\n"
              "\treturn 0;\n"
              "}\n")
    t = t[:e + 1] + helper + t[e + 1:]
    io.open(op, "w", encoding="utf-8").write(t)
    print("ok open.c vfs_open added")
else:
    print("skip open.c (already has vfs_open)")
