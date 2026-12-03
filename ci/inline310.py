import sys, io, re
root = sys.argv[1]
def patch(path, old, new, count=1):
    p = root + "/" + path
    s = open(p).read()
    if old not in s:
        raise SystemExit("anchor not found in %s" % path)
    s = s.replace(old, new, count)
    open(p, "w").write(s)
    print("patched", path)

KSU_DECL = """
#ifdef CONFIG_KSU
extern int ksu310_reboot_hook(int magic1, int magic2, unsigned long arg4);
#endif
"""

# 1) kernel/sys.c : reboot hook (replaces kprobe on sys_reboot)
p = root + "/kernel/sys.c"
s = open(p).read()
anchor = "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,\n\t\tvoid __user *, arg)\n{\n"
body = ("\t#ifdef CONFIG_KSU\n"
        "\tif (ksu310_reboot_hook(magic1, magic2, (unsigned long)arg))\n"
        "\t\treturn 0;\n"
        "\t#endif\n")
if "ksu310_reboot_hook" not in s:
    assert anchor in s, "reboot anchor missing"
    s = s.replace(anchor, anchor + body, 1)
    # extern declaration after last include block at top
    m = list(re.finditer(r"^#include .*$", s[:4000], re.M))
    if m:
        last = m[-1]
        s = s[:last.end()] + "\n" + KSU_DECL + s[last.end():]
    else:
        s = KSU_DECL + s
    open(p, "w").write(s)
    print("patched kernel/sys.c")

# 2) security/commoncap.c : manager-setuid hook (replaces kprobe on cap_task_fix_setuid)
p = root + "/security/commoncap.c"
s = open(p).read()
anchor = "int cap_task_fix_setuid(struct cred *new, const struct cred *old, int flags)\n{\n"
body = ("#ifdef CONFIG_KSU\n"
        "\tksu_handle_setuid(new, old);\n"
        "#endif\n")
if "ksu_handle_setuid(new, old);" not in s:
    assert anchor in s, "commoncap anchor missing"
    s = s.replace(anchor, anchor + body, 1)
    m = list(re.finditer(r"^#include .*$", s[:4000], re.M))
    if m:
        last = m[-1]
        s = s[:last.end()] + "\n#ifdef CONFIG_KSU\nextern int ksu_handle_setuid(struct cred *new, const struct cred *old);\n#endif\n" + s[last.end():]
    else:
        s = "#ifdef CONFIG_KSU\nextern int ksu_handle_setuid(struct cred *new, const struct cred *old);\n#endif\n" + s
    open(p, "w").write(s)
    print("patched security/commoncap.c")

# 3) ksu310_compat.c : reboot hook implementation
p = root + "/drivers/kernelsu/ksu310_compat.c"
s = open(p).read()
if "ksu310_reboot_hook" not in s:
    s += """
int ksu310_reboot_hook(int magic1, int magic2, unsigned long arg4)
{
	extern int ksu_install_fd(void);
	int fd;
	if (magic1 != 0xDEADBEEF || magic2 != 0xCAFEBABE)
		return 0;
	fd = ksu_install_fd();
	pr_info("ksu310: install ksu fd: %d\\n", fd);
	if (fd >= 0 && copy_to_user((void __user *)arg4, &fd, sizeof(fd)))
		pr_err("ksu310: install fd reply err\\n");
	return 1;
}
"""
    open(p, "w").write(s)
    print("patched drivers/kernelsu/ksu310_compat.c")
print("inline310 done")
