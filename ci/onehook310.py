#!/usr/bin/env python3
# onehook310.py — inject exactly ONE official KernelSU v2.0.0 call site into a 3.10 tree.
# usage: onehook310.py <kernel_root> exec|read|input
# idempotent: skips if the call is already present.
import sys, re

def read(p):
    with open(p, 'r', encoding='utf-8', errors='surrogateescape') as f:
        return f.read()

def write(p, s):
    with open(p, 'w', encoding='utf-8', errors='surrogateescape') as f:
        f.write(s)

root = sys.argv[1].rstrip('/')
what = sys.argv[2]

if what == 'exec':
    p = root + '/fs/exec.c'
    s = read(p)
    if 'ksu_handle_execveat_ksud' in s:
        print('onehook: exec already present')
        sys.exit(0)
    fn = s.find('static int do_execve_common(')
    if fn < 0:
        print('onehook: FATAL anchor do_execve_common not found')
        sys.exit(1)
    body = s.find('{', s.find(')', fn))
    decl = ('\t{\n'
            '\t\textern int ksu_handle_execveat_ksud(int *fd, struct filename **filename_ptr,\n'
            '\t\t\tstruct user_arg_ptr *argv, struct user_arg_ptr *envp, int *flags);\n'
            '\t\tstruct filename ksu_fn = { .name = filename };\n'
            '\t\tstruct filename *ksu_fnp = &ksu_fn;\n'
            '\t\tint ksu_at_fd = -100;\n'
            '\t\tint ksu_flags = 0;\n'
            '\t\tksu_handle_execveat_ksud(&ksu_at_fd, &ksu_fnp, &argv, &envp, &ksu_flags);\n'
            '\t}\n')
    s = s[:body+1] + '\n' + decl + s[body+1:]
    write(p, s)
    print('onehook: exec injected into do_execve_common')

elif what == 'read':
    p = root + '/fs/read_write.c'
    s = read(p)
    if 'ksu_handle_vfs_read' in s:
        print('onehook: read already present')
        sys.exit(0)
    m = re.search(r'\nssize_t vfs_read\(struct file \*file, char __user \*buf, size_t count, loff_t \*pos\)\n\{\n', s)
    if not m:
        print('onehook: FATAL anchor vfs_read not found')
        sys.exit(1)
    ins = ('\textern int ksu_handle_vfs_read(struct file **file_ptr, char __user **buf_ptr,\n'
           '\t\tsize_t *count_ptr, loff_t **pos);\n'
           '\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n')
    s = s[:m.end()] + ins + s[m.end():]
    write(p, s)
    print('onehook: read injected into vfs_read')
    # un-static: v2.0.0 defines ksu_handle_vfs_read static (kprobe-only); non-GKI needs it exported
    kp = root + '/drivers/kernelsu/ksud.c'
    t = read(kp)
    if 'static int ksu_handle_vfs_read(' in t:
        t = t.replace('static int ksu_handle_vfs_read(', 'int ksu_handle_vfs_read(', 1)
        write(kp, t)
        print('onehook: un-static ksu_handle_vfs_read')
    # d_is_reg() is 4.x; 3.10 only has S_ISREG(inode->i_mode)
    if 'd_is_reg(' in t:
        t = t.replace('d_is_reg(file->f_path.dentry)',
                      'S_ISREG(file->f_path.dentry->d_inode->i_mode)')
        write(kp, t)
        print('onehook: d_is_reg -> S_ISREG')

elif what == 'input':
    p = root + '/drivers/input/input.c'
    s = read(p)
    if 'ksu_handle_input_handle_event' in s:
        print('onehook: input already present')
        sys.exit(0)
    m = re.search(r'\nvoid input_event\(struct input_dev \*dev,\s*unsigned int type, unsigned int code, int value\)\n\{\n', s)
    if not m:
        print('onehook: FATAL anchor input_event not found')
        sys.exit(1)
    ins = ('\textern int ksu_handle_input_handle_event(unsigned int *type, unsigned int *code, int *value);\n'
           '\tksu_handle_input_handle_event(&type, &code, &value);\n')
    s = s[:m.end()] + ins + s[m.end():]
    write(p, s)
    print('onehook: input injected into input_event')
else:
    print('onehook: unknown kind', what)
    sys.exit(2)
