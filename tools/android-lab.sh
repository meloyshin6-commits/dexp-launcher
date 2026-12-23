#!/bin/bash
# CI-only disposable AVD. No personal devices, production certificates, or OTA writes.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
image='system-images;android-31;google_apis;x86_64'
sdkmanager 'platforms;android-35' 'build-tools;35.0.0' emulator platform-tools "$image"
d=$(mktemp -d)
mkdir -p lab-shots
export ANDROID_AVD_HOME="$d/avd" ANDROID_SERIAL=emulator-5554
mkdir "$ANDROID_AVD_HOME"
echo no | avdmanager create avd --name varden-ci --package "$image"
cat >> "$ANDROID_AVD_HOME/varden-ci.avd/config.ini" <<'CONFIG'
hw.lcd.height=720
hw.lcd.width=1280
hw.lcd.density=160
hw.initialOrientation=landscape
hw.keyboard=yes
hw.dPad=yes
hw.mainKeys=yes
CONFIG
if [[ -c /dev/kvm && ! -w /dev/kvm ]]; then
 sudo setfacl -m "u:$(id -un):rw" /dev/kvm
fi
adb start-server
emulator @varden-ci -port 5554 -accel on -gpu swiftshader_indirect -no-window -no-snapshot -no-boot-anim -no-audio -no-metrics -timezone Europe/Samara -change-locale ru-RU > "$d/emu.log" 2>&1 &
emu=$!
trap 'tail -12 "$d/emu.log"; kill "$emu" 2>/dev/null || true; rm -rf "$d"' EXIT
B=$ANDROID_HOME/build-tools/35.0.0
J=$ANDROID_HOME/platforms/android-35/android.jar
export CI_SIGN=$(openssl rand -hex 18)
keytool -genkeypair -keystore "$d/lab.p12" -storepass:env CI_SIGN -alias temporary -keyalg RSA -keysize 2048 -validity 2 -dname CN=Ephemeral
for m in Setup;do
 args=()
 if [ -d "$m/res" ];then "$B/aapt2" compile --dir "$m/res" -o "$d/$m.zip";args+=("$d/$m.zip");fi
 if [ -d "$m/assets" ];then args+=(-A "$m/assets");fi
 "$B/aapt2" link -I "$J" --manifest "$m/AndroidManifest.xml" "${args[@]}" -o "$d/$m.apk"
 mkdir "$d/$m"
 javac -encoding UTF-8 -source 8 -target 8 -proc:none -bootclasspath "$J:$B/core-lambda-stubs.jar" -d "$d/$m" $(find "$m/src" -name '*.java')
 "$B/d8" --min-api 26 --lib "$J" --output "$d" $(find "$d/$m" -name '*.class')
 (cd "$d"; zip -q "$m.apk" classes.dex; rm classes.dex)
 "$B/zipalign" -f 4 "$d/$m.apk" "$d/$m-aligned.apk"
 "$B/apksigner" sign --ks "$d/lab.p12" --ks-pass env:CI_SIGN "$d/$m-aligned.apk"
done
unset CI_SIGN
timeout 240 adb wait-for-device
timeout 240 bash -c 'until adb shell getprop sys.boot_completed | grep -q 1; do sleep 2;done'
# -change-locale schedules an asynchronous stop/start after the first
# boot. Wait out the stop and require stable services in the new session.
for round in $(seq 1 50);do
 if grep -Fq 'Restarting framework.' "$d/emu.log"; then break; fi
 sleep 2
done
sleep 48
timeout 240 adb wait-for-device
for round in $(seq 1 50);do
 if adb shell getprop sys.boot_completed | grep -q 1 &&
    adb shell pm path android | grep -q 'package:' &&
    adb shell input keyevent 82;then
    break
 fi
 sleep 3
done
sleep 5
adb shell input keyevent 82
adb shell settings put global auto_time_zone 0
adb shell cmd alarm set-timezone Europe/Samara || true
adb shell getprop persist.sys.timezone
adb shell getprop persist.sys.locale
adb shell svc wifi disable
adb shell svc data disable
adb install --no-incremental "$d/Setup-aligned.apk"
shot(){
 sleep 1
 for attempt in 1 2 3;do
   if adb shell uiautomator dump /sdcard/varden-lab.xml >/dev/null;then
     adb exec-out cat /sdcard/varden-lab.xml > "$d/window"
   else
     : > "$d/window"
   fi
   sleep 0.6
   adb exec-out screencap -p > "lab-shots/$1.png"
   test -s "lab-shots/$1.png"
   if grep -Fq "$2" "$d/window" && { [ -z "${3:-}" ] || grep -Fq "content-desc=\"$3\"" "$d/window"; };then echo "OK $1";return 0;fi
   grep -Eo '(text|content-desc)="[^"]+"' "$d/window" | head -c 460 || true
   sleep 1
 done
 adb shell dumpsys window windows | grep mCurrentFocus || true
 adb logcat -d -t 1500 | grep -Ei 'chromium|AndroidRuntime|VardenWindow' | tail -22 || true
 return 1
}
# Walk the real wizard, first offline and then with a validated network.
# No user credentials, authenticator interaction or provisioning writes.
adb shell am start -W -n studio.varden.setup/.FirstRun
adb shell input keyevent 19
shot 01-remote "Пульт работает" "Пульт"
adb shell input keyevent 23
shot 02-locale "Язык и регион" "Глобус"
adb shell input keyevent 23
shot 03-network "Интернет" "Wi-Fi"
adb shell svc wifi enable
adb shell svc data enable
for attempt in $(seq 1 12); do
 sleep 3
 adb shell input keyevent 4
 sleep 1
 adb shell input keyevent 23
 shot 03b-online "Интернет" "Wi-Fi"
 if grep -Fq 'Войти в Google позже' "$d/window";then break;fi
done
grep -Fq 'Войти в Google позже' "$d/window" || { echo "No validated internet in emulator"; exit 1; }
adb shell input keyevent 23
shot 04-account "Аккаунт Google" "Профиль"
# Go down to Skip without ever selecting the Google authenticator.
grep -Fq 'Пропустить' "$d/window"
if grep -Fq 'Войти в Google' "$d/window";then
 echo "System sign-in option present"
 adb shell input keyevent 20
 sleep 0.6
fi
adb shell uiautomator dump /sdcard/varden-lab.xml >/dev/null
adb exec-out cat /sdcard/varden-lab.xml > "$d/window"
python3 - "$d/window" <<'PYTEST'
import sys, xml.etree.ElementTree as ET
nodes=ET.parse(sys.argv[1]).iter('node')
assert any(n.get('text')=='Пропустить' and n.get('focused')=='true' for n in nodes), 'Skip button must be selected'
PYTEST
adb shell input keyevent 23
shot 05-samara "Самара" "Часы"
# Use the timezone configured on this AVD, without system privileges in Setup.
adb shell input keyevent 20 20 23
shot 06-display "Экран и звук" "Телевизор"
adb shell input keyevent 23
shot 07-finish "Всё готово" "Готово"
