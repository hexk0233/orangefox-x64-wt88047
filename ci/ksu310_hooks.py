#!/usr/bin/env python3
import os, sys
root = sys.argv[1] if len(sys.argv) > 1 else "."

def sub(path, old, new, tag):
    p = os.path.join(root, path)
    s = open(p).read()
    n = s.count(old)
    if n != 1:
        print("HOOK FAIL", tag, path, "count", n)
        sys.exit(1)
    open(p, "w").write(s.replace(old, new))
    print("HOOK OK", tag, path)

INC_FILE = "#include <linux/file.h>\n"
def inc_block(hdr):
    return INC_FILE + "#ifdef CONFIG_KSU\n#include \"../drivers/kernelsu/" + hdr + "\"\n#endif\n"

sub("fs/exec.c", INC_FILE, inc_block("sucompat.h"), "exec-inc")
sub("fs/exec.c",
    "\tconst struct cred *cred = current_cred();\n\tbool is_su;\n",
    "\tconst struct cred *cred = current_cred();\n\tbool is_su;\n#ifdef CONFIG_KSU\n\tksu_legacy_execve_sucompat(&filename, NULL, NULL);\n#endif\n",
    "exec-sucompat")

sub("fs/open.c", INC_FILE, inc_block("sucompat.h"), "open-inc")
sub("fs/open.c",
    "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)\n{\n",
    "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)\n{\n#ifdef CONFIG_KSU\n\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n#endif\n",
    "faccessat")

sub("fs/stat.c", INC_FILE, inc_block("sucompat.h"), "stat-inc")
sub("fs/stat.c",
    "int vfs_fstatat(int dfd, const char __user *filename, struct kstat *stat,\n\t\tint flag)\n{\n",
    "int vfs_fstatat(int dfd, const char __user *filename, struct kstat *stat,\n\t\tint flag)\n{\n#ifdef CONFIG_KSU\n\tksu_handle_stat(&dfd, &filename, &flag);\n#endif\n",
    "fstatat")

sub("fs/read_write.c", INC_FILE, inc_block("ksud.h"), "rw-inc")
sub("fs/read_write.c",
    "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n",
    "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n#ifdef CONFIG_KSU\n\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n#endif\n",
    "vfs_read")

SEC = "security/security.c"
sub(SEC, "#include <net/flow.h>\n",
    "#include <net/flow.h>\n#ifdef CONFIG_KSU\n#include \"../drivers/kernelsu/core_hook.h\"\n#endif\n", "sec-inc")
sub(SEC, "\tret = security_ops->bprm_check_security(bprm);\n",
    "\tret = security_ops->bprm_check_security(bprm);\n#ifdef CONFIG_KSU\n\tret = ksu_bprm_check(bprm);\n#endif\n", "bprm_check")
sub(SEC, "\treturn security_ops->inode_rename(old_dir, old_dentry,\n\t\t\t\t\t   new_dir, new_dentry);\n",
    "#ifdef CONFIG_KSU\n\tksu_handle_rename(old_dentry, new_dentry);\n#endif\n\treturn security_ops->inode_rename(old_dir, old_dentry,\n\t\t\t\t\t   new_dir, new_dentry);\n", "inode_rename")
sub(SEC, "\treturn security_ops->inode_permission(inode, mask);\n",
    "#ifdef CONFIG_KSU\n\t{ int ksu_ret = ksu_inode_permission(inode, mask); if (ksu_ret) return ksu_ret; }\n#endif\n\treturn security_ops->inode_permission(inode, mask);\n", "inode_permission")
sub(SEC, "\treturn security_ops->task_fix_setuid(new, old, flags);\n",
    "#ifdef CONFIG_KSU\n\t{ int ksu_ret = ksu_handle_setuid(new, old); if (ksu_ret) return ksu_ret; }\n#endif\n\treturn security_ops->task_fix_setuid(new, old, flags);\n", "task_fix_setuid")
sub(SEC, "\treturn security_ops->task_prctl(option, arg2, arg3, arg4, arg5);\n",
    "#ifdef CONFIG_KSU\n\t{ int ksu_ret = ksu_handle_prctl(option, arg2, arg3, arg4, arg5); if (ksu_ret) return ksu_ret; }\n#endif\n\treturn security_ops->task_prctl(option, arg2, arg3, arg4, arg5);\n", "task_prctl")
sub(SEC, "\treturn security_ops->key_permission(key_ref, cred, perm);\n",
    "#ifdef CONFIG_KSU\n\t{ int ksu_ret = ksu_key_permission(key_ref, cred, perm); if (ksu_ret) return ksu_ret; }\n#endif\n\treturn security_ops->key_permission(key_ref, cred, perm);\n", "key_permission")
print("ALL KSU HOOKS APPLIED")
