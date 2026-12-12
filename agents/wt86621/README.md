# wt86621 — 中国移动 A1 (M623C) 安卓高版本移植

项目：在 CMCC A1 / Wingtech wt86621（MSM8916、1GB RAM、8GB、720p）上跑高版本 Android。
当前阶段：**recovery 已通（OFox 9.0，触屏正常）**，下一步安卓 15.1 侧。

## 已完成（截至 2026-12-12）
- 自编 32 位内核 3.10.108（源：affggh/android_kernel_wingtech_msm8916 lineage-17.1）在 A1 上启动成功；
- aboot 只认原厂 QCDT **v3** 表：用 qcdtclone 克隆原厂表（12 条目，A1 命中 `206/65803/16`）塞入我们的 dtb 后，触屏正常；
- OFox 9.0 设备树 `device/wingtech/wt86621_32`，fstab 用真实路径 `/dev/block/platform/soc.0/7824900.sdhci/by-name/*`；
- 已知问题：电量读数不准（BMS 用了 qrd2000 电池数据，应为 wingtech 3000）、kgsl -22 待查。

## 入口
- 内核：`.github/workflows/kernel-build.yml`（arm-eabi-4.9，defconfig `lineageos_wt86621_defconfig`）
- Recovery：`.github/workflows/build.yml`（OFox 9.0，`fox_wt86621_32`）/ `twrp-build.yml`（TWRP 9.0，暂缓）
- 本地工具：`/sdcard/wt88621/work/`（镜像、日志、qcdtclone、fdt、bootimg、pack）

## 下一步
1. LOS 15.1 侧：拿现成 wt88047 15.1 包（先确认 32/64 位），改 boot + A1 专用 blobs；
2. kgsl / 电池 dt 修正；
3. 原机 system 备份里抽 vendor blobs。
