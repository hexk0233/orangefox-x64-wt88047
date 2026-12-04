#!/bin/sh
# fsn310.sh - make KernelSU fsnotify observer match Linux 3.10 mark API.
#   3.10: void fsnotify_init_mark(mark, void (*free_mark)(mark))
#         int  fsnotify_add_mark(mark, group, inode, mnt, allow_dups)
#   KSU:  fsnotify_init_mark(m, g)      -> free_mark := group pointer (jumps to data)
#         fsnotify_add_inode_mark(m, inode, 0) -> 4-arg symbol called with 3 args
D="$1/drivers/kernelsu"
P="$D/pkg_observer.c"
[ -f "$P" ] || { echo "fsn310: no pkg_observer.c"; exit 0; }

# 1) provide a real free_mark callback
if ! grep -q "ksu_mark_free_310" "$P"; then
  awk 'BEGIN{done=0}
       /^static int add_mark_on_inode/ && !done {
         print "static void ksu_mark_free_310(struct fsnotify_mark *mark) { kfree(mark); }";
         print "";
         done=1
       }
       {print}' "$P" > "$P.tmp" && mv "$P.tmp" "$P"
fi

# 2) init_mark: group -> real free callback
sed -i 's/fsnotify_init_mark(m, g);/fsnotify_init_mark(m, ksu_mark_free_310);/' "$P"

# 3) add mark: use the public 3.10 helper that takes the group
sed -i 's/fsnotify_add_inode_mark(m, inode, 0)/fsnotify_add_mark(m, g, inode, NULL, 0)/' "$P"

echo "fsn310 done"
grep -nE "ksu_mark_free_310|fsnotify_init_mark|fsnotify_add_mark" "$P" | head -5
