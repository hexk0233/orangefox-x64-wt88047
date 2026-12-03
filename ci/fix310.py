#!/usr/bin/env python3
"""Honest 3.10 adaptations for KernelSU v2.0.0 kernel code.

1) core_hook.c includes <linux/bpf.h> which only exists since 3.18.
   The file itself does not use any bpf symbol, so the include is dropped.
2) kernel_compat.c carries a *shadow* struct seccomp_filter plus
   ksu_seccomp_{clear,allow}_cache() that poke an "action_cache" field.
   3.10 has no such field (it appeared in 4.8) and the real struct layout
   differs, so the code is compiled out there and replaced by real no-ops
   instead of faking the layout.
"""
import re
import sys
from pathlib import Path

d = Path(sys.argv[1])

# --- 1) drop the bpf.h include ---------------------------------------------
p = d / "core_hook.c"
s = p.read_text()
s2 = re.sub(r"^#include <linux/bpf\.h>\n", "", s, flags=re.M)
p.write_text(s2)
print("core_hook.c: bpf.h include removed:", s != s2)

# --- 2) guard the seccomp shadow layout ------------------------------------
p = d / "kernel_compat.c"
s = p.read_text()
marker = "struct action_cache {"
i = s.index(marker)
head, tail = s[:i], s[i:]
stub = """
#else
/* 3.10: no seccomp action_cache and a different struct seccomp_filter layout.
 * This optimisation is not available there; keep the calls real no-ops. */
void ksu_seccomp_clear_cache(struct seccomp_filter *filter, int nr)
{
\t(void)filter;
\t(void)nr;
}

void ksu_seccomp_allow_cache(struct seccomp_filter *filter, int nr)
{
\t(void)filter;
\t(void)nr;
}
#endif
"""
guard = ("#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 8, 0)\n"
         "/* 4.8+ : real kernel struct seccomp_filter carries action_cache */\n")
p.write_text(head + guard + tail + stub)
print("kernel_compat.c: seccomp cache guarded")
