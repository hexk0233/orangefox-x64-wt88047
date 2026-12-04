import re, sys, pathlib
base = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "kernel"

# --- 1) ksu.c: build marker only (no delayed work, no on_post_fs_data) ---
kc = base / "drivers/kernelsu/ksu.c"
t = kc.read_text()
if "MARK9" not in t:
    t = re.sub(r"^([ \t]*)ksu_feature_init\(\);$",
               r"\1pr_err(\"ksu: build marker MARK9 (track_throne ioctl)\\n\");\n\\1ksu_feature_init();",
               t, count=1, flags=re.M)
    kc.write_text(t)
    print("patched", kc)

# --- 2) supercalls.c: crown manager once, straight from the ioctl path ---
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
        "\tpr_err(\"ksu: ONCE ioctl -> track_throne\\n\");\n"
        "\ttrack_throne();\n"
        "\tpr_err(\"ksu: ONCE ioctl -> track_throne done\\n\");\n"
        "}\n\n"
    )
    anchor = "// IOCTL dispatcher\nstatic long anon_ksu_ioctl("
    if anchor not in s:
        print("ANCHOR MISSING", sc, file=sys.stderr); sys.exit(2)
    s = s.replace(anchor, helper + anchor, 1)
    old = "    void __user *argp = (void __user *)arg;\n    int i;"
    if old not in s:
        print("BODY ANCHOR MISSING", sc, file=sys.stderr); sys.exit(3)
    s = s.replace(old, old + "\n\n    ksu_once_ioctl_init();", 1)
    sc.write_text(s)
    print("patched", sc)
