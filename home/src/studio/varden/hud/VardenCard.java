package studio.varden.hud;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.*;
import android.text.TextPaint;
import android.text.TextUtils;
import android.view.View;
import android.view.animation.DecelerateInterpolator;

/** One small surface for the SystemUI windows and the Home settings audition. */
public final class VardenCard extends View {
    private static final Shader.TileMode CLAMP = Shader.TileMode.CLAMP;
    public static final int INFO=0, DONE=1, WARNING=2;
    private static final int AUDIO=3, MUTED=4;
    private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final TextPaint label=new TextPaint(Paint.ANTI_ALIAS_FLAG);
    private final TextPaint detail=new TextPaint(Paint.ANTI_ALIAS_FLAG);
    private final DecelerateInterpolator easing=new DecelerateInterpolator();
    private final Typeface medium=Typeface.create("sans-serif-medium",Typeface.NORMAL);
    private final RectF body=new RectF(5,4,427,88);
    private final Shader base=new LinearGradient(5,0,410,106,
            new int[]{0xfc324d70,0xfc192a46,0xfc111a32,0xfc27284d},null,CLAMP);
    private final Shader rim=new LinearGradient(0,0,415,95,
            new int[]{0xb2bdeeff,0x354ebdff,0x274778c6,0x8db8a7ff},null,CLAMP);
    private final Shader level=new LinearGradient(90,60,352,60,
            new int[]{0xff64e7fa,0xff69baff,0xffbaabff},null,CLAMP);
    private final Path speaker=new Path();
    private final float scale;
    private final ValueAnimator slide=new ValueAnimator();
    private int kind=-1, percent=-1;
    private float fraction;
    private String title="",bodyText="",percentage="";
    private String displayTitle="",displayBody="";
    private float numberX;
    private int accent=-1;
    // UI thread only. SystemUI removes its small window on timeout, so keep
    // one immutable-by-convention, text-free background across shows.
    private static Bitmap neutralPlate;
    private Bitmap plate,composite;
    private boolean dirty=true;

