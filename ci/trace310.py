#!/usr/bin/env python3
"""trace310.py - insert numbered pr_err markers into KernelSU v2.0.0 on 3.10.

Purpose: find out exactly which step of on_post_fs_data()/ksu_observer_init()
kills the device. All markers use the unique prefix "dsh310:".
"""
import sys

root = sys.argv[1]
ksud = root + "/drivers/kernelsu/ksud.c"
obs = root + "/drivers/kernelsu/pkg_observer.c"

def patch(path, subs):
    src = open(path).read()
    for old, new in subs:
        n = src.count(old)
        if n != 1:
            print("trace310: WARN %s anchor count=%d for %r" % (path, n, old[:40]))
            continue
        src = src.replace(old, new)
    open(path, "w").write(src)

patch(ksud, [
    ("    ksu_load_allow_list();\n    ksu_observer_init();\n",
     "    pr_err(\"dsh310: S1 allowlist enter\\n\");\n"
     "    ksu_load_allow_list();\n"
     "    pr_err(\"dsh310: S1 allowlist done\\n\");\n"
     "    pr_err(\"dsh310: S2 observer enter\\n\");\n"
     "    ksu_observer_init();\n"
     "    pr_err(\"dsh310: S2 observer done\\n\");\n"),
    ("    stop_input_hook();\n\n    ksu_devpts_sid = ksu_get_devpts_sid();\n",
     "    pr_err(\"dsh310: S3 stop_input_hook enter\\n\");\n"
     "    stop_input_hook();\n"
     "    pr_err(\"dsh310: S3 stop_input_hook done\\n\");\n"
     "    pr_err(\"dsh310: S4 devpts enter\\n\");\n"
     "    ksu_devpts_sid = ksu_get_devpts_sid();\n"
     "    pr_err(\"dsh310: S4 devpts done sid=%d\\n\", ksu_devpts_sid);\n"),
])

patch(obs, [
    ("    m = kzalloc(sizeof(*m), GFP_KERNEL);\n"
     "    if (!m)\n        return -ENOMEM;\n",
     "    pr_err(\"dsh310: M1 kzalloc\\n\");\n"
     "    m = kzalloc(sizeof(*m), GFP_KERNEL);\n"
     "    if (!m)\n        return -ENOMEM;\n"
     "    pr_err(\"dsh310: M2 init_mark\\n\");\n"),
    ("    fsnotify_init_mark(m, ksu_mark_free_310);\n",
     "    fsnotify_init_mark(m, ksu_mark_free_310);\n"
     "    pr_err(\"dsh310: M3 add_mark enter\\n\");\n"),
    ("    if (fsnotify_add_mark(m, g, inode, NULL, 0)) {\n",
     "    if (fsnotify_add_mark(m, g, inode, NULL, 0)) {\n"
     "        pr_err(\"dsh310: M3b add_mark FAILED\\n\");\n"),
    ("    *out = m;\n    return 0;\n}",
     "    pr_err(\"dsh310: M4 add_mark ok\\n\");\n"
     "    *out = m;\n    return 0;\n}"),
    ("    int ret = kern_path(wd->path, LOOKUP_FOLLOW, &wd->kpath);\n",
     "    pr_err(\"dsh310: W1 kern_path enter\\n\");\n"
     "    int ret = kern_path(wd->path, LOOKUP_FOLLOW, &wd->kpath);\n"
     "    pr_err(\"dsh310: W1 kern_path ret=%d\\n\", ret);\n"),
    ("    g = fsnotify_alloc_group(&ksu_ops);\n",
     "    pr_err(\"dsh310: O1 alloc_group enter\\n\");\n"
     "    g = fsnotify_alloc_group(&ksu_ops);\n"
     "    pr_err(\"dsh310: O1 alloc_group done\\n\");\n"),
    ("    ret = watch_one_dir(&g_watch);\n",
     "    pr_err(\"dsh310: O2 watch_one_dir enter\\n\");\n"
     "    ret = watch_one_dir(&g_watch);\n"
     "    pr_err(\"dsh310: O2 watch_one_dir ret=%d\\n\", ret);\n"),
])

print("trace310 done")
