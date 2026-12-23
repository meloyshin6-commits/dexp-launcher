package studio.varden.tv;

import android.app.NotificationManager;
import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.SoundPool;
import android.os.*;
import android.util.Log;
import android.view.Gravity;
import android.view.accessibility.AccessibilityManager;
import android.widget.FrameLayout;
import studio.varden.hud.VardenCard;

/** Home-only cues. Android delivers application notification sounds through their channels. */
final class Feedback {
    private static final String[] TONES={"step","select","back","VardenLight"};
    private final Context app;
    private final AudioManager audio;
    private final VardenCard card;
    private final Runnable expire;
    private final HandlerThread worker=new HandlerThread("VardenTones");
    private final Handler io;
    private final SoundPool[] pools=new SoundPool[2];
    private final int[] ids=new int[4],playing=new int[2];
    private final boolean[] loaded=new boolean[4];
    private volatile int generation;
    private long lastKey=-1000,lastAlert=-5000;

    Feedback(FrameLayout host){
        app=host.getContext().getApplicationContext();
        audio=app.getSystemService(AudioManager.class);
        card=new VardenCard(host.getContext());card.hideNow();
        FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.START);
        lp.topMargin=lp.leftMargin=card.margin();
        host.addView(card,lp);
        expire=()->card.dismiss(()->{});
        worker.start();
        io=new Handler(worker.getLooper());io.post(this::load);
    }
    private void load(){
        for(int i=0;i<2;i++){
            int usage=i==0?AudioAttributes.USAGE_ASSISTANCE_SONIFICATION:AudioAttributes.USAGE_NOTIFICATION_EVENT;
            try{
                SoundPool pool=new SoundPool.Builder().setMaxStreams(1)
                    .setAudioAttributes(new AudioAttributes.Builder().setUsage(usage)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()).build();
                pools[i]=pool;
                pool.setOnLoadCompleteListener((p,id,status)->{
                    for(int j=0;j<TONES.length;j++)
                        if(pools[j==3?1:0]==p&&ids[j]==id)loaded[j]=status==0;
                    if(loaded[0]&&loaded[1]&&loaded[2]&&loaded[3])Log.i("VardenTones","Four cues decoded");
                });
                for(int j=(i==0?0:3);j<(i==0?3:4);j++){
                    try(AssetFileDescriptor fd=app.getAssets().openFd("sounds/"+TONES[j]+".ogg")){
                        ids[j]=pool.load(fd,1);
                    }catch(Exception e){Log.w("VardenTones","Cue unavailable "+j);}
                }
            }catch(RuntimeException e){Log.w("VardenTones","Output unavailable");}
        }
    }
    void cue(int id){
        if(id<0||id>=4)return;
        final int stamp=generation;
        final long sent=SystemClock.uptimeMillis();
        io.post(()->{
            int i=id==3?1:0;
            if(stamp!=generation||!loaded[id]||SystemClock.uptimeMillis()-sent>180)return;
            if((id==0&&sent-lastKey<100)||(id==3&&sent-lastAlert<1500))return;
            try{
                if(audio==null||audio.isStreamMute(AudioManager.STREAM_MUSIC)||
                    audio.isStreamMute(i==1?AudioManager.STREAM_NOTIFICATION:AudioManager.STREAM_SYSTEM))return;
                NotificationManager nm=app.getSystemService(NotificationManager.class);
                if(nm!=null&&nm.getCurrentInterruptionFilter()!=NotificationManager.INTERRUPTION_FILTER_ALL)return;
                if(stamp!=generation||SystemClock.uptimeMillis()-sent>180)return;
                if(i==1)lastAlert=sent;else lastKey=sent;
                playing[i]=pools[i].play(ids[id],.78f,.78f,1,0,1f);
            }catch(RuntimeException ignored){}
        });
    }
    private void show(int ms){
        card.removeCallbacks(expire);card.reveal();
        AccessibilityManager a=app.getSystemService(AccessibilityManager.class);
        if(Build.VERSION.SDK_INT>=29&&a!=null)ms=a.getRecommendedTimeoutMillis(ms,AccessibilityManager.FLAG_CONTENT_TEXT);
        card.postDelayed(expire,ms);
    }
    void volume(){
        try{
            int stream=AudioManager.STREAM_MUSIC;
            int min=Build.VERSION.SDK_INT>=28?audio.getStreamMinVolume(stream):0;
            card.volume(min,audio.isVolumeFixed()?min:audio.getStreamMaxVolume(stream),
                audio.getStreamVolume(stream),audio.isStreamMute(stream));
            show(4800);
        }catch(RuntimeException ex){notice(2,"Громкость","Уровень звука недоступен",false);}
    }
    void notice(int icon,String title,String body,boolean audible){
        if(title==null||body==null||title.length()>160||body.length()>240)return;
        card.notice(icon,title,body);show(audible?4800:3300);
        if(audible)cue(3);
    }
    void clear(){card.removeCallbacks(expire);card.hideNow();}
    void pause(){
        clear();generation++;
        io.post(()->{for(int i=0;i<2;i++)if(pools[i]!=null&&playing[i]!=0)pools[i].stop(playing[i]);});
    }
    void release(){
        pause();io.post(()->{for(SoundPool pool:pools)if(pool!=null)pool.release();worker.quitSafely();});
    }
}
