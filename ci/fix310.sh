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

# 9) 3.10 lacks several 4.x kernel APIs used by KSU v2.0.0.
#    Real implementations / explicit unavailability, no name clashes.
if [ ! -f "$D/ksu310_compat.c" ]; then
cat > "$D/ksu310_compat.c" <<'CEOF'
/*
 * 3.10 compatibility for APIs that do not exist in this kernel.
 * Real implementations where semantics allow it, -EOPNOTSUPP otherwise.
 */
#include <linux/kernel.h>
#include <linux/string.h>
#include <linux/types.h>
#include <linux/uaccess.h>
#include <linux/version.h>
#include <linux/fs.h>
#include <linux/dcache.h>
#include <linux/sched.h>
#include <linux/errno.h>
#include <linux/printk.h>
#include "objsec.h"

char *ksu310_bin2hex(char *dst, const void *src, size_t count)
{
	static const char hex[] = "0123456789abcdef";
	const unsigned char *s = src;

	while (count--) {
		*dst++ = hex[*s >> 4];
		*dst++ = hex[*s & 0x0f];
		s++;
	}
	*dst = '\0';
	return dst;
}

ssize_t ksu310_strscpy(char *dest, const char *src, size_t count)
{
	size_t i;

	if (count == 0)
		return -E2BIG;
	for (i = 0; i < count - 1; i++) {
		dest[i] = src[i];
		if (dest[i] == '\0')
			return i;
	}
	dest[i] = '\0';
	return -E2BIG;
}

int ksu310_path_umount(struct path *path, int flags)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 13, 0)
	return path_umount(path, flags);
#else
	/* 3.10: no path_umount(); mount hiding stays unavailable */
	(void)path;
	(void)flags;
	return -EOPNOTSUPP;
#endif
}

void ksu310_ext4_unregister_sysfs(struct super_block *sb)
{
#if defined(CONFIG_EXT4_FS) && LINUX_VERSION_CODE >= KERNEL_VERSION(4, 13, 0)
	ext4_unregister_sysfs(sb);
#else
	(void)sb;
	pr_info("ksu: sysfs nuke unsupported on 3.10\n");
#endif
}

struct inode_security_struct *ksu310_selinux_inode(struct inode *inode)
{
#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 14, 0)
	return selinux_inode(inode);
#else
	/* 3.10 keeps the LSM blob in inode->i_security */
	return inode ? (struct inode_security_struct *)inode->i_security : NULL;
#endif
}

long ksu310_strncpy_from_user_nofault(char *dst, const void __user *unsafe_addr,
				      long count)
{
	long ret;

#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 8, 0)
	return strncpy_from_user_nofault(dst, unsafe_addr, count);
#endif
	if (count <= 0)
		return 0;
	pagefault_disable();
	ret = (__copy_from_user_inatomic(dst, unsafe_addr, count) == 0) ? count
									: -EFAULT;
	pagefault_enable();
	return ret;
}
CEOF
  printf '\nchar *ksu310_bin2hex(char *dst, const void *src, size_t count);\nssize_t ksu310_strscpy(char *dest, const char *src, size_t count);\nint ksu310_path_umount(struct path *path, int flags);\nvoid ksu310_ext4_unregister_sysfs(struct super_block *sb);\nstruct inode_security_struct *ksu310_selinux_inode(struct inode *inode);\nlong ksu310_strncpy_from_user_nofault(char *dst, const void __user *unsafe_addr, long count);\n' >> "$D/kernel_compat.h"
  grep -q 'ksu310_compat.o' "$D/Makefile" || sed -i 's/^kernelsu-objs += kernel_compat.o$/kernelsu-objs += kernel_compat.o\nkernelsu-objs += ksu310_compat.o/' "$D/Makefile"
fi

grep -q ksu310_bin2hex "$D/apk_sign.c" || sed -i 's/bin2hex(/ksu310_bin2hex(/g' "$D/apk_sign.c"
grep -q ksu310_strscpy "$D/throne_tracker.c" || sed -i 's/strscpy(/ksu310_strscpy(/g' "$D/throne_tracker.c"
grep -q "(wd->kpath.dentry)->d_inode" "$D/pkg_observer.c" || sed -i 's/d_inode(wd->kpath\.dentry)/(wd->kpath.dentry)->d_inode/' "$D/pkg_observer.c"
sed -i 's/ext4_unregister_sysfs(sb);/ksu310_ext4_unregister_sysfs(sb);/' "$D/core_hook.c"
sed -i 's/int err = path_umount(path, flags);/int err = ksu310_path_umount(path, flags);/' "$D/core_hook.c"
sed -i 's/= selinux_inode(inode);/= ksu310_selinux_inode(inode);/' "$D/sucompat.c"
sed -i 's/return strncpy_from_user_nofault(dst, unsafe_addr, count);/return ksu310_strncpy_from_user_nofault(dst, unsafe_addr, count);/' "$D/kernel_compat.c"
echo "ksu310 compat wired"

