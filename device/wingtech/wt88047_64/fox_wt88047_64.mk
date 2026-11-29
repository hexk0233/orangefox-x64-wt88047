$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)
$(call inherit-product, device/wingtech/wt88047_64/device.mk)

PRODUCT_NAME := fox_wt88047_64
PRODUCT_DEVICE := wt88047_64
PRODUCT_BRAND := Xiaomi
PRODUCT_MODEL := Redmi 2
PRODUCT_MANUFACTURER := Xiaomi
