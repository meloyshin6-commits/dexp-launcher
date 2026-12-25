#!/bin/bash
# Called in the staging tree, after preparation. Builds engineering artifacts only.
set -eo pipefail
export OUT_DIR="$1/out"
export DIST_DIR="$1/dist"
source build/envsetup.sh
lunch varden_dz432-userdebug
check_var(){
 local actual
 actual=$(get_build_var "$1")
 if [[ "$actual" != "$2" ]];then
    printf 'Incompatible %s. Received %s, expected %s\n' "$1" "$actual" "$2" >&2
    exit 2
 fi
}
check_var TARGET_PRODUCT varden_dz432
check_var PRODUCT_MODEL DZ-432
check_var PLATFORM_SDK_VERSION 31
check_var AB_OTA_UPDATER true
check_var PRODUCT_USE_DYNAMIC_PARTITIONS true
case "$(get_build_var TARGET_ARCH)" in
 arm|arm64) ;;
 *) echo 'The DZ-432 is an ARM device. Stopping before build.' >&2; exit 2 ;;
esac
characteristics=$(get_build_var PRODUCT_CHARACTERISTICS)
case " ${characteristics//,/ } " in
 *" tv "*|*" television "*) ;;
 *) echo 'TV board product expected.' >&2; exit 2 ;;
esac
# Request both goals explicitly. Some products skip OTA creation for a plain dist.
m target-files-package otapackage dist
# AOSP 12 puts the OTA in PRODUCT_OUT. Only droidcore-unbundled also distributes
# it automatically. Take only the normal full OTA matching this target-files tag.
shopt -s nullglob
targets=("$DIST_DIR"/varden_dz432-target_files-*.zip)
if (( ${#targets[@]} != 1 )); then
    echo 'Expected exactly one fresh Varden target-files archive.' >&2
    exit 2
fi
file=${targets[0]##*/}
ota=varden_dz432-ota-${file#varden_dz432-target_files-}
source_ota="${ANDROID_PRODUCT_OUT:?Missing Android output directory}/$ota"
if [[ ! -s "$source_ota" || -L "$source_ota" ]]; then
    echo 'Missing matching engineering OTA in the product output.' >&2
    exit 2
fi
if [[ -e "$DIST_DIR/$ota" ]]; then
    cmp "$source_ota" "$DIST_DIR/$ota"
else
    cp "$source_ota" "$DIST_DIR/$ota"
fi