# --- kuid_t/gid_t: 3.10 without CONFIG_UIDGID_STRICT_TYPE_CHECKS ----------------
# kuid_t IS uid_t, so ".val" (4.x) does not exist; keep kernelsource agnostic.
for pass in 1 2 3; do
  for f in "$D"/*.c "$D"/*.h; do
    sed -i -E \
      -e "s/([A-Za-z_][A-Za-z0-9_]*)->([a-z_]*uid|[a-z_]*gid)\.val([^A-Za-z0-9_]|$)/\1->\2\3/g" \
      -e "s/([^A-Za-z0-9_])([a-z_]*uid|[a-z_]*gid)\.val([^A-Za-z0-9_]|$)/\1\2\3/g" \
      -e "s/(current_uid|current_fsuid|current_euid|current_gid|current_fsgid)\(\)\.val/\1()/g" "$f"
  done
done
echo "fix310 uidgid: remaining .val = $(grep -c "\.val" "$D/manager.h" 2>/dev/null || echo 0)"

# --- fsnotify 3.10: handle_event wrapper + full_name_hash(name,len) -------------
PO="$D/pkg_observer.c"
if [ -f "$PO" ] && ! grep -q "ksu_handle_event_310" "$PO"; then
  cat > "$D/.ksu310_wrap.inc" <<"EOW"
#if LINUX_VERSION_CODE < KERNEL_VERSION(5, 9, 0)
static int ksu_handle_event_310(struct fsnotify_group *group,
                                struct fsnotify_mark *mark, u32 mask,
                                void *data, int data_type,
                                const unsigned char *file_name, u32 cookie)
{
    struct inode *inode = NULL;
    struct qstr qname;
    int n;
    if (data_type == FSNOTIFY_EVENT_INODE)
        inode = (struct inode *)data;
    if (!file_name)
        return 0;
    n = strlen(file_name);
    if (n > 255)
        return 0;
    qname.name = file_name;
    qname.len = n;
    qname.hash = full_name_hash(file_name, n);
    return ksu_handle_inode_event(mark, mask, inode, NULL, &qname, cookie);
}
#endif
EOW
  awk -v wf="$D/.ksu310_wrap.inc" "/^static const struct fsnotify_ops ksu_ops = \{/ && !done { while ((getline line < wf) > 0) print line; done=1 } { print }" "$PO" > "$PO.tmp" && mv "$PO.tmp" "$PO"
  sed -i "s/\.handle_inode_event = ksu_handle_inode_event,/.handle_event = ksu_handle_event_310,/" "$PO"
  echo "fix310 fsnotify: handle_event wrapper installed"
fi
sed -i -E "s/full_name_hash\(NULL, ([^,]+), ([^)]+)\)/full_name_hash(\1, \2)/g" "$D/throne_tracker.c" 2>/dev/null || true
echo "fix310 hash: full_name_hash(NULL,..) remaining = $(grep -c "full_name_hash(NULL" "$D/throne_tracker.c" 2>/dev/null || echo 0)"

# --- task_work flags: 3.10 predates TWA_RESUME --------------------------------
if ! grep -q "TWA_RESUME" "$D/kernel_compat.h" 2>/dev/null; then
  printf "\n#ifndef TWA_RESUME\n#define TWA_RESUME true\n#endif\n" >> "$D/kernel_compat.h"
fi
if [ ! -f "$D/compat_pre.h" ]; then
  cat > "$D/compat_pre.h" <<"EOW"
#ifndef KSU_COMPAT_PRE
#define KSU_COMPAT_PRE
#ifndef TWA_RESUME
#define TWA_RESUME true
#endif
#endif
EOW
fi
grep -q "compat_pre.h" "$D/Makefile" || printf "ccflags-y += -include \$(srctree)/drivers/kernelsu/compat_pre.h\n" >> "$D/Makefile"
echo "fix310 task_work: TWA_RESUME shim installed"

# --- 3.10 header scaffolding (idempotent) -------------------------------------
KROOT="$(cd "$1/../.." && pwd)"
[ -d "$KROOT/include/linux" ] || KROOT="$(cd "$1/.." && pwd)"
INC="$KROOT/include/linux"
mkdir -p "$INC/sched"
[ -f "$INC/compiler_types.h" ] || printf '#ifndef _LINUX_COMPILER_TYPES_H\n#define _LINUX_COMPILER_TYPES_H\n#include <linux/compiler.h>\n#include <linux/compiler-gcc.h>\n#endif\n' > "$INC/compiler_types.h"
for h in task_stack signal task mm sched; do
  [ -f "$INC/sched/$h.h" ] || printf '#include <linux/sched.h>\n' > "$INC/sched/$h.h"
done
[ -f "$INC/uaccess.h" ] || printf '#include <asm/uaccess.h>\n' > "$INC/uaccess.h"
[ -f "$INC/input-event-codes.h" ] || printf '#include <uapi/linux/input.h>\n' > "$INC/input-event-codes.h"
echo "fix310 headers: $(ls "$INC/compiler_types.h" 2>/dev/null)"
