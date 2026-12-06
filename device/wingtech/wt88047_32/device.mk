LOCAL_PATH := device/wingtech/wt88047_32

# 机型身份：红米2 移动版 (HM2014811)。
# 部分刷机包用 ro.product.device / ro.build.product 做机型断言，
# 统一到 HM2014811（assert 列表里同时含 wt88047 与 HM20148xx）。
PRODUCT_PROPERTY_OVERRIDES += \
    ro.product.device=HM2014811 \
    ro.build.product=HM2014811 \
    ro.product.name=wt88047 \
    ro.product.model=Redmi 2 \
    ro.product.brand=Xiaomi \
    ro.product.manufacturer=Xiaomi \
    ro.product.board=MSM8916

# recovery/root/ 下的文件由 TWRP 构建流程自动拷入 ramdisk 根
# （含 sbin/qseecomd、etc/recovery.fstab、init.recovery.*.rc），此处无需再声明