    public VardenCard(Context c) {
        super(c);
        android.util.DisplayMetrics m=c.getResources().getDisplayMetrics();
        scale=Math.min(m.widthPixels/1280f,m.heightPixels/720f);
        setFocusable(false);
        setClickable(false);
        setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
        p.setStrokeCap(Paint.Cap.ROUND);
        p.setStrokeJoin(Paint.Join.ROUND);
        speaker.moveTo(32,42);speaker.lineTo(38,42);speaker.lineTo(45,36);
        speaker.lineTo(45,56);speaker.lineTo(38,50);speaker.lineTo(32,50);speaker.close();
        label.setTypeface(medium);
        label.setColor(Color.WHITE);
        detail.setTypeface(Typeface.DEFAULT);
        detail.setColor(0xffd0e0f9);
        detail.setTextSize(16);
        slide.setDuration(125);
        slide.setInterpolator(easing);
        slide.addUpdateListener(a->{fraction=(Float)a.getAnimatedValue();invalidate();});
    }
    public int margin(){return Math.round(32*scale);}
    protected void onMeasure(int w,int h) {
        setMeasuredDimension(resolveSize(Math.round(432*scale),w),resolveSize(Math.round(96*scale),h));
    }
    @Override protected void onSizeChanged(int w,int h,int oldW,int oldH) {
        super.onSizeChanged(w,h,oldW,oldH);
        preparePlate();
        prepareComposite();
    }
    // One background per visible view, rasterized at the panel's actual pixel size.
    // Volume, mute and ordinary notices all use the same material.
    private void preparePlate() {
        int w=getWidth(), h=getHeight();
        if(w<=0||h<=0||kind<0)return;
        int tone=kind==DONE||kind==WARNING?kind:INFO;
        if(plate!=null&&accent==tone&&w==plate.getWidth()&&h==plate.getHeight())return;
        if(tone==INFO&&neutralPlate!=null&&w==neutralPlate.getWidth()&&h==neutralPlate.getHeight()){
            plate=neutralPlate;
            accent=tone;
            dirty=true;
            return;
        }
        int light=tone==DONE?0xff58ead5:tone==WARNING?0xffffc38b:0xff7ddaff;
        int dark=tone==DONE?0xff076d89:tone==WARNING?0xffac536b:0xff4458cc;
        Shader disc=new LinearGradient(29,20,61,73,light,dark,CLAMP);
        Shader halo=new RadialGradient(44,40,81,(light&0xffffff)|0x48000000,0x00223b72,CLAMP);
        Bitmap layer=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);
        layer.setDensity(Bitmap.DENSITY_NONE);
        Canvas c=new Canvas(layer);
        c.scale(w/432f,h/96f);
        paint(0x37000011,null,0);c.drawRoundRect(3,8,429,93,30,30,p);
        paint(Color.WHITE,base,0);c.drawRoundRect(body,27,27,p);
        paint(Color.WHITE,halo,0);c.drawRoundRect(body,27,27,p);
        paint(Color.WHITE,rim,1.3f);c.drawRoundRect(body,27,27,p);
        paint(Color.WHITE,disc,0);c.drawCircle(45,46,25,p);
        paint(0x80e8ffff,null,1);c.drawCircle(45,46,25,p);
        if(tone==INFO&&layer.getAllocationByteCount()<=1536*1024)neutralPlate=layer;
        plate=layer;
        accent=tone;
        dirty=true;
    }
    private void update(int icon,String heading,String message,int value) {
        if(kind==icon&&percent==value&&title.equals(heading)&&bodyText.equals(message)
                &&getVisibility()==VISIBLE&&!animateOut&&plate!=null)return;
        slide.cancel();
        if(percent>=0&&value>=0&&isShown()&&!animateOut&&percent!=value) {
            slide.setFloatValues(fraction,value/100f);slide.start();
        } else fraction=value/100f;
        // Widths are in the card's logical coordinate system. Never shape or
        // truncate unchanged labels on the animation path.
        if(kind<0||!title.equals(heading)||(percent<0)!=(value<0)){
            label.setTextSize(value<0?21:20);
            displayTitle=TextUtils.ellipsize(heading,label,value<0?319:264,
                    TextUtils.TruncateAt.END).toString();
        }
        if(!bodyText.equals(message)){
            displayBody=TextUtils.ellipsize(message,detail,319,TextUtils.TruncateAt.END).toString();
        }
        if(value!=percent){
            percentage=value<0?"":value+"%";
            numberX=401-label.measureText(percentage);
        }
        kind=icon;percent=value;title=heading;bodyText=message;
        preparePlate();
        dirty=true;
        prepareComposite();
        setContentDescription(heading+"  "+(value<0?message:percentage));
        invalidate();
    }
    public void notice(int icon,String heading,String message) {
        update(icon==DONE||icon==WARNING?icon:INFO,heading,message,-1);
    }
    public void volume(int min,int max,int current,boolean muted){
        if(max<=min){update(AUDIO,"Громкость","Регулируется на телевизоре или ресивере",-1);return;}
        int n=muted?0:Math.min(100,Math.max(0,Math.round((current-min)*100f/(max-min))));
        update(n==0?MUTED:AUDIO,n==0?"Звук выключен":"Громкость","",n);
    }
    private void paint(int color,Shader shader,float width){
        p.setColor(color);p.setShader(shader);p.setStrokeWidth(width);
        p.setStyle(width>0?Paint.Style.STROKE:Paint.Style.FILL);
    }
    private void line(Canvas c,float x,float y,float a,float b){c.drawLine(x,y,a,b,p);}
    // Stage an already-sized static card before the next traversal. Never
    // queue an upload for each intermediate position of the animated knob.
    private void prepareComposite(){
        if(!dirty||plate==null||slide.isStarted()||getWidth()==0||getHeight()==0)return;
        if(composite==null||composite.getWidth()!=getWidth()||composite.getHeight()!=getHeight()){
            composite=Bitmap.createBitmap(getWidth(),getHeight(),Bitmap.Config.ARGB_8888);
            composite.setDensity(Bitmap.DENSITY_NONE);
        }else composite.eraseColor(Color.TRANSPARENT);
        render(new Canvas(composite));
        dirty=false;
        if(isHardwareAccelerated())composite.prepareToDraw();
    }
    @Override protected void onDraw(Canvas c) {
        if(plate==null)preparePlate();
        if(plate==null)return;
        if(slide.isStarted()){
            int save=c.save();
            render(c);
            c.restoreToCount(save);
            return;
        }
        prepareComposite();
        if(composite!=null)c.drawBitmap(composite,0,0,null);
    }
    private void render(Canvas c){
        c.drawBitmap(plate,0,0,null);
        c.scale(getWidth()/432f,getHeight()/96f);
        paint(Color.WHITE,null,2.7f);
        if(kind==DONE){line(c,34,46,42,54);line(c,42,54,56,39);}
        else if(kind==INFO||kind==WARNING) {
            line(c,45,kind==INFO?44:36,45,kind==INFO?55:48);
            paint(Color.WHITE,null,0);c.drawCircle(45,kind==INFO?37:55,2,p);
        } else {
            paint(Color.WHITE,null,0);c.drawPath(speaker,p);paint(Color.WHITE,null,2.2f);
            if(kind==MUTED){line(c,51,42,59,50);line(c,51,50,59,42);}
            else {c.drawArc(42,40,53,52,-51,102,false,p);c.drawArc(40,35,59,57,-48,96,false,p);}
        }
        if(percent<0){
            c.drawText(displayTitle,86,bodyText.isEmpty()?53:41,label);
            if(!bodyText.isEmpty())c.drawText(displayBody,86,66,detail);
        } else {
            c.drawText(displayTitle,86,41,label);
            c.drawText(percentage,numberX,41,label);
            paint(0x445d87c3,null,7);line(c,90,62,397,62);
            float x=90+307*fraction;
            if(fraction>0){paint(Color.WHITE,level,7);line(c,90,62,x,62);}
            paint(0x417cd8ff,null,0);c.drawCircle(x,62,11,p);
            paint(Color.WHITE,null,0);c.drawCircle(x,62,6,p);
        }
    }
    public void reveal() {
        if(getVisibility()==VISIBLE&&getAlpha()==1&&!animateOut)return;
        animate().cancel();animateOut=false;
        // Text and level are readable in the very first frame; only position animates.
        // Keep the displacement inside the transparent edge of a SystemUI window.
        setAlpha(1f);
        // A volume key must not start a second animation on the video surface.
        // Repeated levels still use the slider. Keep the entrance for notices.
        if(kind==AUDIO||kind==MUTED){
            setTranslationY(0);
            setVisibility(VISIBLE);
            return;
        }
        if(getVisibility()!=VISIBLE)setTranslationY(-3*scale);
        setVisibility(VISIBLE);
        animate().translationY(0).setDuration(120).setInterpolator(easing).start();
    }
    private boolean animateOut;
    public void dismiss(Runnable end){
        animateOut=true;
        animate().alpha(0).translationY(-5*scale).setDuration(130).withEndAction(()->{hideNow();end.run();}).start();
    }
    public void hideNow(){
        slide.cancel();animate().cancel();animateOut=false;
        // FrameLayout overlay. Keep the measured bounds across shows without
        // drawing, taking focus or triggering another full parent layout.
        setVisibility(INVISIBLE);
    }
    protected void onDetachedFromWindow(){hideNow();plate=null;composite=null;dirty=true;super.onDetachedFromWindow();}
}
