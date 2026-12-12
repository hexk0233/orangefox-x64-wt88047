# NOTES — 坑

- aboot 只解析 QCDT **v3**；v2 表即使 board-id 匹配也会被忽略（test2 触屏/电量全无效的根因）。
- recovery 里没有 `/dev/block/bootdevice` 链接；必须用 `/dev/block/platform/soc.0/7824900.sdhci/by-name`。
- 7to.img 是 TWRP 3.0.2 套 TWRP 壳（内核 3.10.49-g8f342a2），不是原生 rec。
- CI job 标题写 `(wt88047_64)` 是默认 run-name，不代表实际设备输入，别据此判断产物。
- dt.img 克隆时表头 12 条目全部保留，只替换 A1 命中那条（206/65803/16）指向的 dtb。
