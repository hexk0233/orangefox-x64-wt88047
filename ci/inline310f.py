import re, sys, pathlib
base = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "kernel"

# --- 1) ksu.c: delayed work (kept as fallback) + real build marker ---
kc = base / "drivers/kernelsu/ksu.c"
t = kc.read_text()
if "ksu_post_fs_data_wq" not in t:
    anchor = "int __init kernelsu_init(void)\n{"
    decls = (
        "extern void on_post_fs_data(void);\n"
        "static void ksu_post_fs_data_dw(struct work_struct *w)\n"
        "{\n"
        "\tpr_err(\"ksu: late init work start\\n\");\n"
        "\ton_post_fs_data();\n"
        "\tpr_err(\"ksu: late init work done\\n\");\n"
        "}\n"
        "static DECLARE_DELAYED_WORK(ksu_post_fs_data_wq, ksu_post_fs_data_dw);\n\n"
    )
    t = t.replace(anchor, decls + anchor, 1)
    t = re.sub(r"^([ \t]*)ksu_feature_init\(\);$",
               r"\1pr_err(\"ksu: build marker MARK8 (ioctl-hook)\\n\");\n\\1ksu_feature_init();",
               t, count=1, flags=re.M)
    t = re.sub(r"^([ \t]*)ksu_throne_tracker_init\(\);$",
               lambda m: m.group(0) + "\n" + m.group(1) + "schedule_delayed_work(&ksu_post_fs_data_wq, 8 * HZ);",
               t, count=1, flags=re.M)
    kc.write_text(t)
    print("patched", kc)

# --- 2) supercalls.c: fire on_post_fs_data once from the ioctl path ---
sc = base / "drivers/kernelsu/supercalls.c"
s = sc.read_text()
if "ksu_once_ioctl_init" not in s:
    helper = (
        "extern void on_post_fs_data(void);\n"
        "static bool ksu_once_ioctl_done;\n"
        "static void ksu_once_ioctl_init(void)\n"
        "{\n"
        "\tif (ksu_once_ioctl_done)\n"
        "\t\treturn;\n"
        "\tksu_once_ioctl_done = true;\n"
        "\tpr_err(\"ksu: ONCE ioctl hook -> on_post_fs_data\\n\");\n"
        "\ton_post_fs_data();\n"
        "\tpr_err(\"ksu: ONCE ioctl hook done\\n\");\n"
        "}\n\n"
    )
    anchor = "// IOCTL dispatcher\nstatic long anon_ksu_ioctl("
    s = s.replace(anchor, helper + anchor, 1)
    s = s.replace("    void __user *argp = (void __user *)arg;\n    int i;",
                  "    void __user *argp = (void __user *)arg;\n    int i;\n\n    ksu_once_ioctl_init();", 1)
    sc.write_text(s)
    print("patched", sc)
