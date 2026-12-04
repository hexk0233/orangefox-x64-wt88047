import re, sys, pathlib
base = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "kernel"
kc = base / "drivers/kernelsu/ksu.c"
ks = base / "drivers/kernelsu/ksud.c"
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
    t = t.replace("\tksu_feature_init();", "\tpr_err(\"ksu: build marker MARK7 (lateinit2+8s)\\n\");\n\tksu_feature_init();", 1)

    def _ins(m):
        return m.group(0) + "\n" + m.group(1) + "schedule_delayed_work(&ksu_post_fs_data_wq, 8 * HZ);"

    t = re.sub(r"^([ \t]*)ksu_throne_tracker_init\(\);$", _ins, t, count=1, flags=re.M)
    kc.write_text(t)
    print("patched", kc)

s = ks.read_text()
if "ksu: post_fs_data step" not in s:
    s = s.replace("\tksu_load_allow_list();", "\tpr_err(\"ksu: post_fs_data step1 allowlist\\n\");\n\tksu_load_allow_list();\n\tpr_err(\"ksu: post_fs_data step1 done\\n\");", 1)
    s = s.replace("\tksu_observer_init();", "\tpr_err(\"ksu: post_fs_data step2 observer\\n\");\n\tksu_observer_init();\n\tpr_err(\"ksu: post_fs_data step2 done\\n\");", 1)
    s = s.replace("\tstop_input_hook();", "\tpr_err(\"ksu: post_fs_data step3 stop_input_hook\\n\");\n\tstop_input_hook();\n\tpr_err(\"ksu: post_fs_data step3 done\\n\");", 1)
    s = s.replace("\tksu_devpts_sid = ksu_get_devpts_sid();", "\tpr_err(\"ksu: post_fs_data step4 devpts\\n\");\n\tksu_devpts_sid = ksu_get_devpts_sid();\n\tpr_err(\"ksu: post_fs_data step4 done\\n\");", 1)
    ks.write_text(s)
    print("patched", ks)
