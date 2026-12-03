import sys
root = sys.argv[1]

def rd(p):
    return open(root + "/" + p).read()

def wr(p, s):
    open(root + "/" + p, "w").write(s)

# make the vfs_read hook callable from fs/read_write.c (CONFIG_KSU is NOT set by kconfig here,
# so every hook call site is injected unconditionally)
p = "drivers/kernelsu/ksud.c"
s = rd(p)
if "static int ksu_handle_vfs_read" in s:
    s = s.replace("static int ksu_handle_vfs_read", "int ksu_handle_vfs_read", 1)
    wr(p, s)
    print("exported ksu_handle_vfs_read")

# 1) fs/read_write.c : init reads atrace.rc -> inject ksud.rc
p = "fs/read_write.c"
s = rd(p)
anchor = "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n"
if "ksu_handle_vfs_read" not in s:
    assert anchor in s, "vfs_read anchor missing"
    s = s.replace(anchor, anchor +
        "extern int ksu_handle_vfs_read(struct file **file_ptr, char __user **buf_ptr, size_t *count_ptr, loff_t **pos);\n"
        "\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n", 1)
    wr(p, s)
    print("patched fs/read_write.c")

# 2) fs/exec.c : 3.10 takes const char* , wrap it into a temporary struct filename
p = "fs/exec.c"
s = rd(p)
anchor = "static int do_execve_common(const char *filename,"
i = s.find(anchor)
assert i > 0, "do_execve_common anchor missing"
brace = s.find("{\n", i)
if "ksu_handle_execveat_ksud" not in s:
    inject = (
        "\t{\n"
        "\t\textern int ksu_handle_execveat_ksud(int *fd, struct filename **filename_ptr, struct user_arg_ptr *argv, struct user_arg_ptr *envp, int *flags);\n"
        "\t\tstruct filename ksu_fn;\n"
        "\t\tstruct filename *ksu_fnp = &ksu_fn;\n"
        "\t\tmemset(&ksu_fn, 0, sizeof(ksu_fn));\n"
        "\t\tksu_fn.name = filename;\n"
        "\t\tksu_handle_execveat_ksud(NULL, &ksu_fnp, &argv, &envp, NULL);\n"
        "\t}\n")
    s = s[:brace+2] + inject + s[brace+2:]
    wr(p, s)
    print("patched fs/exec.c")

# 3.10 has no d_is_reg(); ksud.c only uses it on file->f_path.dentry
p = "drivers/kernelsu/ksud.c"
s = rd(p)
if "d_is_reg(" in s:
    s = s.replace("d_is_reg(file->f_path.dentry)", "S_ISREG(file->f_path.dentry->d_inode->i_mode)")
    wr(p, s)
    print("patched d_is_reg -> S_ISREG")
print("inline310b done")
