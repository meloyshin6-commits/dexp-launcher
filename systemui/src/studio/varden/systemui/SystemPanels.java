package studio.varden.systemui;

import android.app.*;
import android.content.Context;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.service.notification.NotificationListenerService.Ranking;
import android.service.notification.NotificationListenerService.RankingMap;
import android.service.notification.StatusBarNotification;
import android.view.*;
import android.view.accessibility.AccessibilityManager;
import android.widget.TextView;
import studio.varden.hud.VardenCard;

/** Owned by the TV build of SystemUI. No app overlays or second notification listener. */
public final class SystemPanels {
    private final Context context;
    private final WindowManager wm;
    private final Handler timer=new Handler(Looper.getMainLooper());
    private final Runnable timeout=this::clear;
    private VardenCard shown;
    private String notificationKey;
    private long lastBanner;
    public SystemPanels(Context c) {
        context=c;
        wm=c.getSystemService(WindowManager.class);
    }
    private static boolean television(Context c){
        return (c.getResources().getConfiguration().uiMode & Configuration.UI_MODE_TYPE_MASK)
                ==Configuration.UI_MODE_TYPE_TELEVISION;
    }
    public boolean visible(){return shown!=null;}
    public boolean clear(){
        timer.removeCallbacks(timeout);notificationKey=null;
        if(shown==null)return false;
        VardenCard old=shown;shown=null;
        try{wm.removeViewImmediate(old);}catch(RuntimeException ignored){}
        return true;
    }
    private VardenCard panel(){
        if(shown!=null)return shown;
        VardenCard card=new VardenCard(context);
        card.hideNow();
        return card;
    }
    private void attach(VardenCard card,int type,boolean volume){
        // Set the contents before revealing and measuring the window. A volume
        // indicator only animates its level, a banner also gets an entrance.
        card.reveal();
        if(card==shown)return;
        WindowManager.LayoutParams p=new WindowManager.LayoutParams(-2,-2,type,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE
            |WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,PixelFormat.TRANSLUCENT);
        p.gravity=Gravity.TOP|(volume?Gravity.CENTER_HORIZONTAL:Gravity.END);
        p.x=volume?0:card.margin();p.y=card.margin();
        p.setTitle(volume?"VardenVolume":"VardenNotice");
        wm.addView(card,p);shown=card;
    }
    /** The controller keeps its normal timeout, audio routing and emergency warning. */
    public boolean volume(int type,int min,int max,int value,boolean muted){
        try{
            if(!television(context)||max<=min||wm==null||
                context.getSystemService(AccessibilityManager.class).isTouchExplorationEnabled())return false;
            VardenCard panel=panel();
            panel.volume(min,max,value,muted);
            attach(panel,type,true);
            return true;
        }catch(RuntimeException ignored){clear();return false;}
    }
    public void removed(StatusBarNotification sbn){
        if(notificationKey!=null&&notificationKey.equals(sbn.getKey()))clear();
    }
    /** Called only after TvExtender filtering, initial replay and foreground user checks. */
    public void posted(StatusBarNotification sbn,RankingMap ranks,int type){
        try{
            if(!television(context)||ranks==null||sbn.isOngoing()||wm==null)return;
            Notification n=sbn.getNotification();
            if(n.visibility==Notification.VISIBILITY_SECRET||
                (n.flags&(Notification.FLAG_GROUP_SUMMARY|Notification.FLAG_FOREGROUND_SERVICE))!=0||
                Notification.CATEGORY_TRANSPORT.equals(n.category)||
                Notification.CATEGORY_CALL.equals(n.category)||Notification.CATEGORY_ALARM.equals(n.category))return;
            Ranking r=new Ranking();
            if(!ranks.getRanking(sbn.getKey(),r)||r.getImportance()<NotificationManager.IMPORTANCE_HIGH||
                !r.matchesInterruptionFilter()||r.isSuspended()||r.getSuppressedVisualEffects()!=0)return;
            if(context.getSystemService(KeyguardManager.class).isKeyguardLocked()||
                !context.getSystemService(PowerManager.class).isInteractive()||
                context.getSystemService(NotificationManager.class).getCurrentInterruptionFilter()!=
                NotificationManager.INTERRUPTION_FILTER_ALL)return;
            long now=SystemClock.elapsedRealtime();
            if(lastBanner!=0&&now-lastBanner<4000)return;
            // Do not display sender, title, preview, OTP, arbitrary extras or actions on a shared TV.
            String source="Приложение";
            if(n.visibility==Notification.VISIBILITY_PUBLIC){
                android.content.pm.PackageManager pm=context.getPackageManager();
                source=pm.getApplicationLabel(pm.getApplicationInfo(sbn.getPackageName(),0)).toString()
                    .replaceAll("[\\p{Cc}\\p{Cf}]"," ").trim();
            }
            int ms=context.getSystemService(AccessibilityManager.class)
                .getRecommendedTimeoutMillis(4300,AccessibilityManager.FLAG_CONTENT_TEXT);
            VardenCard panel=panel();
            panel.notice(VardenCard.INFO,"Новое уведомление",source);
            attach(panel,type,false);
            notificationKey=sbn.getKey();lastBanner=now;
            timer.removeCallbacks(timeout);timer.postDelayed(timeout,ms);
        }catch(Exception ignored){clear();}
    }
    public static void toast(Context c,View root,TextView text){
        if(!television(c)||root==null||text==null)return;
        float dp=c.getResources().getDisplayMetrics().density;
        GradientDrawable bg=new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{0xfc324d70,0xfc18263f,0xfc252448});
        bg.setCornerRadius(24*dp);bg.setStroke(Math.max(1,Math.round(dp)),0x858accff);
        int l=root.getPaddingLeft(),t=root.getPaddingTop(),r=root.getPaddingRight(),b=root.getPaddingBottom();
        root.setBackground(bg);root.setPadding(l,t,r,b);text.setTextColor(Color.WHITE);
    }
}
