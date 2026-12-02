/* compat glue: let Linux 3.18 fs/overlayfs build on Linux 3.10 (msm8916) */
#ifndef OVL310_COMPAT_H
#define OVL310_COMPAT_H

#include <linux/kernel.h>
#include <linux/fs.h>
#include <linux/namei.h>
#include <linux/mount.h>
#include <linux/dcache.h>

/* added in 3.18 */
#define lockless_dereference(p) rcu_dereference(p)

/* 3.10 has no vfs_open(); the CI backport adds it to fs/open.c */
/* 3.10: fs/splice.c has do_splice_direct() but no header prototype */
extern long do_splice_direct(struct file *in, loff_t *ppos, struct file *out,
			     loff_t *opos, size_t len, unsigned int flags);

/* 3.15 renameat2 flags + 3.18 whiteout dev: absent in 3.10 */
#ifndef RENAME_NOREPLACE
#define RENAME_NOREPLACE (1 << 0)
#define RENAME_EXCHANGE  (1 << 1)
#define RENAME_WHITEOUT  (1 << 2)
#endif
#define WHITEOUT_DEV 0

/* 3.18 fs/namei.c check_sticky(): local replacement */
static inline int ovl310_check_sticky(struct inode *dir, struct inode *inode)
{
	if (!(dir->i_mode & S_ISVTX))
		return 0;
	if (uid_eq(current_fsuid(), dir->i_uid))
		return 0;
	if (inode && uid_eq(current_fsuid(), inode->i_uid))
		return 0;
	if (capable_wrt_inode_uidgid(dir, CAP_FOWNER))
		return 0;
	return 1;
}

extern int vfs_open(const struct path *path, struct file *file,
		    const struct cred *cred);

static inline bool ovl310_is_whiteout(struct inode *inode)
{
	return inode && S_ISCHR(inode->i_mode) && inode->i_rdev == 0;
}

#define IS_WHITEOUT(inode) ovl310_is_whiteout(inode)

/* 3.10: vfs_unlink(dir, dentry) without the delegated-inode argument */
static inline int ovl310_vfs_unlink(struct inode *dir, struct dentry *dentry)
{
	return vfs_unlink(dir, dentry);
}

/* 3.10: vfs_link(old_dentry, dir, new_dentry) */
static inline int ovl310_vfs_link(struct dentry *old_dentry, struct inode *dir,
				  struct dentry *new_dentry)
{
	return vfs_link(old_dentry, dir, new_dentry);
}

/* 3.10: vfs_rename has no delegated-inode / flags arguments */
static inline int ovl310_vfs_rename(struct inode *olddir, struct dentry *olddentry,
				    struct inode *newdir, struct dentry *newdentry,
				    unsigned int flags)
{
	if (flags)
		return -EINVAL;
	return vfs_rename(olddir, olddentry, newdir, newdentry);
}

/* 3.18 vfs_whiteout: 3.10 vfs_mknod() already does its own may_create() */
static inline int ovl310_vfs_whiteout(struct inode *dir, struct dentry *dentry)
{
	return vfs_mknod(dir, dentry, S_IFCHR, 0);
}

/* 3.18 clone_private_mount: 3.10 has no user-namespace private clone */
static inline struct vfsmount *ovl310_clone_private_mount(struct path *path)
{
	return mntget(path->mnt);
}

#endif /* OVL310_COMPAT_H */
