#!/bin/bash
# CI-only disposable AVD. No personal devices, production certificates, or OTA writes.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 2
cd "$(dirname "$0")/.."
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
image='system-images;android-31;default;x86_64'
sdkmanager 'platforms;android-31' 'build-tools;35.0.0' emulator platform-tools "$image"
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
adb start-server
start_avd(){
 # The runner can recreate /dev/kvm after the last VM exits. Check access
 # at each cold boot, limited to this user on the disposable hosted VM.
 test -c /dev/kvm
 if [[ ! -r /dev/kvm || ! -w /dev/kvm ]]; then
  sudo setfacl -m "u:$(id -un):rw" /dev/kvm
 fi
 test -r /dev/kvm && test -w /dev/kvm || return 1
 emulator @varden-ci -port 5554 -accel on -gpu swiftshader_indirect -no-window -no-snapshot -no-boot-anim -no-audio -no-metrics >> "$d/emu.log" 2>&1 &
 emu=$!
}
start_avd
clean_lab(){
 local code=$?
 if [[ "$code" != 0 ]];then
  echo "Android lab stopped with code $code"
  timeout 6 adb shell dumpsys window | grep -E 'mCurrentFocus|mFocusedApp' || true
  timeout 6 adb shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME || true
  timeout 6 adb logcat -d -t 800 | grep -Ei 'AndroidRuntime|studio.varden.setup|VardenLab|VardenAvTest' | tail -22 || true
 fi
 tail -12 "$d/emu.log" || true
 # The emulator still writes lock files during shutdown. Reap our own child
 # before removing its private AVD directory. Never turn a test failure green.
 if kill -0 "$emu" 2>/dev/null; then
  timeout 8 adb emu kill >/dev/null 2>&1 || kill -TERM "$emu" 2>/dev/null || true
  local attempt
  for attempt in {1..40}; do
   if ! kill -0 "$emu" 2>/dev/null; then break; fi
   sleep 0.5
  done
  if kill -0 "$emu" 2>/dev/null; then
   echo "Emulator did not exit gracefully"
   kill -KILL "$emu" 2>/dev/null || true
   if (( code == 0 )); then code=1; fi
  fi
 fi
 wait "$emu" 2>/dev/null || true
 if ! rm -rf -- "$d"; then
  if (( code == 0 )); then code=1; fi
 fi
 return "$code"
}
trap clean_lab EXIT
B=$ANDROID_HOME/build-tools/35.0.0
J=$ANDROID_HOME/platforms/android-31/android.jar
export CI_SIGN=$(openssl rand -hex 18)
keytool -genkeypair -keystore "$d/lab.p12" -storepass:env CI_SIGN -alias temporary -keyalg RSA -keysize 2048 -validity 2 -dname CN=Ephemeral
mkdir -p "$d/tests" "$d/streams"
if ! command -v ffmpeg >/dev/null; then
 python3 -m pip install --user imageio-ffmpeg==0.6.0
fi
SYSTEM_JAR=$(bash tools/system-sdk.sh "$d")
for fps in 30 60; do
 python3 tests/avc_fixture.py "$d/streams/switch$fps.bin" "$fps"
done
# Optional, fixed reference for paired menu measurements. Only the source of
# Home is needed. No scripts or workflow files from the earlier tree are run.
modules=(home Setup tests/wizard)
if git log -1 --format=%B | grep -Fxq 'Profile-Home: ecd69cf';then
 ref=ecd69cf082cc121c62b136c99244cef6ec96dffb
 git init -q "$d/ref"
 timeout 75 git -C "$d/ref" fetch -q --depth=1 --no-tags https://github.com/meloyshin6-commits/dexp-launcher.git "$ref"
 test "$(git -C "$d/ref" rev-parse FETCH_HEAD:home)" = f09ede8c9511001bc32fc46f1ca60515725f7a76
 git -C "$d/ref" archive "$ref" home | tar -x -C "$d/ref"
 modules+=(prior)
