#!/usr/bin/env python3
"""Honest 3.10 adaptations for KernelSU kernel code (v2.0.0).

Applied after the generic sed pass in CI.
1) core_hook.c: drop <linux/bpf.h> (3.18+); file uses no bpf symbol.
2) kernel_compat.c: the shadow `struct seccomp_filter` + action_cache is 4.8+
   only; compile it out on older kernels and give real no-ops.
3) core_hook.c: this 3.10 tree's `struct group_info` has
   `small_block[]`/`blocks[]` (like 4.x) instead of `gid[]`, and its
   `groups_sort()` is static in kernel/groups.c, so provide equivalent
   GROUP_AT accessors and a real shell sort here.
4) core_hook.c: `current->seccomp.filter_count` does not exist on 3.10
   (no per-task filter counter at all) -> the reset is not applicable.
5) Assignments to `->uid.val` became `__kuid_val(cred->uid) = ...` in the sed
   pass, which is not an lvalue when CONFIG_UIDGID_STRICT_TYPE_CHECKS is off;
   rewrite them as real assignments using KUIDT_INIT()/KGIDT_INIT().
"""
import re
import sys
from pathlib import Path

d = Path(sys.argv[1])

GROUP_HELPERS = r"""
/* --- begin 3.10 compat: group_info accessors + sort ---------------------- */
#ifndef NGROUPS_PER_BLOCK
#define NGROUPS_PER_BLOCK ((unsigned int)(PAGE_SIZE / sizeof(kgid_t)))
#endif
static inline kgid_t *ksu_group_at(struct group_info *gi, int i)
{
	return &gi->blocks[i / NGROUPS_PER_BLOCK][i % NGROUPS_PER_BLOCK];
}

/* Same algorithm as kernel/groups.c groups_sort(), which is static there. */
static void ksu_groups_sort(struct group_info *gi)
{
	int base, max, stride;
	int gidsetsize = gi->ngroups;

	for (stride = 1; stride < gidsetsize; stride = 3 * stride + 1)
		;
	stride /= 3;

	while (stride) {
		max = gidsetsize - stride;
		for (base = 0; base < max; base++) {
			int left = base;
			int right = left + stride;
			kgid_t tmp = *ksu_group_at(gi, right);

			while (left >= 0 &&
			       __kgid_val(*ksu_group_at(gi, left)) >
				       __kgid_val(tmp)) {
				*ksu_group_at(gi, right) = *ksu_group_at(gi, left);
				right = left;
				left -= stride;
			}
			*ksu_group_at(gi, right) = tmp;
		}
		stride /= 3;
	}
}
/* --- end 3.10 compat ---------------------------------------------------- */
"""

# --- 1) core_hook.c : bpf.h + group helpers --------------------------------
p = d / "core_hook.c"
s = p.read_text()
s2 = re.sub(r"^#include <linux/bpf\.h>\n", "", s, flags=re.M)
assert s2 != s, "bpf.h include not found"
s = s2
if "ksu_group_at" not in s:
    last_inc = 0
    for m in re.finditer(r"^#include .*$", s, flags=re.M):
        last_inc = m.end()
    s = s[:last_inc] + "\n" + GROUP_HELPERS + s[last_inc:]
s = s.replace("group_info->gid[i] = kgid;",
              "*ksu_group_at(group_info, i) = kgid;")
s = s.replace("groups_sort(group_info);", "ksu_groups_sort(group_info);")
s = s.replace("\tatomic_set(&current->seccomp.filter_count, 0);\n",
              "\t/* 3.10: no seccomp.filter_count field exists */\n")
p.write_text(s)

# --- 2) kernel_compat.c : guard seccomp shadow layout ----------------------
p = d / "kernel_compat.c"
s = p.read_text()
if "#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 8, 0)" not in s:
    marker = "struct action_cache {"
    i = s.index(marker)
    head, tail = s[:i], s[i:]
    stub = """
#else
/* 3.10 has no seccomp action_cache and a different struct seccomp_filter */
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
             "/* 4.8+: the real seccomp_filter carries an action_cache */\n")
    p.write_text(head + guard + tail + stub)

# --- 3) real assignments instead of __kuid_val(x) = ... --------------------
def fix_assign(m):
    indent, target, rhs, typ = m.group(1), m.group(2), m.group(4), m.group(3)
    init = "KUIDT_INIT" if typ == "kuid" else "KGIDT_INIT"
    return f"{indent}{target} = {init}({rhs});"

pat = re.compile(r"^(\s*)__k(uid|gid)_val\(([A-Za-z_][A-Za-z0-9_.>\-]*)\)\s*=\s*([^;]+);$", re.M)
for f in d.glob("*.c"):
    s = f.read_text()
    s2 = pat.sub(fix_assign, s)
    if s2 != s:
        f.write_text(s2)
        print("fixed kuid/kgid assignments in", f.name)

print("fix310 done")
