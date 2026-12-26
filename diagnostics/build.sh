#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
B=${BUILD_TOOLS:-../sdk/android-14}
J=${ANDROID_JAR:-../sdk/android-34/android.jar}
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
mkdir -p "$D/classes" "$D/dex"
"$B/aapt2" compile --dir res -o "$D/res.zip"
"$B/aapt2" link -I "$J" --manifest AndroidManifest.xml -o "$D/base.apk" "$D/res.zip"
java -m jdk.compiler/com.sun.tools.javac.Main -encoding UTF-8 -g:none -source 8 -target 8 -Xlint:-options -proc:none -bootclasspath "$J:$B/core-lambda-stubs.jar" -d "$D/classes" *.java
java -cp "$B/lib/d8.jar" com.android.tools.r8.D8 --min-api 26 --lib "$J" --output "$D/dex" "$D"/classes/studio/varden/diagnostics/*.class
(cd "$D/dex"; zip -q ../base.apk classes.dex)
"$B/zipalign" -f 4 "$D/base.apk" "$D/aligned.apk"
apk=Varden-Diagnostics-2.1.apk
java -jar "$B/lib/apksigner.jar" sign --ks "${KEYSTORE:?}" --ks-pass "file:${PASSWORD_FILE:?}" --v4-signing-enabled false --out "$apk" "$D/aligned.apk"
java -jar "$B/lib/apksigner.jar" verify --verbose --print-certs "$apk"
"$B/zipalign" -c 4 "$apk"
