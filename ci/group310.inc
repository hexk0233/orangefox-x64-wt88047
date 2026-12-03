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
