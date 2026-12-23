# Include only from an AOSP product that uses Provision and has no competing setup wizard.
PRODUCT_PACKAGES += VardenTVHome VardenFirstRun
PRODUCT_LOCALES := ru_RU en_US $(filter-out ru_RU en_US,$(PRODUCT_LOCALES))

# Supply only to the Varden product. The device product must not also copy a competing animation.
PRODUCT_COPY_FILES += vendor/varden/tv/boot/bootanimation.zip:$(TARGET_COPY_OUT_SYSTEM)/media/bootanimation.zip

# Default for fresh products. Preserve existing per-channel choices.
PRODUCT_COPY_FILES += vendor/varden/tv/home/assets/sounds/VardenLight.ogg:$(TARGET_COPY_OUT_SYSTEM)/media/audio/notifications/VardenLight.ogg
PRODUCT_PRODUCT_PROPERTIES += ro.config.notification_sound?=VardenLight.ogg

# TV navigation uses standard AudioService effects even outside Home.
PRODUCT_PACKAGE_OVERLAYS += vendor/varden/tv/overlay
PRODUCT_COPY_FILES += \
    vendor/varden/tv/home/assets/sounds/step.ogg:$(TARGET_COPY_OUT_PRODUCT)/media/audio/ui/VardenStep.ogg \
    vendor/varden/tv/home/assets/sounds/select.ogg:$(TARGET_COPY_OUT_PRODUCT)/media/audio/ui/VardenSelect.ogg \
    vendor/varden/tv/home/assets/sounds/back.ogg:$(TARGET_COPY_OUT_PRODUCT)/media/audio/ui/VardenBack.ogg
