package studio.varden.setup;

import android.content.Context;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.util.LruCache;
import android.view.animation.PathInterpolator;
import android.widget.ImageView;
import java.io.IOException;
import java.io.InputStream;

/** Independent of network and TV services. No live 3D renderer, no network fetch. */
final class Illustration extends ImageView {
 private static final String[] NAMES={"remote","globe","wifi","account","clock","display","done"};
 private static final String[] DESCRIPTIONS={"Пульт","Глобус","Wi-Fi","Профиль","Часы","Телевизор","Готово"};
 private final HandlerThread thread=new HandlerThread("VardenArt",android.os.Process.THREAD_PRIORITY_BACKGROUND);
 private final Handler ui=new Handler(Looper.getMainLooper());
 private final Handler decode;
 private final AssetManager assets;
 private final LruCache<Integer,Bitmap> images=new LruCache<Integer,Bitmap>(6*1024*1024){
  protected int sizeOf(Integer id,Bitmap image){return image.getAllocationByteCount();}
 };
 private volatile int generation;
 private volatile boolean closed;
 private int displayed=-1;
 private Dial dial;
 @Override protected void onDraw(android.graphics.Canvas canvas){
  super.onDraw(canvas);
  if(displayed==4&&!closed&&isShown()&&getWindowVisibility()==VISIBLE){
   if(dial==null)dial=new Dial();
   long millis=System.currentTimeMillis();
   dial.draw(canvas,getWidth(),getHeight(),millis);
   postInvalidateDelayed(1001-millis%1000);
  }
 }
 Illustration(Context context){
  super(context);
  assets=context.getAssets();
  setScaleType(ScaleType.FIT_CENTER);
  setFocusable(false);
  thread.start();decode=new Handler(thread.getLooper());
 }
 void showScene(int step){
  if(closed||step==displayed)return;
  final int ticket=++generation;
  decode.removeCallbacksAndMessages(null);
  animate().cancel();
  setImageDrawable(null);setContentDescription(null);
  setAlpha(0f);displayed=-1;
  Bitmap cached=images.get(step);
  if(cached!=null){reveal(step,cached);return;}
  decode.post(()->{
   try(InputStream input=assets.open("intro/"+NAMES[step]+".webp")){
    Bitmap image=BitmapFactory.decodeStream(input);
    if(image==null||closed||ticket!=generation)return;
    image.prepareToDraw();
    ui.post(()->{
     if(!closed&&ticket==generation){
      images.put(step,image);
      reveal(step,image);
     }
    });
   }catch(IOException ignored){/* Text and controls stay usable without artwork. */}
  });
 }
 private void reveal(int step,Bitmap image){
  displayed=step;setImageBitmap(image);
  setContentDescription(DESCRIPTIONS[step]);
  setTranslationY(getResources().getDisplayMetrics().heightPixels*.026f);
  animate().alpha(1f).translationY(0)
    .setInterpolator(new PathInterpolator(.19f,.81f,.25f,1f)).setDuration(325).start();
 }
 void dispose(){
  closed=true;generation++;
  animate().cancel();setImageDrawable(null);
  decode.removeCallbacksAndMessages(null);thread.quitSafely();
  ui.removeCallbacksAndMessages(null);images.evictAll();
 }
}
