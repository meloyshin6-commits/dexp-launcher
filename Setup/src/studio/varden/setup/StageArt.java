package studio.varden.setup;
import android.graphics.*;
import android.graphics.drawable.Drawable;

/** A single static GPU display list per setup step. Coordinates in a 1600 x 900 safe area. */
final class StageArt extends Drawable {
 private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
 private final int step;
 private Shader ocean,halo;
 private final int white=0xfff0f7ff, lilac=0xffc7caff, sky=0xff92f3ff;
 StageArt(int n){step=n;}
 public int getOpacity(){return PixelFormat.OPAQUE;}
 public void setAlpha(int a){p.setAlpha(a);}
 public void setColorFilter(ColorFilter f){p.setColorFilter(f);}
 private void pen(int color,float width){
  p.setShader(null);p.setColor(color);p.setStyle(width>0?Paint.Style.STROKE:Paint.Style.FILL);
  p.setStrokeWidth(width);p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeJoin(Paint.Join.ROUND);
 }
 private void box(Canvas c,float x,float y,float w,float h,float r){c.drawRoundRect(x,y,x+w,y+h,r,r,p);}
 private void glow(Canvas c,int color){
  pen(white,0);p.setShader(new RadialGradient(0,0,295,color,0x00000000,Shader.TileMode.CLAMP));
  c.drawCircle(0,0,295,p);
 }
 private void remote(Canvas c){
  c.rotate(14);pen(white,0);
  p.setShader(new LinearGradient(-94,-220,85,220,new int[]{0xffedf7ff,0xff798da9,0xff2e3457,0xff8a91bb},null,Shader.TileMode.CLAMP));
  box(c,-90,-225,180,450,49);
  pen(0xff141833,0);box(c,-86,-221,172,427,46);
  pen(white,0);p.setShader(new LinearGradient(-60,-200,61,195,0xff4b5684,0xff131728,Shader.TileMode.CLAMP));box(c,-83,-219,166,425,42);
  pen(0xff101529,0);c.drawCircle(0,-95,72,p);pen(0x75b1caff,2);c.drawCircle(0,-95,72,p);
  pen(0xff293458,0);c.drawCircle(0,-95,49,p);pen(sky,3);c.drawCircle(0,-95,49,p);
  pen(white,3);for(int i=0;i<4;i++){c.drawLine(-4,-154,4,-154,p);c.rotate(90,0,-95);}
  pen(white,0);p.setTextAlign(Paint.Align.CENTER);p.setTextSize(25);c.drawText("OK",0,-86,p);
  pen(0xff161d37,0);c.drawCircle(-35,32,28,p);c.drawCircle(35,32,28,p);box(c,-62,77,54,102,25);c.drawCircle(35,104,28,p);
  pen(white,3);c.drawLine(-31,23,-40,32,p);c.drawLine(-40,32,-31,41,p);
  c.drawLine(-43,104,-27,104,p);c.drawLine(-35,96,-35,112,p);c.drawLine(-43,153,-27,153,p);
  box(c,27,29,16,12,2);c.drawLine(24,30,35,22,p);c.drawLine(35,22,46,30,p);
  c.drawLine(29,97,29,111,p);c.drawLine(41,97,41,111,p);
  pen(sky,0);c.drawCircle(0,-194,4,p);
 }
 public void draw(Canvas c){
  if(getBounds().isEmpty())return;
  c.save();c.scale(getBounds().width()/1600f,getBounds().height()/900f);
  if(ocean==null){
   ocean=new RadialGradient(1370,160,1190,new int[]{0xff325caa,0xff182653,0xff0a1026,0xff060915},null,Shader.TileMode.CLAMP);
   halo=new RadialGradient(1210,830,670,0x985e37b7,0x00060915,Shader.TileMode.CLAMP);
  }
  pen(white,0);p.setShader(ocean);c.drawRect(0,0,1600,900,p);p.setShader(halo);c.drawRect(0,0,1600,900,p);
  pen(white,0);p.setTextSize(23);p.setTextAlign(Paint.Align.LEFT);p.setLetterSpacing(.19f);p.setFakeBoldText(true);
  c.drawText("VΛRDEN",110,95,p);p.setLetterSpacing(0);p.setFakeBoldText(false);
  pen(lilac,0);p.setTextSize(21);p.setTextAlign(Paint.Align.RIGHT);c.drawText((step+1)+"  /  7",1480,95,p);
  for(int i=0;i<7;i++){pen(i<=step?sky:0x34ffffff,0);box(c,110+i*62,804,52,6,3);}
  c.translate(1180,437);glow(c,0x813da7ff);
  for(int i=0;i<4;i++){pen(0x22dbdeff-i*0x05000000,1.5f);c.drawCircle(0,0,236+i*48,p);}
  pen(0x14e3e7ff,0);c.drawCircle(0,0,193,p);
  switch(step){
   case 0:remote(c);break;
   case 1:
    pen(white,8);c.drawCircle(0,0,125,p);c.drawOval(-55,-125,55,125,p);
    c.drawLine(-123,0,123,0,p);pen(sky,6);c.drawLine(-106,-61,106,-61,p);c.drawLine(-106,61,106,61,p);break;
   case 2:
    for(int i=0;i<3;i++){int r=74+i*55;pen(i==0?sky:white,21);c.drawArc(-r,92-r,r,92+r,224,92,false,p);}
    pen(sky,0);c.drawCircle(0,92,18,p);break;
   case 3:
    pen(white,10);c.drawCircle(0,-50,60,p);pen(sky,10);c.drawArc(-115,42,115,192,185,170,false,p);break;
   case 4:
    pen(white,9);c.drawCircle(0,0,125,p);for(int i=0;i<12;i++){pen(0xa6ffffff,4);c.drawLine(0,-101,0,-109,p);c.rotate(30);}
    java.util.Calendar now=java.util.Calendar.getInstance();int min=now.get(java.util.Calendar.MINUTE);
    pen(white,12);c.save();c.rotate(now.get(java.util.Calendar.HOUR)*30+min*.5f);c.drawLine(0,0,0,-58,p);c.restore();
    pen(sky,8);c.rotate(min*6);c.drawLine(0,0,0,-88,p);break;
   case 5:
    pen(white,9);box(c,-139,-86,278,167,15);pen(sky,9);c.drawLine(-69,111,69,111,p);
    pen(0xccb8e4ff,6);for(int i=-3;i<=3;i++){float h=17+(i*i*11)%37;c.drawLine(i*21,-h,i*21,h,p);}break;
   default:pen(sky,10);c.drawCircle(0,0,130,p);pen(white,17);c.drawLine(-66,2,-16,53,p);c.drawLine(-16,53,72,-48,p);
  }
  c.restore();
 }
}
