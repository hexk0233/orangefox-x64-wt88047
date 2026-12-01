LOCAL_PATH := device/wingtech/wt88047_32

PRODUCT_PROPERTY_OVERRIDES += \
    ro.product.model=Redmi 2 \
    ro.product.device=wt88047

# recovery/root/ 下的文件由 TWRP 构建流程自动拷入 ramdisk 根
# （含 sbin/qseecomd、etc/recovery.fstab、init.recovery.*.rc），此处无需再声明
