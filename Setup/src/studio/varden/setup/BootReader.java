package studio.varden.setup;

import android.os.SystemClock;
import java.io.IOException;
import java.io.InputStream;
import java.util.concurrent.TimeUnit;
import studio.varden.ota.BootReport;

/** Local Android 12 diagnostics on the setup worker. Never invoke a shell.
 * The only accepted arguments are read operations with constant names.
 * A user build may omit bootctl, or SELinux may decline access. */
final class BootReader implements BootReport.Reader {
    private final long deadline=SystemClock.elapsedRealtime()+3000;
    private final boolean platform;
    BootReader(boolean platform){this.platform=platform;}

    @Override public String property(String key) {
        switch(key){
            case "ro.build.ab_update":
            case "ro.virtual_ab.enabled":
            case "ro.boot.slot_suffix":
                return query("/system/bin/getprop",key);
            default: return null;
        }
    }
    @Override public String boot(String command) {
        if(!platform)return null;
        switch(command){
            case "get-number-slots":
            case "get-current-slot":
            case "get-active-boot-slot":
            case "get-snapshot-merge-status":
                return query("/system/bin/bootctl",command);
            default: return null;
        }
    }
    @Override public boolean successful(int slot) {
        // On Android 12 denial, undefined state and an unsuccessful slot
        // may all have a nonzero exit code. Only accept positive evidence.
        if(!platform||(slot!=0&&slot!=1))return false;
        String number=Integer.toString(slot);
        return "".equals(query("/system/bin/bootctl","is-slot-bootable",number))
                && "".equals(query("/system/bin/bootctl","is-slot-marked-successful",number));
    }

    private String query(String... command) {
        Process process=null;
        try {
            long remaining=deadline-SystemClock.elapsedRealtime();
            if(remaining<=0||Thread.currentThread().isInterrupted())return null;
            process=new ProcessBuilder(command).start();
            process.getOutputStream().close();
            if(!process.waitFor(Math.min(remaining,650),TimeUnit.MILLISECONDS)
                    || process.exitValue()!=0)return null;
            try(InputStream out=process.getInputStream()){
                StringBuilder value=new StringBuilder();
                for(int ch;(ch=out.read())!=-1;){
                    if(ch>127 || value.length()>=48)return null;
                    value.append((char)ch);
                }
                return value.toString().trim();
            }
        } catch(InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch(IOException | RuntimeException unavailable) {
            // No retries with extra permissions.
        } finally {
            if(process!=null){
                if(process.isAlive())process.destroyForcibly();
                try {process.getInputStream().close();}catch(IOException ignored){}
                try {process.getErrorStream().close();}catch(IOException ignored){}
            }
        }
        return null;
    }
}
