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
