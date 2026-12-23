#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
SDK=${ANDROID_HOME:?Set ANDROID_HOME}
B=${BUILD_TOOLS:-$SDK/build-tools/35.0.0}
J=${ANDROID_JAR:-$SDK/platforms/android-35/android.jar}
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
node --check home/assets/ui.js
node --check boot/scene.js
mkdir "$d/host"
javac -encoding UTF-8 -d "$d/host" ota/src/studio/varden/ota/RollbackGate.java tests/GateTest.java
java -cp "$d/host" GateTest
for m in home Setup;do
 args=()
 if [ -d "$m/res" ];then "$B/aapt2" compile --dir "$m/res" -o "$d/$m.zip";args+=("$d/$m.zip");fi
 if [ -d "$m/assets" ];then args+=(-A "$m/assets");fi
 "$B/aapt2" link -I "$J" --manifest "$m/AndroidManifest.xml" "${args[@]}" -o "$d/$m.pkg"
 mkdir "$d/$m"
 javac -encoding UTF-8 -source 8 -target 8 -proc:none -bootclasspath "$J:$B/core-lambda-stubs.jar" -d "$d/$m" $(find "$m/src" -name '*.java')
done
