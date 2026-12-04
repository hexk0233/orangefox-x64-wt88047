import sys, pathlib
base = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "kernel"
fails = []

def patch(rel, old, new, tag):
    p = base / rel
    t = p.read_text()
    if tag in t:
        print("skip (already)", rel, tag); return
    if old not in t:
        fails.append(f"{rel}: anchor for {tag} not found"); print("MISS", rel); return
    p.write_text(t.replace(old, new, 1))
    print("patched", rel, tag)

# 1) fs/exec.c -- ksu_handle_execveat_ksud() right after do_execve_common()'s declarations
patch("fs/exec.c",
      "\tbool is_su;\n",
      ("\tbool is_su;\n"
       "\n"
       "\t/* KernelSU (non-GKI integration): ksud bootstrap detection */\n"
       "\t{\n"
       "\t\textern int ksu_handle_execveat_ksud(int *fd,\n"
       "\t\t\tstruct filename **filename_ptr,\n"
       "\t\t\tstruct user_arg_ptr *argv,\n"
       "\t\t\tstruct user_arg_ptr *envp, int *flags);\n"
       "\t\tstruct filename ksu_fn = { .name = filename };\n"
       "\t\tstruct filename *ksu_fnp = &ksu_fn;\n"
       "\t\tint ksu_at_fd = -100;\n"
       "\t\tint ksu_flags = 0;\n"
       "\n"
       "\t\tksu_handle_execveat_ksud(&ksu_at_fd, &ksu_fnp, &argv, &envp,\n"
       "\t\t\t\t\t &ksu_flags);\n"
       "\t}\n"),
      "ksu_handle_execveat_ksud")

# 2) fs/read_write.c -- ksu_handle_vfs_read() at the top of vfs_read()
patch("fs/read_write.c",
      "ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n{\n\tssize_t ret;\n",
      ("ssize_t vfs_read(struct file *file, char __user *buf, size_t count, loff_t *pos)\n"
       "{\n"
       "\tssize_t ret;\n"
       "\n"
       "\t/* KernelSU (non-GKI integration): inject ksud.rc while init reads atrace.rc */\n"
       "\t{\n"
       "\t\textern int ksu_handle_vfs_read(struct file **file_ptr,\n"
       "\t\t\tchar __user **buf_ptr, size_t *count_ptr, loff_t **pos);\n"
       "\n"
       "\t\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n"
       "\t}\n"),
      "ksu_handle_vfs_read")

# 3) drivers/input/input.c -- ksu_handle_input_handle_event()
patch("drivers/input/input.c",
      "void input_event(struct input_dev *dev,\n\t\t unsigned int type, unsigned int code, int value)\n{\n\tunsigned long flags;\n",
      ("void input_event(struct input_dev *dev,\n"
       "\t\t unsigned int type, unsigned int code, int value)\n"
       "{\n"
       "\tunsigned long flags;\n"
       "\n"
       "\t/* KernelSU (non-GKI integration): volume-down safety hook */\n"
       "\t{\n"
       "\t\textern int ksu_handle_input_handle_event(unsigned int *type,\n"
       "\t\t\tunsigned int *code, int *value);\n"
       "\n"
       "\t\tksu_handle_input_handle_event(&type, &code, &value);\n"
       "\t}\n"),
      "ksu_handle_input_handle_event")

# 3b) ksud.c -- ksu_handle_vfs_read() is static in v2.0.0; manual integration needs it visible
p = base / "drivers/kernelsu/ksud.c"
t = p.read_text()
if "static int ksu_handle_vfs_read(" in t:
    t = t.replace("static int ksu_handle_vfs_read(", "int ksu_handle_vfs_read(", 1)
    p.write_text(t)
    print("patched ksud.c ksu_handle_vfs_read static -> extern")

# 4) ksud.c -- d_is_reg() is 4.10+, use S_ISREG() on 3.10
p = base / "drivers/kernelsu/ksud.c"
t = p.read_text()
if "d_is_reg" in t:
    t = t.replace("!d_is_reg(file->f_path.dentry)",
                  "!S_ISREG(file->f_path.dentry->d_inode->i_mode)")
    p.write_text(t)
    print("patched ksud.c d_is_reg -> S_ISREG")

if fails:
    for f in fails:
        print("FAIL:", f, file=sys.stderr)
    sys.exit(1)
print("spec310 done")
