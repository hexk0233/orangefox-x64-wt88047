import sys, pathlib
base = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "kernel"

kc = base / "drivers/kernelsu/ksu.c"
t = kc.read_text()
if "MARK9" not in t:
    old = "    ksu_feature_init();"
    new = ('    pr_err("ksu: build marker MARK9 (track_throne ioctl)");\n'
           '    ksu_feature_init();')
    if old not in t:
        print("ANCHOR MISSING in", kc, file=sys.stderr); sys.exit(2)
    t = t.replace(old, new, 1)
    kc.write_text(t)
    print("patched", kc)

sc = base / "drivers/kernelsu/supercalls.c"
s = sc.read_text()
if "ksu_once_ioctl_init" not in s:
    helper = (
        "extern void track_throne(void);\n"
        "static bool ksu_once_ioctl_done;\n"
        "static void ksu_once_ioctl_init(void)\n"
        "{\n"
        "\tif (ksu_once_ioctl_done)\n"
        "\t\treturn;\n"
        "\tksu_once_ioctl_done = true;\n"
        '\tpr_err("ksu: ONCE ioctl -> track_throne");\n'
        "\ttrack_throne();\n"
        '\tpr_err("ksu: ONCE ioctl -> track_throne done");\n'
        "}\n\n"
    )
    anchor = "// IOCTL dispatcher\nstatic long anon_ksu_ioctl("
    if anchor not in s:
        print("ANCHOR MISSING in", sc, file=sys.stderr); sys.exit(3)
    s = s.replace(anchor, helper + anchor, 1)
    old = "    void __user *argp = (void __user *)arg;\n    int i;"
    if old not in s:
        print("BODY ANCHOR MISSING in", sc, file=sys.stderr); sys.exit(4)
    s = s.replace(old, old + "\n\n    ksu_once_ioctl_init();", 1)
    sc.write_text(s)
    print("patched", sc)
