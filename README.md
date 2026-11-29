# wt88047_64 OrangeFox (64-bit) — Redmi 2 / MSM8916

64-bit recovery build tree + GitHub Actions workflow for **Xiaomi Redmi 2 (wt88047)**,
based on the working 64-bit TWRP 3.2.3 image (`Treble64-Twrp3230-oemCache-wt88047`).

## 内容

- `device/wingtech/wt88047_64/` — 设备树（预置 arm64 内核 + QCDT、recovery.fstab、init.rc 片段）
- `.github/workflows/build.yml` — 一键构建（自动挑选 OrangeFox legacy 清单分支）

## 用法

1. GitHub 新建**公有**仓库（名字随意）。
2. 本地解压本 zip，然后：

   ```
   git init && git add -A && git commit -m init
   git branch -M main
   git remote add origin https://github.com/<你>/<repo>.git
   git push -u origin main
   ```

3. 仓库 → Actions → `Build recovery (wt88047_64)` → Run workflow
   - `branch` 留空即可（脚本自动按 9.0 > 10.0 > 8.1 挑 OrangeFox 清单）
4. 构建完成（约 40–90 分钟）在 Run 页面底部下载 artifact `wt88047_64-recovery`，
   内含 `recovery.img` 与 `build.log`。

## 设备事实（已核对）

- 内核：3.10 gzip arm64 `Image.gz`（8,158,881 B）+ QCDT 表 176,128 B，从现有 TWRP 抽出。
- boot header：page 2048、kernel 0x80008000、ramdisk 0x82000000、tags 0x81e00000、dt 0x80f00000。
- 分区：boot/recovery 32 MiB、cache(=vendor) 320 MiB、system ≈2.5 GiB、userdata 5.5 GiB。
- fstab 保持现有 64 位 TWRP 的功能：`/vendor` → by-name/cache、`/cache` → by-name/oem，
  另有 system_image/vendor_image、splash、modemst1/2、firmware、external_sd、usb_otg。

## 已知取舍（v1）

- `TW_INCLUDE_CRYPTO := false`：先保证能编出来；ROM 的 /data 若是 FDE 加密，
  之后需要打开它并补 qseecom / vendor crypto 库（再来一轮）。
- 若 Actions 第一次构建报错，把 `build.log` 末尾 100 行发我，我改树再跑。
