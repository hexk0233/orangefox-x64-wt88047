LOCAL_PATH := device/wingtech/wt86621_32

# CMCC A1 = wt86621 / M623C. Some packages assert on these names.
PRODUCT_PROPERTY_OVERRIDES += \
    ro.product.device=wt86621 \
    ro.build.product=wt86621 \
    ro.product.name=wt86621 \
    ro.product.model=CMCC A1 \
    ro.product.brand=CMCC \
    ro.product.manufacturer=Wingtech \
    ro.product.board=MSM8916
