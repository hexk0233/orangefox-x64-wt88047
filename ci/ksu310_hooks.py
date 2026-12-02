#!/usr/bin/env python3
# Mirrors RainbowXie/kernel_xiaomi_msm8956@shinelotus KSU integration (commits
# 045f8eba, 7531c27f, 758e88a5) onto a generic CAF 3.10 tree.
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
    print("HOOK OK", tag)

def inc(path, anchor, hdr, tag):
    sub(path, anchor, anchor + "#ifdef CONFIG_KSU\n#include \"%s\"\n#endif\n\n" % hdr, tag)

# ---- fs/exec.c
inc("fs/exec.c", "#include <linux/compat.h>\n", "../drivers/kernelsu/sucompat.h", "exec-inc")
sub("fs/exec.c",
    "\tconst struct cred *cred = current_cred();\n\tbool is_su;\n\n",
    "\tconst struct cred *cred = current_cred();\n\tbool is_su;\n\n#ifdef CONFIG_KSU\n\t/* Linux 3.10 lacks execveat, so sucompat must rewrite the kernel filename before open_exec(). */\n\tksu_legacy_execve_sucompat(&filename, NULL, NULL);\n#endif\n\n",
    "exec-sucompat")

# ---- fs/open.c
inc("fs/open.c", "#include \"internal.h\"\n", "../drivers/kernelsu/sucompat.h", "open-inc")
sub("fs/open.c",
    "\tunsigned int lookup_flags = LOOKUP_FOLLOW;\n\n\tif (mode & ~S_IRWXO)\t/* where's F_OK, X_OK, W_OK, R_OK? */\n",
    "\tunsigned int lookup_flags = LOOKUP_FOLLOW;\n\n#ifdef CONFIG_KSU\n\t/* An authorized shell probes su with access() before execve; resolve that probe as the existing shell binary. */\n\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n#endif\n\tif (mode & ~S_IRWXO)\t/* where's F_OK, X_OK, W_OK, R_OK? */\n",
    "faccessat")

# ---- fs/stat.c
inc("fs/stat.c", "#include <linux/pagemap.h>\n", "../drivers/kernelsu/sucompat.h", "stat-inc")
sub("fs/stat.c",
    "SYSCALL_DEFINE4(newfstatat, int, dfd, const char __user *, filename,\n\t\tstruct stat __user *, statbuf, int, flag)\n{\n\tstruct kstat stat;\n\tint error;\n\n",
    "SYSCALL_DEFINE4(newfstatat, int, dfd, const char __user *, filename,\n\t\tstruct stat __user *, statbuf, int, flag)\n{\n\tstruct kstat stat;\n\tint error;\n\n#ifdef CONFIG_KSU\n\t/* Shell path lookup also uses fstatat; only approved UIDs receive the su-to-sh probe rewrite. */\n\tksu_handle_stat(&dfd, &filename, &flag);\n#endif\n",
    "newfstatat")

# ---- fs/read_write.c
inc("fs/read_write.c", "#include \"internal.h\"\n", "../drivers/kernelsu/ksud.h", "rw-inc")
sub("fs/read_write.c",
    "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n\tssize_t ret;\n\n",
    "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n\tssize_t ret;\n\n#ifdef CONFIG_KSU\n\t/* Linux 3.10 has no stacked hook for init rc injection, so KernelSU must intercept init's first atrace.rc read here. */\n\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n#endif\n",
    "vfs_read")

# ---- security/security.c
inc("security/security.c", "#include <net/flow.h>\n", "../drivers/kernelsu/core_hook.h", "sec-inc")
sub("security/security.c",
    "\tint ret;\n\n\tret = security_ops->bprm_check_security(bprm);\n",
    "\tint ret;\n\n#ifdef CONFIG_KSU\n\t/* Linux 3.10 predates stacked LSM hooks, so KernelSU must run beside SELinux here. */\n\tret = ksu_bprm_check(bprm);\n\tif (ret)\n\t\treturn ret;\n#endif\n\tret = security_ops->bprm_check_security(bprm);\n",
    "bprm-check")
sub("security/security.c",
    "{\n        if (unlikely(IS_PRIVATE(old_dentry->d_inode) ||\n",
    "{\n\tint ret;\n\n        if (unlikely(IS_PRIVATE(old_dentry->d_inode) ||\n",
    "rename-decl")
sub("security/security.c",
    "\t\treturn 0;\n\treturn security_ops->inode_rename(old_dir, old_dentry,\n",
    "\t\treturn 0;\n#ifdef CONFIG_KSU\n\tret = ksu_handle_rename(old_dentry, new_dentry);\n\tif (ret)\n\t\treturn ret;\n#endif\n\treturn security_ops->inode_rename(old_dir, old_dentry,\n",
    "rename-call")
