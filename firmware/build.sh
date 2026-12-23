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
check_var PLATFORM_SDK_VERSION 31
check_var AB_OTA_UPDATER true
check_var PRODUCT_USE_DYNAMIC_PARTITIONS true
case "$(get_build_var TARGET_ARCH)" in
 arm|arm64) ;;
 *) echo 'The DZ-432 is an ARM device. Stopping before build.' >&2; exit 2 ;;
esac
case " $(get_build_var PRODUCT_CHARACTERISTICS) " in
 *tv*|*television*) ;;
 *) echo 'TV board product expected.' >&2; exit 2 ;;
esac
m target-files-package dist