fi
for m in "${modules[@]}";do
 src="$m"
 if [ "$m" = prior ];then src="$d/ref/home";fi
 args=()
 if [ -d "$src/res" ];then "$B/aapt2" compile --dir "$src/res" -o "$d/$m.zip";args+=("$d/$m.zip");fi
 if [ -d "$src/assets" ];then args+=(-A "$src/assets");fi
 if [[ "$m" = home || "$m" = prior ]];then args+=(-A Setup/assets);fi
 if [ "$m" = tests/wizard ];then args+=(-A "$d/streams");fi
 "$B/aapt2" link -I "$J" --manifest "$src/AndroidManifest.xml" "${args[@]}" -o "$d/$m.apk"
 mkdir "$d/$m"
 sdk="$J"
 extra=()
 if [ "$m" = Setup ];then sdk="$SYSTEM_JAR"; extra+=(ota/src/studio/varden/ota/*.java);fi
 if [ "$m" = tests/wizard ];then extra+=(home/src/studio/varden/hud/VardenCard.java);fi
 javac -encoding UTF-8 -source 8 -target 8 -proc:none -bootclasspath "$sdk:$B/core-lambda-stubs.jar" -d "$d/$m" $(find "$src/src" -name '*.java') "${extra[@]}"
 "$B/d8" --min-api 26 --lib "$sdk" --output "$d" $(find "$d/$m" -name '*.class')
 (cd "$d"; zip -q "$m.apk" classes.dex; rm classes.dex)
 "$B/zipalign" -f 4 "$d/$m.apk" "$d/$m-aligned.apk"
 "$B/apksigner" sign --ks "$d/lab.p12" --ks-pass env:CI_SIGN "$d/$m-aligned.apk"
done
unset CI_SIGN
value(){ timeout 30 adb shell "$@" | tr -d '\r'; }
wait_boot(){
 echo "Waiting for clean boot on $ANDROID_SERIAL"
 for attempt in $(seq 1 60);do
  if ! kill -0 "$emu" 2>/dev/null;then echo "Emulator exited before connecting";return 1;fi
  if timeout 2 adb get-state 2>/dev/null | grep -Fxq device;then break;fi
  sleep 1
 done
 timeout 8 adb wait-for-device
 timeout 150 bash -c 'until adb shell getprop sys.boot_completed | grep -q 1; do sleep 2;done'
 test "$(value getprop ro.kernel.qemu)" = 1 || test "$(value getprop ro.boot.qemu)" = 1
 test "$(value getprop ro.build.version.sdk)" = 31
 timeout 40 adb emu avd name | tr -d '\r' | grep -Fx varden-ci
 sleep 2
 timeout 40 adb shell wm dismiss-keyguard
}
cold_boot(){
 local oldboot newboot attempt
 oldboot=$(value settings get global boot_count)
 echo "Stopping AVD for restart"
 timeout 20 adb emu kill || true
 for attempt in $(seq 1 40);do
  if ! kill -0 "$emu" 2>/dev/null;then break;fi
  sleep 1
 done
 if kill -0 "$emu" 2>/dev/null;then echo "AVD did not shut down";exit 1;fi
 wait "$emu" || true
 sleep 2
 start_avd
 wait_boot
 newboot=$(value settings get global boot_count)
 echo "Boot count $oldboot -> $newboot"
 [[ "$oldboot" =~ ^[0-9]+$ && "$newboot" =~ ^[0-9]+$ && "$newboot" -gt "$oldboot" ]]
}
flags(){
 local device user
 device=$(value settings get global device_provisioned)
 user=$(value settings get secure user_setup_complete)
 echo "Profile flags: device=$device user=$user"
 [[ "$device" == "$1" && "$user" == "$1" ]]
}
check_home(){
 local result
 result=$(value cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME)
 echo "Default HOME: $result"
 grep -Fq studio.varden.tv/.Home <<< "$result"
}
wait_boot
timeout 40 adb shell svc wifi disable
timeout 40 adb shell svc data disable
timeout 40 adb install --no-incremental "$d/Setup-aligned.apk"
timeout 40 adb install -t --no-incremental "$d/tests/wizard-aligned.apk"
# Development permission on this empty emulator only. The lab has no platform keys.
timeout 40 adb shell pm grant studio.varden.setup android.permission.WRITE_SECURE_SETTINGS
shot(){
 sleep 1
 for attempt in 1 2 3;do
   if timeout 14 adb shell uiautomator dump /sdcard/varden-lab.xml >/dev/null;then
     timeout 40 adb exec-out cat /sdcard/varden-lab.xml > "$d/window"
   else
     : > "$d/window"
   fi
   sleep 0.6
   timeout 40 adb exec-out screencap -p > "lab-shots/$1.png"
   test -s "lab-shots/$1.png"
   if grep -Fq "$2" "$d/window" && { [ -z "${3:-}" ] || grep -Fq "content-desc=\"$3\"" "$d/window"; };then echo "OK $1";return 0;fi
   grep -Eo '(text|content-desc)="[^"]+"' "$d/window" | head -c 460 || true
   sleep 1
 done
 timeout 40 adb shell dumpsys window windows | grep mCurrentFocus || true
 timeout 40 adb logcat -d -t 1500 | grep -Ei 'chromium|AndroidRuntime|VardenWindow' | tail -22 || true
 return 1
}
# Fresh app process per run, same boot. Include the very first run. A later
# success must not conceal a failure or count log lines from a previous process.
avc_ok=1
for trial in 1 2 3 4; do
 fps=30
 if [[ $trial == 4 ]]; then fps=60; fi
 expected=$((fps * 9 / 2))
 echo "AVC overlay trial $trial, $fps fps input"
 timeout 40 adb shell am start -W -n studio.varden.lab/.SwitchProbe --ei fps "$fps"
 pid=$(value pidof studio.varden.lab)
 [[ "$pid" =~ ^[0-9]+$ ]]
 for try in $(seq 1 43); do
  sleep 1
  timeout 40 adb logcat -d --pid="$pid" -s VardenAvTest:I > "$d/stream-$trial.log"
  if grep -Eq 'PASS|FAIL' "$d/stream-$trial.log";then break;fi
 done
 cat "$d/stream-$trial.log"
 if ! grep -Fq "PASS $expected ordered frames" "$d/stream-$trial.log" ||
    ! grep -Fq "Cadence fps=$fps " "$d/stream-$trial.log" ||
    grep -Fq 'FAIL' "$d/stream-$trial.log";then avc_ok=0;fi
 timeout 40 adb shell am force-stop studio.varden.lab
done
# Only Varden Home ever holds the product role. Stock Launcher3 is
# present on this AVD, so configure it as on a provisioned test bench.
timeout 40 adb install --no-incremental "$d/home-aligned.apk"
timeout 40 adb shell cmd package set-home-activity --user 0 studio.varden.tv/.Home
check_home
timeout 40 adb shell input keyevent 3
sleep 5
shot 00-configured "studio.varden.tv"
timeout 40 adb shell settings put global device_provisioned 0
timeout 40 adb shell settings put secure user_setup_complete 0
flags 0
sleep 5
timeout 40 adb shell sync
cold_boot
timeout 40 adb shell input keyevent 19
flags 0
check_home
shot 01-remote "Пульт работает" "Пульт"
echo "PASS Wizard visible after cold boot without an activity start"
timeout 40 adb shell input keyevent 23
shot 02-locale "Язык и регион" "Глобус"
timeout 40 adb shell input keyevent 23
shot 03-network "Интернет" "Wi-Fi"
if grep -Fq 'Войти в Google позже' "$d/window";then
 # A validated network exposes the Google step. Do not start account sign-in.
 timeout 40 adb shell input keyevent 23
 shot 03b-google "Аккаунт Google" "Профиль"
 timeout 40 adb shell input keyevent 4
 shot 03c-network "Интернет" "Wi-Fi"
fi
timeout 40 adb shell input keyevent 20 23
shot 04-zone "Самара" "Часы"
timeout 40 adb shell input keyevent 4
shot 05-back "Интернет" "Wi-Fi"
timeout 40 adb shell input keyevent 20 23
sleep 1
# Recreate the process at step 5. Only the test runner can borrow the
# timezone permission. The unmodified wizard must write the actual value.
echo "Running fresh activity from the saved city step"
timeout 40 adb shell am instrument -w studio.varden.lab/.ZoneCheck | tee "$d/zone"
grep -Fq 'zone=PASS' "$d/zone"
echo "System zone $(value getprop persist.sys.timezone)"
test "$(value getprop persist.sys.timezone)" = Europe/Samara
test "$(value settings get global auto_time_zone)" = 0
timeout 40 adb shell am start -W -n studio.varden.setup/.FirstRun
shot 06-display "Экран и звук" "Телевизор"
timeout 40 adb shell input keyevent 23
shot 07-finish "Всё готово" "Готово"
grep -Fq 'Europe/Samara' "$d/window"
# Remove only our own temporary lab package to exercise a missing Home.
# The separate setup process must retain its state.
timeout 40 adb uninstall studio.varden.tv
flags 0
timeout 40 adb shell input keyevent 23
sleep 3
flags 0
shot 07a-retry "Повторить попытку" "Настройка"
grep -Fq 'Ваши настройки сохранены' "$d/window"
if grep -Fq 'Всё готово' "$d/window";then echo "Stale success message";exit 1;fi
# Kill the wizard process. The saved choices and retry screen must be recoverable.
timeout 40 adb shell am force-stop studio.varden.setup
timeout 40 adb install --no-incremental "$d/home-aligned.apk"
# Reinstallation resets roles. Restore the same role as at initial boot.
timeout 40 adb shell cmd package set-home-activity --user 0 studio.varden.tv/.Home
check_home
timeout 40 adb shell am start -W -n studio.varden.setup/.FirstRun
shot 07b-ready "Повторить попытку" "Настройка"
flags 0
timeout 40 adb shell input keyevent 23
sleep 5
flags 1
shot 08-home "studio.varden.tv"
timeout 40 adb shell dumpsys package studio.varden.setup | grep -A8 'disabledComponents:' | grep -F 'studio.varden.setup.FirstRun'
echo "PASS Wizard finished and disabled itself"
mem(){
 echo "AVD snapshot $1"
 timeout 40 adb shell dumpsys meminfo -s studio.varden.tv | grep -E 'TOTAL PSS|TOTAL RSS|TOTAL:' || true
}
mem home
focus_settings(){
 timeout 40 adb shell input keyevent 19
 shot "$2" "studio.varden.tv"
 python3 tests/gear_focus.py "lab-shots/$1.png" "lab-shots/$2.png"
 timeout 40 adb shell input keyevent 23
}
focus_settings 08-home 08a-focus
shot 09-settings "Сеть и интернет"

if cmp -s lab-shots/08-home.png lab-shots/09-settings.png; then
 echo "No visible settings transition"
 exit 1
fi
timeout 40 adb shell input keyevent 20
sleep 0.5
timeout 40 adb shell input keyevent 23
shot 09a-pair "Подключить пульт"
timeout 40 adb shell input keyevent 20 20
sleep 0.5
timeout 40 adb shell input keyevent 23
shot 09b-shortcuts "Wink"
timeout 40 adb shell input keyevent 23
shot 09c-bind "Отмена"
# Synthetic function key. No claim about the physical remote's key codes.
timeout 40 adb shell input keyevent KEYCODE_F5
shot 09d-bound "Назначено"
mem shortcut
timeout 40 adb shell input keyevent 4
sleep 0.6
timeout 40 adb shell input keyevent 4
sleep 0.6
timeout 40 adb shell input keyevent 20
sleep 0.5
timeout 40 adb shell input keyevent 23
shot 10-sound "Звуковой выход"
timeout 40 adb shell input keyevent 20 20 20
sleep 0.6
timeout 40 adb shell input keyevent 23
shot 10a-audio "Звуки пульта"
# Capture before uiautomator's idle wait. The preview reads the real media stream.
preview_card(){
 timeout 40 adb shell input keyevent 23
 sleep 1.65
 timeout 40 adb exec-out screencap -p > "lab-shots/$1.png"
 test -s "lab-shots/$1.png"
 echo "Captured $1"
}
preview_card 10b-volume
timeout 40 adb shell input keyevent 20 20 20 20
sleep 0.6
preview_card 10c-alert
timeout 40 adb logcat -d -s VardenTones:I | tail -10
timeout 40 adb shell input keyevent 4
sleep 0.7
timeout 40 adb shell input keyevent 4
sleep 0.5
timeout 40 adb shell input keyevent 4
sleep 1
timeout 40 adb shell input keyevent 21
sleep 0.5
timeout 40 adb shell input keyevent 23
shot 11-search "Поиск фильмов и приложений"

timeout 40 adb shell am start -W -a android.settings.SETTINGS
sleep 2
mem background
timeout 40 adb shell input keyevent 3
sleep 2
shot 12-resume "studio.varden.tv"
mem resumed
timeout 25 adb logcat -d -s VardenHome:D | grep -F 'Warm resume, refreshing TV channels' | tail -2 || true

# Exercise the shelf and the settings transitions. Android reports host
# software-rendered frames here, not the SoC or third-party video playback.
timeout 40 adb shell dumpsys gfxinfo studio.varden.tv reset >/dev/null
timeout 40 adb shell 'for pass in 1 2 3; do input keyevent 22 22 21 21; input keyevent 19 23; sleep 0.45; input keyevent 20 20 20 19 19 19; sleep 0.45; input keyevent 4; sleep 0.4; done'
timeout 40 adb shell dumpsys gfxinfo studio.varden.tv framestats > "$d/frames"
grep -E 'Total frames rendered|Janky frames:|percentile:' "$d/frames" | head -8 || true
grep -E 'Number (Missed Vsync|High input latency|Slow UI thread|Slow bitmap uploads|Slow issue draw commands|Frame deadline missed)' "$d/frames" | head -8 || true
python3 tests/menu_frames.py "$d/frames"
shot 13-browse "studio.varden.tv"
# Full stop and cold relaunch of the same AVD. No startActivity or Home key
# after start_avd. The saved shortcuts and selected zone must survive.
cold_boot
flags 1
check_home
echo "System zone $(value getprop persist.sys.timezone)"
test "$(value getprop persist.sys.timezone)" = Europe/Samara
test "$(value settings get global auto_time_zone)" = 0
sleep 5
shot 14-cold "studio.varden.tv"
focus_settings 14-cold 14a-focus
shot 15-settings "Сеть и интернет"
timeout 40 adb shell input keyevent 20
sleep 0.6
timeout 40 adb shell input keyevent 23
shot 16-remote "Пульты и Bluetooth"
timeout 40 adb shell input keyevent 20 20
sleep 0.6
timeout 40 adb shell input keyevent 23
shot 17-saved "Назначено"
timeout 40 adb shell input keyevent 4
sleep 1
timeout 40 adb shell input keyevent 20
sleep 0.6
timeout 40 adb shell input keyevent 23
shot 18-probe "Проверка пульта"
timeout 40 adb shell input keyevent KEYCODE_F5
# Android 12 WebView can omit live-region text in the accessibility dump.
# Inspect the actual button and caption compared to the pre-reboot binding.
shot 19-signal "studio.varden.tv"
python3 tests/remote_focus.py lab-shots/{09c-bind,18-probe,19-signal}.png
echo "PASS Cold boot, zone, home, shortcut persistence and F5 recognition"
# Open only the status page from Home. This process is not the board's
# platform wizard. No UpdateEngine access or write should be offered here.
timeout 40 adb shell input keyevent 4 4
sleep 1
timeout 40 adb shell input keyevent 20 20 20 20 20 20 23
sleep 1
timeout 40 adb shell input keyevent 20 20 23
shot 20-updates "Статус и отмена"
timeout 40 adb shell input keyevent 20 20 23
shot 21-update-status "Статус недоступен"
if grep -Fq 'Отменить обновление' "$d/window"; then exit 1; fi
timeout 40 adb shell input keyevent 20 23
shot 22-update-recheck "Статус недоступен"
timeout 40 adb shell input keyevent 20 20 23
shot 22a-boot "Загрузка и возврат"
grep -Fq "Восстановление DEXP" "$d/window"
grep -Fq "Следующий запуск — нет данных" "$d/window"
if grep -Fq 'Переход отменён' "$d/window"; then exit 1; fi
timeout 40 adb shell input keyevent 20 23
shot 22b-boot-refresh "Загрузка и возврат"
timeout 40 adb shell input keyevent 4
shot 22c-status "Статус недоступен"
timeout 40 adb shell input keyevent 4
shot 23-back "studio.varden.tv"
echo "PASS Non-platform wizard leaves update unavailable and returns to Home"
# Do not hide a decoder failure behind passing launcher checks.
test "$avc_ok" = 1
if test -f "$d/prior-aligned.apk";then
 # Both variants on one boot and the same profile, with symmetric order.
 # Reset the process and warm both pages before each block. Down at the end
 # returns focus from the gear to the dock for the next identical cycle.
 cycle='input keyevent 22 22 21 21; input keyevent 19 23; sleep 0.45; input keyevent 20 20 20 19 19 19; sleep 0.45; input keyevent 4; sleep 0.4; input keyevent 20; sleep 0.4'
 trial=0
 for version in prior home home prior;do
  trial=$((trial+1))
  echo "Paired block $trial $version"
  timeout 40 adb install -r --no-incremental "$d/$version-aligned.apk"
  timeout 40 adb shell am start -S -W -n studio.varden.tv/.Home
  sleep 4
  timeout 40 adb shell "$cycle"
  timeout 40 adb shell dumpsys gfxinfo studio.varden.tv reset >/dev/null
  timeout 50 adb shell "for pass in 1 2 3; do $cycle; done"
  frames="$d/frames-$version-$trial"
  timeout 40 adb shell dumpsys gfxinfo studio.varden.tv framestats > "$frames"
  grep -E 'Total frames rendered|Janky frames:|percentile:' "$frames" | head -8 || true
  python3 tests/menu_frames.py "$frames"
  shot "24-$trial-$version" "studio.varden.tv"
  timeout 40 adb shell input keyevent 19 23
  shot "25-$trial-$version" "Сеть и интернет"
 done
 python3 tests/menu_frames.py --compare "$d"
fi
