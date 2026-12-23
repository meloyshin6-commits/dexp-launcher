# The device-specific product is generated only in a dedicated AOSP checkout.
ifneq ($(wildcard $(LOCAL_DIR)/varden_dz432.mk),)
PRODUCT_MAKEFILES := $(LOCAL_DIR)/varden_dz432.mk
COMMON_LUNCH_CHOICES := varden_dz432-userdebug
endif
