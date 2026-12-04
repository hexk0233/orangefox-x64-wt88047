#!/usr/bin/env python3
"""off310.py - comment out KernelSU integration call sites (boot test build).

Comments the three ksu_handle_* call sites inserted by spec310.py, keeping the
extern prototypes (harmless). Result: plain working kernel + KSU ioctl/reboot
hook only, no automatic ksud start (no on_post_fs_data from exec).
"""
import sys, re

root = sys.argv[1]
exec_c = root + "/fs/exec.c"
rw_c = root + "/fs/read_write.c"
inp_c = root + "/drivers/input/input.c"

def rewrite(path, subs):
    src = open(path).read()
    orig = src
    for pat, rep in subs:
        src = re.sub(pat, rep, src)
    if src != orig:
        open(path, "w").write(src)
    return src != orig

# fs/exec.c: comment the five inserted lines of the exec hook
exec_changed = rewrite(exec_c, [
    (r"^(\s*)struct filename ksu_fn = \{ \.name = filename \};",
     r"\1// OFF310 struct filename ksu_fn = { .name = filename };"),
    (r"^(\s*)struct filename \*ksu_fnp = &ksu_fn;",
     r"\1// OFF310 struct filename *ksu_fnp = &ksu_fn;"),
    (r"^(\s*)int ksu_at_fd = -100;",
     r"\1// OFF310 int ksu_at_fd = -100;"),
    (r"^(\s*)int ksu_flags = 0;",
     r"\1// OFF310 int ksu_flags = 0;"),
    (r"^(\s*)ksu_handle_execveat_ksud\(&ksu_at_fd, &ksu_fnp, &argv, &envp, &ksu_flags\);",
     r"\1// OFF310 ksu_handle_execveat_ksud(&ksu_at_fd, &ksu_fnp, &argv, &envp, &ksu_flags);"),
])

rw_changed = rewrite(rw_c, [
    (r"^(\s*)ksu_handle_vfs_read\(&file, &buf, &count, &pos\);",
     r"\1// OFF310 ksu_handle_vfs_read(&file, &buf, &count, &pos);"),
])

inp_changed = rewrite(inp_c, [
    (r"^(\s*)ksu_handle_input_handle_event\(&type, &code, &value\);",
     r"\1// OFF310 ksu_handle_input_handle_event(&type, &code, &value);"),
])

print("off310 exec:", exec_changed, "vfs_read:", rw_changed, "input:", inp_changed)
