# OrangeFox / TWRP BoardConfig for wt88047_64 (Xiaomi Redmi 2, MSM8916, 64-bit)
# Derived from the working 64-bit TWRP 3.2.3 image (Treble64-Twrp3230-oemCache-wt88047-20181102)
# and Redmi2BR/android_device_wingtech_wt88047_64.

DEVICE_PATH := device/wingtech/wt88047_64

TARGET_BOARD_PLATFORM := msm8916
TARGET_BOOTLOADER_BOARD_NAME := msm8916
TARGET_BOARD_SUFFIX := _64

# 64-bit userspace (needed for arm64 recovery, same as the existing 64-bit TWRP)
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-a
TARGET_CPU_ABI := arm64-v8a
TARGET_CPU_VARIANT := cortex-a53

TARGET_2ND_ARCH := arm
TARGET_2ND_ARCH_VARIANT := armv7-a-neon
TARGET_2ND_CPU_ABI := armeabi-v7a
TARGET_2ND_CPU_ABI2 := armeabi
TARGET_2ND_CPU_VARIANT := cortex-a53
TARGET_USES_64_BIT_BINDER := true

TARGET_NO_BOOTLOADER := true
TARGET_NO_RADIOIMAGE := true

# Kernel: prebuilt arm64 Image.gz + QCDT table taken from the existing TWRP image
BOARD_KERNEL_CMDLINE := console=ttyHSL0,115200,n8 androidboot.console=ttyHSL0 androidboot.hardware=qcom msm_rtb.filter=0x237 ehci-hcd.park=3 androidboot.bootdevice=7824900.sdhci lpm_levels.sleep_disabled=1 sched_enable_hmp=1 phy-msm-usb.floated_charger_enable=1 buildvariant=userdebug
BOARD_KERNEL_BASE := 0x80000000
BOARD_KERNEL_PAGESIZE := 2048
# msm8916 bootloader layout copied from the working 64-bit TWRP header
BOARD_RAMDISK_OFFSET := 0x02000000
BOARD_TAGS_OFFSET := 0x01e00000
BOARD_SECOND_OFFSET := 0x00f00000
BOARD_KERNEL_IMAGE_NAME := Image.gz
TARGET_PREBUILT_KERNEL := $(DEVICE_PATH)/prebuilt/kernel
TARGET_PREBUILT_DTB := $(DEVICE_PATH)/prebuilt/dt.img
BOARD_MKBOOTIMG_ARGS := --dt $(TARGET_PREBUILT_DTB) --ramdisk_offset 0x02000000 --tags_offset 0x01e00000 --second_offset 0x00f00000

# Partitions
BOARD_BOOTIMAGE_PARTITION_SIZE := 33554432
BOARD_RECOVERYIMAGE_PARTITION_SIZE := 33554432
BOARD_SYSTEMIMAGE_PARTITION_SIZE := 2684354560
BOARD_CACHEIMAGE_PARTITION_SIZE := 335544320
BOARD_USERDATAIMAGE_PARTITION_SIZE := 5939100672
BOARD_PERSISTIMAGE_PARTITION_SIZE := 33554432
BOARD_FLASH_BLOCK_SIZE := 131072

TARGET_USERIMAGES_USE_EXT4 := true
TARGET_USERIMAGES_USE_F2FS := true
BOARD_SUPPRESS_SECURE_ERASE := true

# Recovery
TARGET_RECOVERY_PIXEL_FORMAT := "RGBX_8888"
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery/root/etc/recovery.fstab
TARGET_RECOVERY_LCD_BACKLIGHT_PATH := \"/sys/class/leds/lcd-backlight/brightness\"

# TWRP / OrangeFox flags
TW_THEME := portrait_hdpi
TW_DEVICE_VERSION := wt88047_64-ofox
TW_MAX_BRIGHTNESS := 255
TW_DEFAULT_BRIGHTNESS := 120
TW_SCREEN_BLANK_ON_BOOT := true
TW_NO_USB_STORAGE := false
TW_EXTRA_LANGUAGES := true
TW_INCLUDE_NTFS_3G := false
TW_USE_TOOLBOX := true
TW_INCLUDE_REPACKTOOLS := true
TW_INCLUDE_RESETPROP := false
TW_INCLUDE_LIBRESETPROP := false
BOARD_USES_RECOVERY_AS_BOOT := false

# FDE: the ROM's /data uses encryptable=footer (hardware crypto via qseecomd).
# Kept off in v1 so the first build has no vendor-crypto dependencies.
TW_INCLUDE_CRYPTO := false
TARGET_HW_DISK_ENCRYPTION := false
