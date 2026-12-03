#!/bin/sh
# Honest 3.10 adaptations for KernelSU v2.0.0 kernel code (posix sh).
# usage: sh fix310.sh <drivers/kernelsu dir>
set -e
D="${1:-drivers/kernelsu}"
CH="$D/core_hook.c"
KC="$D/kernel_compat.c"

# 1) linux/bpf.h does not exist on 3.10; the file uses no bpf symbol
sed -i '/#include <linux\/bpf\.h>/d' "$CH"

# 2) real group_info accessors + sort (3.10 tree uses small_block/blocks)
if ! grep -q 'ksu_group_at' "$CH"; then
  HELPERS=$(dirname "$0")/group310.inc
  awk -v hf="$HELPERS" '
    { lines[NR] = $0; if ($0 ~ /^#include /) last = NR }
    END {
      for (i = 1; i <= last; i++) print lines[i]
      while ((getline x < hf) > 0) print x
      for (i = last + 1; i <= NR; i++) print lines[i]
    }
  ' "$CH" > "$CH.tmp" && mv "$CH.tmp" "$CH"
fi
sed -i 's/group_info->gid\[i\] = kgid;/*ksu_group_at(group_info, i) = kgid;/' "$CH"
sed -i 's/groups_sort(group_info);/ksu_groups_sort(group_info);/' "$CH"

# 3) struct seccomp has no filter_count on 3.10
sed -i -E 's@^.*current->seccomp\.filter_count.*$@\t/* 3.10: no seccomp.filter_count field exists */@' "$CH"

# 4) kernel_compat.c: the shadow seccomp_filter/action_cache is 4.8+
if ! grep -q 'KERNEL_VERSION(4, 8, 0)' "$KC"; then
  awk '
    BEGIN { done = 0 }
    /^struct action_cache \{/ && done == 0 {
      print "#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 8, 0)"
      print "/* 4.8+: the real seccomp_filter carries an action_cache */"
      done = 1
    }
    { print }
    END {
      print "#else"
      print "/* 3.10 has no seccomp action_cache and a different struct seccomp_filter */"
      print "void ksu_seccomp_clear_cache(struct seccomp_filter *filter, int nr)"
      print "{"
      print "\t(void)filter;"
      print "\t(void)nr;"
      print "}"
      print ""
      print "void ksu_seccomp_allow_cache(struct seccomp_filter *filter, int nr)"
      print "{"
      print "\t(void)filter;"
      print "\t(void)nr;"
      print "}"
      print "#endif"
    }
  ' "$KC" > "$KC.tmp" && mv "$KC.tmp" "$KC"
fi
echo "fix310 done"
