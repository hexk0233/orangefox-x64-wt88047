import re, sys, pathlib
base = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "kernel"
src = base / "drivers/kernelsu/ksu.c"
t = src.read_text()
if "ksu_post_fs_data_wq" in t:
    print("ksu.c already patched")
    sys.exit(0)
anchor = "int __init kernelsu_init(void)\n{"
decls = (
    "extern void on_post_fs_data(void);\n"
    "static void ksu_post_fs_data_dw(struct work_struct *w)\n"
    "{\n"
    "\tpr_info(\"ksu: late post-fs-data init (no kprobes)\\n\");\n"
    "\ton_post_fs_data();\n"
    "}\n"
    "static DECLARE_DELAYED_WORK(ksu_post_fs_data_wq, ksu_post_fs_data_dw);\n\n"
)
t = t.replace(anchor, decls + anchor, 1)

def _ins(m):
    return m.group(0) + "\n" + m.group(1) + "schedule_delayed_work(&ksu_post_fs_data_wq, 15 * HZ);"

t = re.sub(r"^([ \t]*)ksu_throne_tracker_init\(\);$", _ins, t, count=1, flags=re.M)
src.write_text(t)
print("patched", src)
