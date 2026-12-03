pub fn mount_ext4(source: &str, target: &str) -> Result<()> {
    let new_loopback = loopdev::LoopControl::open()?
        .next_free()
        .with_context(|| "Failed to alloc loop")?;
    new_loopback
        .with()
        .attach(source)
        .with_context(|| "Failed to attach loop")?;
    let lo = new_loopback.path().ok_or(anyhow!("no loop"))?;
    match fsopen("ext4", FsOpenFlags::FSOPEN_CLOEXEC) {
        Ok(fs) => {
            let fsfd = fs.as_fd();
            fsconfig_set_string(fsfd, "source", &lo)?;
            fsconfig_create(fsfd)?;
            let mount = fsmount(fsfd, FsMountFlags::FSMOUNT_CLOEXEC, MountAttrFlags::empty())?;
            move_mount(
                mount.as_fd(),
                "",
                CWD,
                target,
                MoveMountFlags::MOVE_MOUNT_F_EMPTY_PATH,
            )?;
        }
        Err(e) => {
            warn!("fsopen ext4 failed: {:#}, fallback to mount(2)", e);
            mount(Some(lo.as_str()), target, Some("ext4"), MountFlags::empty(), None)?;
        }
    }
    Ok(())
}

