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

# 5) 3.10 cred.h does not pull in struct task_struct; current_uid()/current_cred()
#    need <linux/sched.h> in front of them.
for f in "$D"/*.c "$D"/*.h; do
  case "$f" in *sched.h) continue ;; esac
  if grep -qE 'current_uid\(|current_fsuid\(|current_cred\(\)|current->' "$f" &&
     ! grep -q 'include <linux/sched.h>' "$f"; then
    awk 'BEGIN { done = 0 }
         !done && /^#include / { print "#include <linux/sched.h>"; done = 1 }
         { print }' "$f" > "$f.tmp" && mv "$f.tmp" "$f"
  fi
done

# 6) 3.10 has no linux/input-event-codes.h (introduced later); it lives in input.h
if [ ! -f include/linux/input-event-codes.h ]; then
  mkdir -p include/linux
  printf '#ifndef _LINUX_INPUT_EVENT_CODES_H\n#define _LINUX_INPUT_EVENT_CODES_H\n#include <uapi/linux/input.h>\n#endif\n' > include/linux/input-event-codes.h
fi
echo "fix310 extra done"

# 7) 3.10 struct file_operations has no ->read_iter; the .read() proxy path is
#    used there instead. Compile the read_iter proxy out on old kernels.
if ! grep -q "310: no read_iter in file_operations" "$D/ksud.c"; then
  awk '
  BEGIN { note = "/* 310: no read_iter in file_operations */" }
  /^static ssize_t \(\*orig_read_iter\)/ {
      print note; print "#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 0, 0)"
      print; print "#endif"; next
  }
  /^static ssize_t read_iter_proxy\(/ { print "#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 0, 0)"; inproxy = 1 }
  inproxy && /^}$/ { print; print "#endif"; inproxy = 0; next }
  /^    orig_read_iter = file->f_op->read_iter;$/ {
      print "#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 0, 0)"; print; inblock = 1; next
  }
  inblock && /^    }$/ { print; print "#endif"; inblock = 0; next }
  { print }
  ' "$D/ksud.c" > "$D/ksud.c.tmp" && mv "$D/ksud.c.tmp" "$D/ksud.c"
  echo "ksud read_iter guarded"
fi

# 8) 3.10 SELinux has no `struct selinux_state` (4.14+) and no policy
#    replacement API; the KSU policy-editing DSL (sepolicy.c) is only used by
#    the rules engine (rules.c). Build both only when the tree really has
#    selinux_state, and make the entry points -ENOSYS elsewhere.
SM="$D/selinux/Makefile"
if ! grep -q "310: selinux rules need 4.14+" "$SM"; then
  awk '
    /^obj-y \+= sepolicy\.o$/ || /^obj-y \+= rules\.o$/ {
      if (!wrapped) {
        print "/* 310: selinux rules need 4.14+ */"
        print "ifeq ($(shell grep -q \"struct selinux_state \" $(srctree)/security/selinux/include/security.h; echo $$?),0)"
        wrapped = 1
      }
      print; next
    }
    { if (wrapped && !closed) { print "endif"; closed = 1 } print }
    END { if (wrapped && !closed) print "endif" }
  ' "$SM" > "$SM.tmp" && mv "$SM.tmp" "$SM"
  echo "selinux rules.o/sepolicy.o gated"
fi

if ! grep -q "310: selinux_state is 4.14+" "$D/selinux/selinux.c"; then
  awk '
    BEGIN { print "/* 310: selinux_state is 4.14+ */" }
    /^    selinux_state\.enforcing = enforce;$/ {
      print "#if defined(KSU_COMPAT_HAS_SELINUX_STATE)"; print; print "#else"
      print "    extern int selinux_enforcing;"
      print "    selinux_enforcing = enforce ? 1 : 0;"
      print "#endif"; next
    }
    /^    if \(selinux_state\.disabled\) \{$/ {
      print "#if defined(KSU_COMPAT_HAS_SELINUX_STATE)"; print; inblk = 1; next
    }
    inblk && /^    \}$/ { print; print "#endif"; inblk = 0; next }
    /^    return selinux_state\.enforcing;$/ {
      print "#if defined(KSU_COMPAT_HAS_SELINUX_STATE)"; print; print "#else"
      print "    extern int selinux_enforcing;"
      print "    return selinux_enforcing != 0;"
      print "#endif"; next
    }
    { print }
  ' "$D/selinux/selinux.c" > "$D/selinux/selinux.c.tmp" && mv "$D/selinux/selinux.c.tmp" "$D/selinux/selinux.c"

  awk '
    /^void apply_kernelsu_rules\(\);$/ {
      print "#if defined(KSU_COMPAT_HAS_SELINUX_STATE)"; print; print "#endif"; next
    }
    { print }
  ' "$D/selinux/selinux.h" > "$D/selinux/selinux.h.tmp" && mv "$D/selinux/selinux.h.tmp" "$D/selinux/selinux.h"

  awk '
    /^[ \t]*apply_kernelsu_rules\(\);$/ {
      match($0, /^[ \t]*/); ind = substr($0, 1, RLENGTH)
      print ind "#if defined(KSU_COMPAT_HAS_SELINUX_STATE)"; print; print ind "#endif"; next
    }
    { print }
  ' "$D/ksud.c" > "$D/ksud.c.tmp" && mv "$D/ksud.c.tmp" "$D/ksud.c"

  for f in supercalls.c core_hook.c; do
    awk '
      /^extern int handle_sepolicy\(unsigned long arg3, void __user \*arg4\);$/ {
        print "#if defined(KSU_COMPAT_HAS_SELINUX_STATE)"; print; print "#endif"; next
      }
      /^[ \t]*return handle_sepolicy\(/ {
        match($0, /^[ \t]*/); ind = substr($0, 1, RLENGTH)
        print ind "#if defined(KSU_COMPAT_HAS_SELINUX_STATE)"; print; print ind "#else"
        print ind "return -ENOSYS;"; print ind "#endif"; next
      }
      { print }
    ' "$D/$f" > "$D/$f.tmp" && mv "$D/$f.tmp" "$D/$f"
  done
  echo "selinux entry points gated"
fi
# 8b) the KSU top-level Makefile names the sepolicy/rules objects directly
#     (selinux/Makefile is not used), so gate them there as well.
KM="$D/Makefile"
if ! grep -q "310: selinux rules need 4.14+" "$KM"; then
  awk '
    /^kernelsu-objs \+= selinux\/sepolicy\.o$/ || /^kernelsu-objs \+= selinux\/rules\.o$/ {
      if (!wrapped) {
        print "# 310: selinux rules need 4.14+"
        print "ifeq ($(shell grep -q \"struct selinux_state \" $(srctree)/security/selinux/include/security.h; echo $$?),0)"
        wrapped = 1
      }
      print; next
    }
    { if (wrapped && !closed) { print "endif"; closed = 1 } print }
    END { if (wrapped && !closed) print "endif" }
  ' "$KM" > "$KM.tmp" && mv "$KM.tmp" "$KM"
  echo "kernelsu-objs selinux rules gated"
fi
