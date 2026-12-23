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
import java.util.concurrent.atomic.AtomicIntegerArray;

/** AVD-only foreground playback. No network, launcher assets or real account data. */
public final class SwitchProbe extends Activity implements SurfaceHolder.Callback {
    static final String TAG="VardenAvTest";
    static final int PART=45, FRAMES=PART*3;
    private Thread worker;
    private VardenCard card;
    private int stage=-1;
    private final AtomicIntegerArray overlayDraws=new AtomicIntegerArray(3);
    private final AtomicIntegerArray concurrentFrames=new AtomicIntegerArray(3);
    private final AtomicIntegerArray rendered=new AtomicIntegerArray(3);
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        SurfaceView view=new SurfaceView(this);
        view.getHolder().addCallback(this);
        FrameLayout root=new FrameLayout(this);
        root.addView(view,new FrameLayout.LayoutParams(-1,-1));
        view.setFocusableInTouchMode(true);
        card=new VardenCard(this);
        card.hideNow();
        FrameLayout.LayoutParams lp=new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.CENTER_HORIZONTAL);
        lp.topMargin=card.margin();root.addView(card,lp);
        setContentView(root);
        view.requestFocus();
        root.getViewTreeObserver().addOnDrawListener(()->{
            if(stage>=0&&view.hasFocus()&&!card.hasFocus()&&card.isShown()&&card.getAlpha()>.8f
                    &&card.getWidth()>0&&card.getHeight()>0)overlayDraws.incrementAndGet(stage);
        });
    }
    private void preview(int segment){
        // Synthetic events in this player's own window, no permissions or system volume changes.
        stage=segment;
        if(segment==0)card.volume(0,15,9,false);
        else if(segment==1)card.notice(VardenCard.INFO,"Уведомление","Проверка во время видео");
        else card.volume(0,15,9,true);
        card.reveal();
        // A hardware animation can finish entirely on RenderThread. Request a settled draw.
        card.postDelayed(()->{if(stage==segment)card.invalidate();},330);
    }
    public void surfaceChanged(SurfaceHolder h,int fmt,int w,int height) {}
    public void surfaceDestroyed(SurfaceHolder h) {
        if(worker!=null)worker.interrupt();
    }
    public void surfaceCreated(SurfaceHolder h) {
        if(worker!=null)return;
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
        format.setInteger(MediaFormat.KEY_FRAME_RATE,30);
        format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE,1024*1024);
        String adaptive=MediaCodecInfo.CodecCapabilities.FEATURE_AdaptivePlayback;
        format.setFeatureEnabled(adaptive,true);
        String name=new MediaCodecList(MediaCodecList.REGULAR_CODECS).findDecoderForFormat(format);
        require(name!=null,"Adaptive AVC decoder not available");
        try (DataInputStream data=new DataInputStream(getAssets().open("switch.bin"))) {
            format.setByteBuffer("csd-0",ByteBuffer.wrap(read(data)));
            format.setByteBuffer("csd-1",ByteBuffer.wrap(read(data)));
            MediaCodec codec=MediaCodec.createByCodecName(name);
            try {
                Log.i(TAG,"Decoder "+name+" softwareOnly="+codec.getCodecInfo().isSoftwareOnly());
                codec.configure(format,surface,null,0);
                codec.setOnFrameRenderedListener((decoder,pts,ns)->{
                    if(pts<0||pts>=FRAMES*1000000L/30)return;
                    int seg=(int)((pts*30+500000)/1000000)/PART;
                    if(seg>=3)return;
                    rendered.incrementAndGet(seg);
                    if(stage==seg&&overlayDraws.get(seg)>0)concurrentFrames.incrementAndGet(seg);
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
            // Pace input a few frames ahead of the simulated 30 Hz source.
            if(!sentEnd && (base==0 || System.nanoTime()+130000000L >= base+submitted*1000000000L/30)){
                int input=codec.dequeueInputBuffer(5000);
                if(input>=0){
                    if(submitted==FRAMES){
                        codec.queueInputBuffer(input,0,0,FRAMES*1000000L/30,MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                        sentEnd=true;
                    }else{
                        byte[] packet=read(data);
                        ByteBuffer q=codec.getInputBuffer(input);
                        q.clear();q.put(packet);
                        codec.queueInputBuffer(input,0,packet.length,submitted*1000000L/30,0);
                        submitted++;
                    }
                }
            }
            int output=codec.dequeueOutputBuffer(b,5000);
            if(output<0)continue;
            boolean picture=b.size>0 && (b.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0;
            if(picture){
                int frame=(int)((b.presentationTimeUs*30+500000)/1000000);
                require(frame==decoded,"Unexpected frame "+frame+" at "+decoded);
                int seg=frame/PART;
                MediaFormat out=codec.getOutputFormat(output);
                int w=out.getInteger("width"),h=out.getInteger("height");
                if(out.containsKey("crop-right")&&out.containsKey("crop-left"))
                    w=out.getInteger("crop-right")-out.getInteger("crop-left")+1;
                if(out.containsKey("crop-bottom")&&out.containsKey("crop-top"))
                    h=out.getInteger("crop-bottom")-out.getInteger("crop-top")+1;
                if(frame%PART==0){
                    Log.i(TAG,"frame="+frame+" size="+w+"x"+h);
                    runOnUiThread(()->preview(seg));
                }
                require(w==(seg==1?1920:1280)&&h==(seg==1?1080:720),"Unexpected output: "+out);
                if(base==0)base=System.nanoTime()+30000000L;
                codec.releaseOutputBuffer(output,base+b.presentationTimeUs*1000);
                counts[seg]++;decoded++;
            }else codec.releaseOutputBuffer(output,false);
            if((b.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0)break;
        }
        require(sentEnd&&decoded==FRAMES&&data.read()==-1,"Decoded "+decoded+" of "+FRAMES);
        SystemClock.sleep(750);
        Log.i(TAG,"Surface callbacks "+rendered.get(0)+"/"+rendered.get(1)+"/"+rendered.get(2));
        for(int i=0;i<3;i++)require(counts[i]==PART&&rendered.get(i)>0,"No presentation for segment "+i);
        Log.i(TAG,"Video callbacks after volume / notification / mute draw with player focus "+concurrentFrames);
        for(int i=0;i<3;i++)require(concurrentFrames.get(i)>0,"No overlap with TV card for segment "+i);
        Log.i(TAG,"PASS "+decoded+" ordered frames 720p -> 1080p -> 720p in one decoder");
    }
}
