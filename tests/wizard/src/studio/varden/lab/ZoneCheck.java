package studio.varden.lab;

import android.app.Activity;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.provider.Settings;
import android.view.View;
import android.widget.Button;
import java.util.TimeZone;

/** Test-only. Run on a disposable Android 12 AVD with the wizard at step 5. */
public final class ZoneCheck extends Instrumentation {
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        start();
    }
    private static void require(boolean ok, String error) {
        if (!ok) throw new AssertionError(error);
    }
    private static String zone() {
        TimeZone.setDefault(null);
        return TimeZone.getDefault().getID();
    }
    @Override public void onStart() {
        Bundle result = new Bundle();
        UiAutomation automation = null;
        int code = Activity.RESULT_CANCELED;
        try {
            require(Build.VERSION.SDK_INT == 31 && (Build.FINGERPRINT.contains("generic")
                    || Build.HARDWARE.startsWith("ranchu")), "AVD only");
            String before = zone();
            require(!before.equals("Europe/Samara"), "AVD must start outside Samara");
            automation = getUiAutomation();
            automation.adoptShellPermissionIdentity("android.permission.SET_TIME_ZONE");
            Activity activity = startActivitySync(new Intent(Intent.ACTION_MAIN)
                .setClassName("studio.varden.setup", "studio.varden.setup.FirstRun")
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
            waitForIdleSync();
            SystemClock.sleep(600);
            String[] label = {""};
            boolean[] accepted = {false};
            runOnMainSync(() -> {
                View focus = activity.getCurrentFocus();
                if (focus instanceof Button) {
                    label[0] = ((Button)focus).getText().toString();
                    if (label[0].startsWith("Самара")) accepted[0] = focus.performClick();
                }
            });
            require(accepted[0], "Saved step not restored, focused " + label[0]);
            waitForIdleSync();
            for (int i=0; i<30 && !zone().equals("Europe/Samara"); i++) SystemClock.sleep(150);
            require(zone().equals("Europe/Samara"), "System timezone unchanged after selecting Samara");
            require(Settings.Global.getInt(activity.getContentResolver(),
                    Settings.Global.AUTO_TIME_ZONE,1) == 0, "Manual timezone not applied");
            SystemClock.sleep(450);
            result.putString("zone", "PASS " + before + " -> " + zone());
            code = Activity.RESULT_OK;
        } catch (Throwable problem) {
            result.putString("failure", problem.toString());
        } finally {
            if (automation != null) automation.dropShellPermissionIdentity();
            finish(code, result);
        }
    }
}
