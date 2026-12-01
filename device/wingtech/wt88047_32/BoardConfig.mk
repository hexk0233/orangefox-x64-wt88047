# OrangeFox / TWRP BoardConfig for wt88047_32 (Xiaomi Redmi 2, MSM8916, 32-bit)
# Kernel + QCDT are taken from the official TWRP 3.7.0 image (kernel 3.10.49-lineageos-gc9e09032078),
# so kernel and device tree are a matched pair from the same release.

DEVICE_PATH := device/wingtech/wt88047_32

TARGET_BOARD_PLATFORM := msm8916
TARGET_BOOTLOADER_BOARD_NAME := msm8916
TARGET_BOARD_SUFFIX := _32

TARGET_ARCH := arm
TARGET_ARCH_VARIANT := armv7-a-neon
TARGET_CPU_ABI := armeabi-v7a
TARGET_CPU_ABI2 := armeabi
TARGET_CPU_VARIANT := cortex-a53

TARGET_NO_BOOTLOADER := true
TARGET_NO_RADIOIMAGE := true

BOARD_KERNEL_CMDLINE := console=ttyHSL0,115200,n8 androidboot.console=ttyHSL0 androidboot.hardware=qcom msm_rtb.filter=0x237 ehci-hcd.park=3 androidboot.bootdevice=7824900.sdhci lpm_levels.sleep_disabled=1 sched_enable_hmp=1 phy-msm-usb.floated_charger_enable=1 buildvariant=userdebug
BOARD_KERNEL_BASE := 0x80000000
BOARD_KERNEL_PAGESIZE := 2048
BOARD_KERNEL_IMAGE_NAME := zImage
TARGET_PREBUILT_KERNEL := $(DEVICE_PATH)/prebuilt/kernel
TARGET_PREBUILT_DTB := $(DEVICE_PATH)/prebuilt/dt.img
# same layout as the official TWRP 3.7.0 header: raddr 0x81000000, tags 0x80000100, second 0x80f00000
BOARD_MKBOOTIMG_ARGS := --dt $(TARGET_PREBUILT_DTB) --ramdisk_offset 0x01000000 --tags_offset 0x00000100 --second_offset 0x00f00000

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

TARGET_RECOVERY_PIXEL_FORMAT := "RGBX_8888"
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery/root/etc/recovery.fstab
TARGET_RECOVERY_LCD_BACKLIGHT_PATH := \"/sys/class/leds/lcd-backlight/brightness\"

TW_THEME := portrait_hdpi
TW_DEVICE_VERSION := wt88047_32-ofox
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

TW_INCLUDE_CRYPTO := false
TARGET_HW_DISK_ENCRYPTION := false
