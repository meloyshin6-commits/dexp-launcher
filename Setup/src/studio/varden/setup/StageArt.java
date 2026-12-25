package studio.varden.setup;

import android.graphics.*;
import android.graphics.drawable.Drawable;

/** Static light behind the separate, unscaled-aspect product render. */
final class StageArt extends Drawable {
 private static final int[] KEY={0xff3361ab,0xff3d60be,0xff1569a5,0xff6557c1,0xff2856a3,0xff5146a7,0xff147f92};
 private static final int[] RIM={0x99492c90,0xa658369e,0x96183094,0x91365daa,0x785a3780,0x994f308c,0x9a183190};
 private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.DITHER_FLAG);
 private final int step;
 private final Shader key,rim,foot;
 StageArt(int n){
  step=n;
  if(n<0)n=2; // Settings uses the blue studio background without wizard progress.
  key=new RadialGradient(1240,292,1090,
    new int[]{KEY[n],0xff162a56,0xff0a1026,0xff060915},
    new float[]{0,.42f,.79f,1},Shader.TileMode.CLAMP);
  rim=new RadialGradient(1440,842,720,RIM[n],0x00060915,Shader.TileMode.CLAMP);
  foot=new RadialGradient(0,0,1,0x86030a25,0x00060a1a,Shader.TileMode.CLAMP);
 }
 public int getOpacity(){return PixelFormat.OPAQUE;}
 public void setAlpha(int a){p.setAlpha(a);}
 public void setColorFilter(ColorFilter f){p.setColorFilter(f);}
 public void draw(Canvas c){
  if(getBounds().isEmpty())return;
  c.save();
  c.scale(getBounds().width()/1600f,getBounds().height()/900f);
  p.setColor(Color.WHITE);
  p.setShader(key);c.drawRect(0,0,1600,900,p);
  p.setShader(rim);c.drawRect(0,0,1600,900,p);
  c.save();c.translate(1184,773);c.scale(248,34);
  p.setShader(foot);c.drawCircle(0,0,1,p);
  c.restore();p.setShader(null);
  p.setTextSize(24);p.setTextAlign(Paint.Align.LEFT);
  p.setLetterSpacing(.19f);p.setFakeBoldText(true);
  c.drawText("VΛRDEN",108,94,p);
  p.setLetterSpacing(0);p.setFakeBoldText(false);
  p.setColor(0xffdbeaff);p.setTextAlign(Paint.Align.RIGHT);p.setTextSize(22);
  if(step<0){
   c.drawText("Обновление системы",1484,94,p);
   c.restore();
   return;
  }
  c.drawText((step+1)+"  /  7",1484,94,p);
  for(int i=0;i<7;i++){
   p.setColor(i==step?Color.WHITE:i<step?0xff86dfff:0x42c7ddff);
   c.drawRoundRect(110+i*60,804,159+i*60,810,3,3,p);
  }
  c.restore();
 }
}
