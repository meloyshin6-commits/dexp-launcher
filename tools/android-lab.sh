#!/bin/bash
# CI-only disposable AVD. No personal devices, production certificates, or OTA writes.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
image='system-images;android-31;default;x86_64'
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
emulator @varden-ci -port 5554 -accel on -gpu swiftshader_indirect -no-window -no-snapshot -no-boot-anim -no-audio -no-metrics > "$d/emu.log" 2>&1 &
emu=$!
trap 'tail -12 "$d/emu.log"; kill "$emu" 2>/dev/null || true; rm -rf "$d"' EXIT
B=$ANDROID_HOME/build-tools/35.0.0
J=$ANDROID_HOME/platforms/android-35/android.jar
export CI_SIGN=$(openssl rand -hex 18)
keytool -genkeypair -keystore "$d/lab.p12" -storepass:env CI_SIGN -alias temporary -keyalg RSA -keysize 2048 -validity 2 -dname CN=Ephemeral
for m in home Setup;do
 args=()
 if [ -d "$m/res" ];then "$B/aapt2" compile --dir "$m/res" -o "$d/$m.zip";args+=("$d/$m.zip");fi
 if [ -d "$m/assets" ];then args+=(-A "$m/assets");fi
 if [ "$m" = home ];then args+=(-A Setup/assets);fi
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
adb shell input keyevent 82
adb shell svc wifi disable
adb shell svc data disable
adb install "$d/home-aligned.apk"
adb install "$d/Setup-aligned.apk"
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
adb shell am start -W -n studio.varden.setup/.FirstRun
adb shell input keyevent 19
shot 01-remote "Пульт работает" "Пульт"
adb shell input keyevent 23
shot 02-locale "Язык и регион" "Глобус"
adb shell input keyevent 23
shot 03-network "Интернет" "Wi-Fi"
if grep -Fq 'Войти в Google позже' "$d/window";then
 # A validated network exposes the Google step. Do not start account sign-in.
 adb shell input keyevent 23
 shot 03b-google "Аккаунт Google" "Профиль"
 adb shell input keyevent 4
 shot 03c-network "Интернет" "Wi-Fi"
fi
adb shell input keyevent 20 23
shot 04-zone "Самара" "Часы"
adb shell input keyevent 4
shot 05-back "Интернет" "Wi-Fi"
adb shell input keyevent 20 23
sleep 1
adb shell input keyevent 20 20 23
shot 06-display "Экран и звук" "Телевизор"
adb shell input keyevent 23
shot 07-finish "Всё готово" "Готово"
# Do not call system provisioning from an unprivileged test process.
adb shell am start -W -n studio.varden.tv/.Home
sleep 5
shot 08-home "studio.varden.tv"
mem(){
 echo "AVD snapshot $1"
 adb shell dumpsys meminfo -s studio.varden.tv | grep -E 'TOTAL PSS|TOTAL RSS|TOTAL:' || true
}
mem home
adb shell input keyevent 19
sleep 1
adb shell input keyevent 23
shot 09-settings "Сеть и интернет"

if cmp -s lab-shots/08-home.png lab-shots/09-settings.png; then
 echo "No visible settings transition"
 exit 1
fi
adb shell input keyevent 20
sleep 0.5
adb shell input keyevent 23
shot 09a-pair "Подключить пульт"
adb shell input keyevent 20 20
sleep 0.5
adb shell input keyevent 23
shot 09b-shortcuts "Wink"
adb shell input keyevent 23
shot 09c-bind "Отмена"
# Synthetic function key. No claim about the physical remote's key codes.
adb shell input keyevent KEYCODE_F5
shot 09d-bound "Назначено"
mem shortcut
adb shell input keyevent 4
sleep 0.6
adb shell input keyevent 4
sleep 0.6
adb shell input keyevent 20
sleep 0.5
adb shell input keyevent 23
shot 10-sound "Звуковой выход"
adb shell input keyevent 4
sleep 0.5
adb shell input keyevent 4
sleep 1
adb shell input keyevent 21
sleep 0.5
adb shell input keyevent 23
shot 11-search "Поиск фильмов и приложений"

adb shell am start -W -a android.settings.SETTINGS
sleep 2
mem background
adb shell am start -W -n studio.varden.tv/.Home
sleep 2
shot 12-resume "studio.varden.tv"
mem resumed
