#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
SDK=${ANDROID_HOME:?Set ANDROID_HOME}
B=${BUILD_TOOLS:-$SDK/build-tools/35.0.0}
J=${ANDROID_JAR:-$SDK/platforms/android-31/android.jar}
if [ ! -f "$J" ] && [ "${GITHUB_ACTIONS:-}" = true ];then
 "$SDK/cmdline-tools/latest/bin/sdkmanager" "platforms;android-31"
fi
test -f "$J"
echo "Compiling against $J"

d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
SYSTEM_JAR=$(bash tools/system-sdk.sh "$d")
python3 tests/tv_audio.py
python3 tests/menu_frames.py --test
bash -n firmware/build.sh
python3 tests/review_h618_test.py
python3 tests/review_dz432_test.py
python3 tests/simulate_dz432_test.py
python3 tests/vendor_test.py
python3 tests/ota_test.py
python3 tests/ota_transport_test.py
python3 tests/review_tx68_6521_test.py
python3 tests/fetch_tx68_test.py
python3 tests/dz432_build_test.py
node --check home/assets/ui.js
node --check home/assets/controls.js
python3 -m py_compile studio/render.py studio/sounds.py tools/integrate_systemui.py
mkdir "$d/host"
javac -encoding UTF-8 -d "$d/host" ota/src/studio/varden/ota/*.java tests/GateTest.java tests/PendingUpdateTest.java tests/BootReportTest.java
java -cp "$d/host" GateTest
java -cp "$d/host" PendingUpdateTest
java -cp "$d/host" BootReportTest
javac -encoding UTF-8 -d "$d/host" home/src/studio/varden/tv/PosterRequests.java tests/PosterRequestsTest.java
java -cp "$d/host" studio.varden.tv.PosterRequestsTest
javac -encoding UTF-8 -d "$d/host" home/src/studio/varden/tv/ActiveDownloads.java tests/ActiveDownloadsTest.java
java -cp "$d/host" studio.varden.tv.ActiveDownloadsTest
javac -encoding UTF-8 -d "$d/host" home/src/studio/varden/tv/CatalogWindow.java tests/CatalogWindowTest.java
java -cp "$d/host" studio.varden.tv.CatalogWindowTest
mkdir "$d/gate"
javac -encoding UTF-8 -source 8 -target 8 -proc:none -bootclasspath "$J:$B/core-lambda-stubs.jar" -d "$d/gate" ota/src/studio/varden/ota/*.java
mkdir "$d/panels"
javac -encoding UTF-8 -source 8 -target 8 -proc:none -bootclasspath "$J:$B/core-lambda-stubs.jar" -d "$d/panels" $(find home/src/studio/varden/hud systemui/src -name '*.java')
for m in home Setup;do
 args=()
 if [ -d "$m/res" ];then "$B/aapt2" compile --dir "$m/res" -o "$d/$m.zip";args+=("$d/$m.zip");fi
 if [ -d "$m/assets" ];then args+=(-A "$m/assets");fi
 if [ "$m" = home ];then args+=(-A Setup/assets);fi
 "$B/aapt2" link -I "$J" --manifest "$m/AndroidManifest.xml" "${args[@]}" -o "$d/$m.pkg"
 "$B/aapt2" dump badging "$d/$m.pkg" > "$d/$m.badging"
 grep -F "targetSdkVersion:'31'" "$d/$m.badging"
 # Both modules must include the same ten lossily compressed RGBA hero renders.
 for scene in remote globe wifi account clock display done grid gear sound;do
   unzip -p "$d/$m.pkg" "assets/intro/$scene.webp" | cmp - "Setup/assets/intro/$scene.webp"
 done
 if [ "$m" = home ];then
   python3 - "$d/$m.pkg" <<'PYTHON'
import sys,zipfile
from pathlib import Path
with zipfile.ZipFile(sys.argv[1]) as z:
 for name in ['VardenLight','step','select','back']:
  path='assets/sounds/'+name+'.ogg'
  assert z.getinfo(path).compress_type==zipfile.ZIP_STORED
  assert z.read(path).startswith(b'OggS') and z.read(path)==Path('home',path).read_bytes()
print('PASS four uncompressed SoundPool resources')
PYTHON
 fi
 mkdir "$d/$m"
 sdk="$J"
 if [ "$m" = Setup ]; then sdk="$SYSTEM_JAR:$d/gate";fi
 javac -encoding UTF-8 -source 8 -target 8 -proc:none -bootclasspath "$sdk:$B/core-lambda-stubs.jar" -d "$d/$m" $(find "$m/src" -name '*.java')
done
