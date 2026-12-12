# erase-misc.zip

清掉 A1 的 misc 分区（BCB）。OFox/TWRP 里直接刷这个 zip 即可；也可在终端手动：

```sh
dd if=/dev/zero of=/dev/block/platform/soc.0/7824900.sdhci/by-name/misc bs=4096 count=2
```

成品：`/sdcard/wt88621/erase-misc.zip`（壳脚本 update-binary）。
