import re, sys
p = "drivers/rtc/qpnp-rtc.c"
s = open(p).read()
pat = re.compile(r"[ \t]*if \(rtc_dd->rtc_write_enable == true\)[ \t]*\n[ \t]*qpnp_rtc_ops\.set_time = qpnp_rtc_set_time;[ \t]*\n")
m = pat.search(s)
if not m:
    print("pattern not found; showing context")
    i = s.find("qpnp_rtc_ops.set_time")
    print(s[max(0, i-300):i+200])
    sys.exit(1)
s = s[:m.start()] + "\tqpnp_rtc_ops.set_time = qpnp_rtc_set_time;\n" + s[m.end():]
open(p, "w").write(s)
print("rtc set_time forced")
