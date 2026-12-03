pub fn mount_ext4(source: impl AsRef<Path>, target: impl AsRef<Path>) -> Result<()> {
    let new_loopback = loopdev::LoopControl::open()?
        .next_free()
        .with_context(|| "Failed to alloc loop")?;
    new_loopback
        .with()
        .attach(source.as_ref())
        .with_context(|| "Failed to attach loop")?;
    let lo = new_loopback.path().ok_or(anyhow!("no loop"))?;
    let tgt = target.as_ref();
    match fsopen("ext4", FsOpenFlags::FSOPEN_CLOEXEC) {
        std::result::Result::Ok(fs) => {
            let fsfd = fs.as_fd();
            fsconfig_set_string(fsfd, "source", &lo)?;
            fsconfig_create(fsfd)?;
            let mnt = fsmount(fsfd, FsMountFlags::FSMOUNT_CLOEXEC, MountAttrFlags::empty())?;
            move_mount(
                mnt.as_fd(),
                "",
                CWD,
                tgt,
                MoveMountFlags::MOVE_MOUNT_F_EMPTY_PATH,
            )?;
        }
        std::result::Result::Err(e) => {
            warn!("fsopen ext4 failed: {:#}, fallback to mount(2)", e);
            let src = std::ffi::CString::new(lo.to_string_lossy().to_string())?;
            let dst = std::ffi::CString::new(tgt.to_string_lossy().to_string())?;
            let fst = std::ffi::CString::new("ext4")?;
            let rc = unsafe {
                libc::mount(
                    src.as_ptr(),
                    dst.as_ptr(),
                    fst.as_ptr(),
                    0,
                    std::ptr::null::<libc::c_void>(),
                )
            };
            if rc != 0 {
                return Err(std::io::Error::last_os_error()).with_context(|| "mount(2) ext4 failed");
            }
        }
    }
    Ok(())
}

