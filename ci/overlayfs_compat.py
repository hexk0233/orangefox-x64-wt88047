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

print("overlayfs 3.10 compat patch applied")
