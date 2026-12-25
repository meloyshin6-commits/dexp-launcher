package studio.varden.lab;

import android.app.Activity;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.media.MediaFormat;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.Surface;
import android.view.Gravity;
import android.widget.FrameLayout;
import studio.varden.hud.VardenCard;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import java.io.DataInputStream;
import java.nio.ByteBuffer;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicIntegerArray;
import java.util.concurrent.atomic.AtomicLongArray;

/** AVD-only foreground playback. No network, launcher assets or real account data. */
public final class SwitchProbe extends Activity implements SurfaceHolder.Callback {
    static final String TAG="VardenAvTest";
    private int rate,part,frames;
    private Thread worker;
    private SurfaceView video;
    private VardenCard card;
    private int stage=-1;
    private long opened;
    private boolean starting;
    private final AtomicLongArray committed=new AtomicLongArray(3);
    private final long[] requested=new long[3], prepared=new long[3], drawing=new long[3];
    private final AtomicLongArray replaced=new AtomicLongArray(3);
    private AtomicLongArray renderedAt;
    private final CountDownLatch lastFrame=new CountDownLatch(1);
    private final AtomicIntegerArray rendered=new AtomicIntegerArray(3);
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        opened=System.nanoTime();
        rate=getIntent().getIntExtra("fps",30)==60?60:30;
        part=rate*3/2;
        frames=part*3;
        renderedAt=new AtomicLongArray(frames);
        video=new SurfaceView(this);
        video.getHolder().addCallback(this);
        FrameLayout root=new FrameLayout(this);
        root.addView(video,new FrameLayout.LayoutParams(-1,-1));
        video.setFocusableInTouchMode(true);
        card=new VardenCard(this);
        card.hideNow();
        FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.CENTER_HORIZONTAL);
        lp.topMargin=card.margin();root.addView(card,lp);
        setContentView(root);
        video.requestFocus();
        root.getViewTreeObserver().addOnDrawListener(()->{
            if(stage>=0&&drawing[stage]==0&&visibleWithFocus())drawing[stage]=System.nanoTime();
        });
        root.getViewTreeObserver().addOnGlobalFocusChangeListener((oldView,newView)->{
            if(stage>=0 && oldView==video)replaced.compareAndSet(stage,0,System.nanoTime());
        });
    }
    private boolean visibleWithFocus(){
        return video.hasFocus()&&!card.hasFocus()&&card.isShown()&&card.getAlpha()>.8f
                &&card.getWidth()>0&&card.getHeight()>0;
    }
    private void observeCard(int segment,long started){
        if(stage!=segment||committed.get(segment)!=0||!card.isAttachedToWindow())return;
        if(visibleWithFocus()&&card.isHardwareAccelerated()){
            // A root OnDraw can precede the actual card frame. Wait for submission.
            card.getViewTreeObserver().registerFrameCommitCallback(()->{
                long now=System.nanoTime();
                if(stage==segment&&visibleWithFocus()&&drawing[segment]>=prepared[segment]
                        &&committed.compareAndSet(segment,0,now))
                    Log.i(TAG,"Card committed segment="+segment+" ms="+((now-started)/1000000)
                            +" queuedToCommitMs="+((now-requested[segment])/1000000)
                            +" dispatchUs="+((started-requested[segment])/1000)
                            +" prepareUs="+((prepared[segment]-started)/1000)
                            +" waitDrawUs="+((drawing[segment]-prepared[segment])/1000)
                            +" drawToCommitUs="+((now-drawing[segment])/1000));
            });
            // A single invalidation is enough. Extra draws while the first one
            // is queued contend with the decoder and make the probe intrusive.
            card.invalidate();
            return;
        }
        // Only retry waiting for focus. The overlap assertion independently
        // fails if the commit never arrives before the next segment.
        if(System.nanoTime()-started<1200000000L)
            card.postOnAnimationDelayed(()->observeCard(segment,started),60);
        else Log.w(TAG,"Unconfirmed card segment="+segment+" focus="+video.hasFocus()
                +" alpha="+card.getAlpha()+" hardware="+card.isHardwareAccelerated());
    }
    private void preview(int segment,long queued){
        // Synthetic events in this player's own window, no permissions or system volume changes.
        long now=System.nanoTime();
        if(stage>=0)replaced.compareAndSet(stage,0,now);
        stage=segment;
        requested[segment]=queued;
        // The startup preview was hidden before the decoder started. Its bounds
        // must remain usable and the new content must not request a parent layout.
        boolean ready=card.getWidth()>0&&card.getHeight()>0;
        if(segment==0)card.volume(0,15,9,false);
        else if(segment==1)card.notice(VardenCard.INFO,"Уведомление","Проверка во время видео");
        else card.volume(0,15,9,true);
        card.reveal();
        prepared[segment]=System.nanoTime();
        if(segment!=1&&card.getTranslationY()!=0f)
            Log.e(TAG,"FAIL Volume should be stationary on first frame");
        if(!ready||card.isLayoutRequested()||card.getAlpha()!=1f||!card.isShown()){
            Log.e(TAG,"FAIL Card was not immediately ready for segment "+segment);
        }
        observeCard(segment,now);
    }
    public void surfaceChanged(SurfaceHolder h,int fmt,int w,int height) {}
    public void surfaceDestroyed(SurfaceHolder h) {
        if(worker!=null)worker.interrupt();
    }
    public void surfaceCreated(SurfaceHolder h) {
        if(worker!=null||starting)return;
        starting=true;
        // surfaceCreated happens inside the first layout and may precede the window's
        // first frame by seconds. Measure that phase separately from in-player overlays.
        video.post(()->{
            if(!video.isAttachedToWindow())return;
            video.getViewTreeObserver().registerFrameCommitCallback(()->{
                if(!video.isAttachedToWindow())return;
                long first=System.nanoTime();
                Log.i(TAG,"Activity window committed ms="+((first-opened)/1000000));
                card.notice(VardenCard.INFO,"VΛRDEN","Проверка воспроизведения");
                card.reveal();
                observeStartup(h,first);
            });
            video.getRootView().invalidate();
        });
        video.postDelayed(()->{
            if(worker==null&&!isFinishing())Log.e(TAG,"FAIL No focused startup card in 10 s");
        },10000);
    }
    private void observeStartup(SurfaceHolder h,long first){
        if(worker!=null||!video.isAttachedToWindow()||System.nanoTime()-opened>10000000000L)return;
        if(!visibleWithFocus()||!video.hasWindowFocus()){
            card.postOnAnimationDelayed(()->observeStartup(h,first),30);
            return;
        }
        card.getViewTreeObserver().registerFrameCommitCallback(()->{
            if(!video.isAttachedToWindow()||worker!=null)return;
            if(!visibleWithFocus()||!video.hasWindowFocus()){
                observeStartup(h,first);
                return;
            }
            Log.i(TAG,"First card committed before playback ms="+((System.nanoTime()-first)/1000000));
            card.hideNow();
            video.getViewTreeObserver().registerFrameCommitCallback(()->startDecoder(h));
            video.getRootView().invalidate();
        });
        card.invalidate();
    }
    private void startDecoder(SurfaceHolder h){
        if(worker!=null||!video.isAttachedToWindow()||!h.getSurface().isValid())return;
        worker=new Thread(()->{
            try {
                play(h.getSurface());
            } catch (Exception|AssertionError problem) {
                Log.e(TAG,"FAIL "+problem,problem);
            }
        },"VardenAvCheck");
        worker.start();
    }
    static void require(boolean value,String reason) {
        if(!value)throw new AssertionError(reason);
    }
    static byte[] read(DataInputStream data) throws Exception {
        int n=data.readInt();
        require(n>0&&n<1024*1024,"Invalid test access unit");
        byte[] b=new byte[n];
        data.readFully(b);
        return b;
    }
    private void play(Surface surface) throws Exception {
        final String mime=MediaFormat.MIMETYPE_VIDEO_AVC;
        MediaFormat format=MediaFormat.createVideoFormat(mime,1280,720);
        format.setInteger(MediaFormat.KEY_MAX_WIDTH,1920);
        format.setInteger(MediaFormat.KEY_MAX_HEIGHT,1080);
        format.setInteger(MediaFormat.KEY_FRAME_RATE,rate);
        format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE,1024*1024);
        String adaptive=MediaCodecInfo.CodecCapabilities.FEATURE_AdaptivePlayback;
        format.setFeatureEnabled(adaptive,true);
        String name=new MediaCodecList(MediaCodecList.REGULAR_CODECS).findDecoderForFormat(format);
        require(name!=null,"Adaptive AVC decoder not available");
        try (DataInputStream data=new DataInputStream(getAssets().open("switch"+rate+".bin"))) {
            format.setByteBuffer("csd-0",ByteBuffer.wrap(read(data)));
            format.setByteBuffer("csd-1",ByteBuffer.wrap(read(data)));
            MediaCodec codec=MediaCodec.createByCodecName(name);
            try {
                Log.i(TAG,"Decoder "+name+" softwareOnly="+codec.getCodecInfo().isSoftwareOnly());
                codec.configure(format,surface,null,0);
                codec.setOnFrameRenderedListener((decoder,pts,ns)->{
                    if(pts<0||pts>=frames*1000000L/rate)return;
                    int frame=(int)((pts*rate+500000)/1000000);
                    if(frame>=frames||ns<=0)return;
                    if(renderedAt.compareAndSet(frame,0,ns))rendered.incrementAndGet(frame/part);
                    if(frame==frames-1)lastFrame.countDown();
                },new Handler(Looper.getMainLooper()));
                codec.start();
                decode(codec,data);
            } finally {codec.release();}
        }
    }
    private void decode(MediaCodec codec,DataInputStream data) throws Exception {
        MediaCodec.BufferInfo b=new MediaCodec.BufferInfo();
        int submitted=0,decoded=0;
        long deadline=SystemClock.elapsedRealtime()+30000;
        boolean sentEnd=false;
        long base=0;
        int[] counts=new int[3];
        while(!Thread.currentThread().isInterrupted() && SystemClock.elapsedRealtime()<deadline){
            // Pace input a few frames ahead of the requested source cadence.
            if(!sentEnd && (base==0 || System.nanoTime()+130000000L >= base+submitted*1000000000L/rate)){
                int input=codec.dequeueInputBuffer(5000);
                if(input>=0){
                    if(submitted==frames){
                        codec.queueInputBuffer(input,0,0,frames*1000000L/rate,MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                        sentEnd=true;
                    }else{
                        byte[] packet=read(data);
                        ByteBuffer q=codec.getInputBuffer(input);
                        q.clear();q.put(packet);
                        codec.queueInputBuffer(input,0,packet.length,submitted*1000000L/rate,0);
                        submitted++;
                    }
                }
            }
            int output=codec.dequeueOutputBuffer(b,5000);
            if(output<0)continue;
            boolean picture=b.size>0 && (b.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0;
            if(picture){
                int frame=(int)((b.presentationTimeUs*rate+500000)/1000000);
                require(frame==decoded,"Unexpected frame "+frame+" at "+decoded);
                int seg=frame/part;
                MediaFormat out=codec.getOutputFormat(output);
                int w=out.getInteger("width"),h=out.getInteger("height");
                if(out.containsKey("crop-right")&&out.containsKey("crop-left"))
                    w=out.getInteger("crop-right")-out.getInteger("crop-left")+1;
                if(out.containsKey("crop-bottom")&&out.containsKey("crop-top"))
                    h=out.getInteger("crop-bottom")-out.getInteger("crop-top")+1;
                if(frame%part==0){
                    Log.i(TAG,"frame="+frame+" size="+w+"x"+h);
                    long queued=System.nanoTime();
                    runOnUiThread(()->preview(seg,queued));
                }
                require(w==(seg==1?1920:1280)&&h==(seg==1?1080:720),"Unexpected output: "+out);
                if(base==0)base=System.nanoTime()+30000000L;
                codec.releaseOutputBuffer(output,base+b.presentationTimeUs*1000);
                counts[seg]++;decoded++;
            }else codec.releaseOutputBuffer(output,false);
            if((b.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0)break;
        }
        require(sentEnd&&decoded==frames&&data.read()==-1,"Decoded "+decoded+" of "+frames);
        lastFrame.await(2,TimeUnit.SECONDS);
        Log.i(TAG,"Surface callbacks "+rendered.get(0)+"/"+rendered.get(1)+"/"+rendered.get(2));
        for(int i=0;i<3;i++)require(counts[i]==part&&rendered.get(i)>0,"No presentation for segment "+i);
        // MediaCodec can deliver many callbacks long after presentation. Compare their
        // original System.nanoTime timestamps to the card active at presentation.
        int[] overlap=new int[3];
        for(int i=0;i<frames;i++){
            int seg=i/part;
            long start=committed.get(seg),end=replaced.get(seg),frame=renderedAt.get(i);
            if(start>0&&frame>start&&(end==0||frame<end))overlap[seg]++;
        }
        Log.i(TAG,"Presented after volume / notification / mute commit with player focus "
                +java.util.Arrays.toString(overlap));
        for(int i=0;i<3;i++)require(overlap[i]>0,"No overlap with TV card for segment "+i);
        // These are MediaCodec surface callbacks, not HDMI scanout. Missing
        // callbacks must not silently turn into an apparently smooth frame rate.
        int missing=0,late=0,nonIncreasing=0,measured=0;
        long[] intervals=new long[frames-1];
        for(int i=0;i<frames;i++){
            long now=renderedAt.get(i);
            if(now==0){missing++;continue;}
            if(i==0||renderedAt.get(i-1)==0)continue;
            long dt=now-renderedAt.get(i-1);
            if(dt<=0){nonIncreasing++;continue;}
            intervals[measured++]=dt;
            if(dt*rate>1500000000L)late++;
        }
        java.util.Arrays.sort(intervals,0,measured);
        long p95=measured==0?-1:intervals[(measured*95+99)/100-1]/1000;
        long max=measured==0?-1:intervals[measured-1]/1000;
        Log.i(TAG,"Cadence fps="+rate+" missing="+missing+" nonIncreasing="+nonIncreasing
                +" intervals="+measured+" over1.5x="+late+" p95us="+p95+" maxUs="+max
                +" switchUpUs="+gapAt(part)+" switchDownUs="+gapAt(2*part));
        Log.i(TAG,"PASS "+decoded+" ordered frames 720p -> 1080p -> 720p in one decoder at input "+rate+" fps");
    }
    private long gapAt(int frame){
        long a=renderedAt.get(frame-1),b=renderedAt.get(frame);
        return a>0&&b>a?(b-a)/1000:-1;
    }
}