sub("security/security.c",
    "int security_inode_permission(struct inode *inode, int mask)\n{\n\tif (unlikely(IS_PRIVATE(inode)))\n",
    "int security_inode_permission(struct inode *inode, int mask)\n{\n\tint ret;\n\n\tif (unlikely(IS_PRIVATE(inode)))\n",
    "perm-decl")
sub("security/security.c",
    "\t\treturn 0;\n\treturn security_ops->inode_permission(inode, mask);\n",
    "\t\treturn 0;\n#ifdef CONFIG_KSU\n\tret = ksu_inode_permission(inode, mask);\n\tif (ret)\n\t\treturn ret;\n#endif\n\treturn security_ops->inode_permission(inode, mask);\n",
    "perm-call")
sub("security/security.c",
    "int security_task_fix_setuid(struct cred *new, const struct cred *old,\n\t\t\t     int flags)\n{\n\treturn security_ops->task_fix_setuid(new, old, flags);\n",
    "int security_task_fix_setuid(struct cred *new, const struct cred *old,\n\t\t\t     int flags)\n{\n\tint ret;\n\n#ifdef CONFIG_KSU\n\tret = ksu_handle_setuid(new, old);\n\tif (ret)\n\t\treturn ret;\n#endif\n\treturn security_ops->task_fix_setuid(new, old, flags);\n",
    "setuid")
p = os.path.join(root, "security/security.c")
s = open(p).read()
i = s.find("int security_task_prctl(")
j = s.find("{\n", i) if i >= 0 else -1
if i < 0 or j < 0:
    print("HOOK FAIL prctl", i, j); sys.exit(1)
j += 2
ins = "#ifdef CONFIG_KSU\n\t/* KernelSU replies through arg5 but leaves ordinary prctl commands to the active LSM. */\n\tksu_handle_prctl(option, arg2, arg3, arg4, arg5);\n#endif\n"
open(p, "w").write(s[:j] + ins + s[j:])
print("HOOK OK prctl")
sub("security/security.c",
    "int security_key_permission(key_ref_t key_ref,\n\t\t\t    const struct cred *cred, key_perm_t perm)\n{\n\treturn security_ops->key_permission(key_ref, cred, perm);\n",
    "int security_key_permission(key_ref_t key_ref,\n\t\t\t    const struct cred *cred, key_perm_t perm)\n{\n\tint ret;\n\n#ifdef CONFIG_KSU\n\tret = ksu_key_permission(key_ref, cred, perm);\n\tif (ret)\n\t\treturn ret;\n#endif\n\treturn security_ops->key_permission(key_ref, cred, perm);\n",
    "key-perm")

# ---- security/selinux/hooks.c
inc("security/selinux/hooks.c", "#include \"avc_ss.h\"\n", "../../drivers/kernelsu/ksud.h", "selinux-inc")
sub("security/selinux/hooks.c",
    "\tif ((bprm->file->f_path.mnt->mnt_flags & MNT_NOSUID) ||\n\t    (bprm->unsafe & LSM_UNSAFE_NO_NEW_PRIVS))\n\t\tnew_tsec->sid = old_tsec->sid;\n",
    "\tif ((bprm->file->f_path.mnt->mnt_flags & MNT_NOSUID) ||\n\t    (bprm->unsafe & LSM_UNSAFE_NO_NEW_PRIVS)) {\n#ifdef CONFIG_KSU\n\t\t/* ksud lives under /data, whose nosuid mount would otherwise erase its explicit transition. */\n\t\tif (!is_ksu_transition(old_tsec, new_tsec))\n#endif\n\t\t\tnew_tsec->sid = old_tsec->sid;\n\t}\n",
    "selinux-nosuid")

# ---- drivers/input/input.c
inc("drivers/input/input.c", "#include \"input-compat.h\"\n", "../kernelsu/ksud.h", "input-inc")
sub("drivers/input/input.c",
    "\t\t\t       unsigned int type, unsigned int code, int value)\n{\n\tint disposition;\n\n",
    "\t\t\t       unsigned int type, unsigned int code, int value)\n{\n\tint disposition;\n\n#ifdef CONFIG_KSU\n\t/* KernelSU samples early volume-down presses before userspace is available to select safe mode. */\n\tksu_handle_input_handle_event(&type, &code, &value);\n#endif\n",
    "input-event")

print("ALL KSU HOOKS APPLIED (reference parity)")
