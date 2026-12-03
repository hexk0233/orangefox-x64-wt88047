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
