package studio.varden.setup;

import android.graphics.*;
import java.util.Calendar;
import java.util.TimeZone;

/** Project the real Samara time onto the Blender dial in its own local units. */
final class Dial {
 private final Calendar now=Calendar.getInstance(TimeZone.getTimeZone("Europe/Samara"));
 private final Matrix face=new Matrix();
 private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
 Dial(){
  // Project rotateXYZ(11, -22, -8) to Android axes, offset to z=0.43 above the case.
  face.setValues(new float[]{.918161f,-.065833f,-.168001f,.129039f,.982022f,.059243f,0,0,1});
  p.setStyle(Paint.Style.STROKE);p.setStrokeCap(Paint.Cap.ROUND);
 }
 private void line(Canvas c,int color,float width,float start,float end){
  p.setColor(color);p.setStrokeWidth(width);c.drawLine(0,start,0,end,p);
 }
 private void hand(Canvas c,float angle,float length,float width){
  c.save();c.rotate(angle);
  line(c,0xaa071326,width*1.22f,.225f,-length-.014f);
  line(c,0xffb3cde6,width,.199f,-length);
  line(c,Color.WHITE,width*.54f,-.23f,-length+.068f);
  c.restore();
 }
 void draw(Canvas c,int w,int h,long millis){
  now.setTimeInMillis(millis);
  float unit=Math.min(w,h)/7.6f;
  c.save();c.translate(w*.5f,h*.5f);c.scale(unit,unit);c.concat(face);
  c.save();c.translate(0,1.137f);c.rotate(6*now.get(Calendar.SECOND));
  line(c,0xffff725d,.042f,.105f,-.407f);
  p.setStyle(Paint.Style.FILL);c.drawCircle(0,0,.068f,p);p.setStyle(Paint.Style.STROKE);
  c.restore();
  int minutes=now.get(Calendar.MINUTE);
  hand(c,30*now.get(Calendar.HOUR)+minutes*.5f,1.39f,.193f);
  hand(c,6*minutes,1.982f,.13f);
  p.setStyle(Paint.Style.FILL);p.setColor(0xffeaf6ff);c.drawCircle(0,0,.173f,p);
  p.setColor(0xffeb6447);c.drawCircle(0,0,.096f,p);p.setStyle(Paint.Style.STROKE);
  c.restore();
 }
}
