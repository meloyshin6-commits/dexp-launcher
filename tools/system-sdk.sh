#!/bin/bash
# This is the compile-only System SDK. Never load code from the jar into a process.
set -euo pipefail
if [[ -n "${ANDROID_SYSTEM_JAR:-}" ]]; then
  test -f "$ANDROID_SYSTEM_JAR"
  echo "$ANDROID_SYSTEM_JAR"
  exit 0
fi
if [[ "${GITHUB_ACTIONS:-}" != true || "${RUNNER_ENVIRONMENT:-}" != github-hosted ]]; then
  echo "Point ANDROID_SYSTEM_JAR at AOSP prebuilts/sdk/31/system/android.jar" >&2
  exit 2
fi
dest=$1/system-31.jar
url=https://raw.githubusercontent.com/msft-mirror-aosp/platform.prebuilts.sdk/3af7c93524be6f51e092b87b17f009f13ee98b43/31/system/android.jar
curl --fail --show-error --silent --retry 2 --max-time 100 --proto '=https' -o "$dest" "$url"
# Same Git blob as the immutable AOSP android-12.0.0_r1 SDK.
test "$(wc -c < "$dest")" = 55631843
test "$(git hash-object "$dest")" = f536eac7d106f20301c4e1d065afe58626cc14b4
echo "$dest"
