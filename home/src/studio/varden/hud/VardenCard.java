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
    private String title="",bodyText="";
    private Shader disc,halo;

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
        slide.setDuration(125);
        slide.setInterpolator(new DecelerateInterpolator());
        slide.addUpdateListener(a->{fraction=(Float)a.getAnimatedValue();invalidate();});
    }
    public int margin(){return Math.round(32*scale);}
    protected void onMeasure(int w,int h) {
        setMeasuredDimension(resolveSize(Math.round(432*scale),w),resolveSize(Math.round(96*scale),h));
    }
    private void update(int icon,String heading,String message,int value) {
        slide.cancel();
        if(icon!=kind){
            int light=icon==DONE?0xff58ead5:icon==WARNING?0xffffc38b:0xff7ddaff;
            int dark=icon==DONE?0xff076d89:icon==WARNING?0xffac536b:0xff4458cc;
            disc=new LinearGradient(29,20,61,73,light,dark,CLAMP);
            halo=new RadialGradient(44,40,81,(light&0xffffff)|0x48000000,0x00223b72,CLAMP);
        }
        if(percent>=0&&value>=0&&isShown()&&getAlpha()>.1f&&percent!=value) {
            slide.setFloatValues(fraction,value/100f);slide.start();
        } else fraction=value/100f;
        kind=icon;percent=value;title=heading;bodyText=message;
        setContentDescription(heading+"  "+(value<0?message:value+"%"));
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
    private void text(Canvas c,String s,float x,float y,float size,float width,boolean bold) {
        label.setTextSize(size);label.setTypeface(bold?medium:Typeface.DEFAULT);
        label.setColor(bold?Color.WHITE:0xffd0e0f9);
        c.drawText(TextUtils.ellipsize(s,label,width,TextUtils.TruncateAt.END).toString(),x,y,label);
    }
    protected void onDraw(Canvas c) {
        c.scale(getWidth()/432f,getHeight()/96f);
        paint(0x37000011,null,0);c.drawRoundRect(3,8,429,93,30,30,p);
        paint(Color.WHITE,base,0);c.drawRoundRect(body,27,27,p);
        paint(Color.WHITE,halo,0);c.drawRoundRect(body,27,27,p);
        paint(Color.WHITE,rim,1.3f);c.drawRoundRect(body,27,27,p);
        paint(Color.WHITE,disc,0);c.drawCircle(45,46,25,p);
        paint(0x80e8ffff,null,1);c.drawCircle(45,46,25,p);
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
            text(c,title,86,bodyText.isEmpty()?53:41,21,319,true);
            if(!bodyText.isEmpty())text(c,bodyText,86,66,16,319,false);
        } else {
            text(c,title,86,41,20,264,true);
            String s=percent+"%";label.setTypeface(medium);label.setTextSize(20);
            text(c,s,401-label.measureText(s),41,20,72,true);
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
        if(getVisibility()!=VISIBLE){setAlpha(0f);setTranslationY(-10*scale);}
        setVisibility(VISIBLE);
        animate().alpha(1).translationY(0).setDuration(155).setInterpolator(new DecelerateInterpolator()).start();
    }
    private boolean animateOut;
    public void dismiss(Runnable end){
        animateOut=true;
        animate().alpha(0).translationY(-5*scale).setDuration(130).withEndAction(()->{hideNow();end.run();}).start();
    }
    public void hideNow(){
        slide.cancel();animate().cancel();animateOut=false;setVisibility(GONE);
    }
    protected void onDetachedFromWindow(){hideNow();super.onDetachedFromWindow();}
}
