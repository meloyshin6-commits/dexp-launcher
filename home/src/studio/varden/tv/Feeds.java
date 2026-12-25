package studio.varden.tv;
import android.content.*;
import android.graphics.*;
import android.webkit.WebResourceResponse;
import java.io.*;
import java.net.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

final class Feeds {
 final SharedPreferences cache;
 final File dir;
 private final ActiveDownloads downloads=new ActiveDownloads();
 private final java.util.concurrent.locks.ReentrantLock trimming=new java.util.concurrent.locks.ReentrantLock();
 void setActive(boolean on){
  Runnable cancel=downloads.setActive(on);
  if(cancel!=null)worker(cancel).start();
 }
 private boolean current(int ticket){return downloads.current(ticket);}
 static Thread worker(Runnable work){
  return new Thread(()->{
   android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND);
   work.run();
  },"VardenCatalog");
 }
 final ExecutorService pool=Executors.newFixedThreadPool(2,Feeds::worker);
 final Runnable changed;
 final ExecutorService prefetch=Executors.newSingleThreadExecutor(Feeds::worker);
 private final PosterRequests posters=new PosterRequests();
 static final String WEATHER="https://api.open-meteo.com/v1/forecast?latitude=53.20&longitude=50.15&current=temperature_2m,weather_code";
 Feeds(Context c,Runnable r){
  cache=c.getSharedPreferences("feeds",0);dir=new File(c.getCacheDir(),"art");dir.mkdirs();changed=r;
 }
 void weather(boolean enabled){
  cache.edit().putBoolean("showWeather",enabled).apply();
  if(enabled)update(false);
 }
 private void download(String address,int limit,int ticket,OutputStream out)throws Exception{
  if(!current(ticket))throw new InterruptedIOException();
  HttpURLConnection c=(HttpURLConnection)new URL(address).openConnection();
  c.setConnectTimeout(8500);c.setReadTimeout(15000);c.setInstanceFollowRedirects(false);
  c.setRequestProperty("Accept-Language","ru-RU,ru;q=0.9");
  if(!downloads.register(ticket,c))throw new InterruptedIOException();
  try{
   if(!current(ticket))throw new InterruptedIOException();
   if(c.getResponseCode()!=200)throw new IOException();
   if(!current(ticket))throw new InterruptedIOException();
   try(InputStream in=c.getInputStream()){
    byte[] b=new byte[16384];int n,total=0;
    while((n=in.read(b))!=-1){
     if(!current(ticket))throw new InterruptedIOException();
     if((total+=n)>limit)throw new IOException();
     out.write(b,0,n);
    }
   }
  }finally{downloads.finish(c);}
 }
 String snapshot(){
  JSONObject data=new JSONObject();
  try{
   for(String s:Catalog.sources)data.put(s,new JSONArray(cache.getString(s,"[]")));
   if(cache.getBoolean("showWeather",false)&&System.currentTimeMillis()-cache.getLong("stamp3",0)<7200000)data.put("temp",cache.getString("temp",""));
  }catch(Exception ignored){}
  return data.toString();
 }
 long last;
 final boolean[] running=new boolean[4];
 synchronized void update(boolean force){
  final int ticket=downloads.generation();
  long now=System.currentTimeMillis();if(!current(ticket)||pool.isShutdown()||(force&&now>=last&&now-last<5000))return;
  if(force)last=now;
  for(int k=0;k<4;k++){
   final int i=k;
   if(i==3&&!cache.getBoolean("showWeather",false))continue;
   long age=now-cache.getLong("stamp"+i,0);
   if(running[i]||(!force&&age>=0&&age<(i==3?1800000:14400000)))continue;
   running[i]=true;
   pool.execute(()->{
    try{
     if(!current(ticket))return;
     ByteArrayOutputStream bytes=new ByteArrayOutputStream();
     download(i==3?WEATHER:Catalog.urls[i],i==3?256000:4800000,ticket,bytes);
     if(!current(ticket))return;
     String html=bytes.toString("UTF-8");
     String value=i==3?Math.round(new JSONObject(html).getJSONObject("current").getDouble("temperature_2m"))+"°":new Catalog().parse(i,html).toString();
     if(!current(ticket))return;
     cache.edit().putString(i==3?"temp":Catalog.sources[i],value).putLong("stamp"+i,System.currentTimeMillis()).apply();
     changed.run();
     if(i!=3&&!prefetch.isShutdown())prefetch.execute(()->{
      try{
       JSONArray entries=new JSONArray(value);
       for(int j=0;j<Math.min(3,entries.length())&&current(ticket);j++){
        String src=entries.getJSONObject(j).getString("image");
        if(!valid(src))continue;
        File existing=new File(dir,UUID.nameUUIDFromBytes(src.getBytes("UTF-8")).toString());
        if(existing.exists()&&System.currentTimeMillis()-existing.lastModified()<=86400000L)continue;
        WebResourceResponse response=art(URLEncoder.encode(src,"UTF-8"),ticket,true);
        if(response.getData()!=null)response.getData().close();
       }
      }catch(Exception ignored){}
     });
    }catch(Exception ignored){}finally{synchronized(Feeds.this){
     running[i]=false;
     // A fast round trip through another app may have interrupted this refresh.
     if(ticket!=downloads.generation())update(false);
    }}
   });
  }
  pool.execute(()->trim(ticket));
 }
 // Filesystem work must never hold the monitor used by foreground refresh.
 private void trim(int ticket){
  if(!current(ticket)||!trimming.tryLock())return;
  try{
   File[] files=dir.listFiles();if(files==null)return;
   Arrays.sort(files,(a,b)->Long.compare(b.lastModified(),a.lastModified()));
   long bytes=0;for(File f:files){
    if(!current(ticket))return;
    if(f.getName().endsWith(".tmp")){if(System.currentTimeMillis()-f.lastModified()>3600000)f.delete();continue;}
    if((bytes+=f.length())>48000000)f.delete();
   }
  }finally{trimming.unlock();}
 }
 static boolean valid(String s){
  try{URL u=new URL(s);String h=u.getHost();
   return u.getProtocol().equals("https")&&u.getUserInfo()==null&&u.getPort()==-1&&
    (h.equals("thumbs.dfs.ivi.ru")||h.equals("static.kion.ru")||h.equals("api.start.ru")||h.endsWith(".yandex.net")||h.endsWith(".yandex.ru")||
     h.endsWith(".kinopoisk.ru")||h.endsWith(".okko.tv")||h.endsWith(".okko.sport")||
     h.endsWith(".ivi.ru")||h.endsWith(".ytimg.com")||h.endsWith(".vkuserphoto.ru")||
     h.endsWith(".vkusercdn.ru")||h.endsWith(".vk.com")||h.endsWith(".start.ru"));
  }catch(Exception e){return false;}
 }
 WebResourceResponse art(String path){return art(path,downloads.generation(),false);}
 private boolean storePoster(String address,File file,int ticket)throws Exception{
  // Stream to disk, then sample the JPEG. Avoid keeping both a 7 MB buffer
  // and a second copy of the encoded photo next to the decoded bitmap.
  File raw=File.createTempFile("source",".tmp",dir),out=null;
  try{
   try(FileOutputStream stream=new FileOutputStream(raw)){download(address,7000000,ticket,stream);}
   if(!current(ticket))return false;
   BitmapFactory.Options opt=new BitmapFactory.Options();opt.inJustDecodeBounds=true;
   BitmapFactory.decodeFile(raw.getPath(),opt);
   if(opt.outWidth<1||opt.outHeight<1||opt.outWidth>8500||opt.outHeight>8500)return false;
   opt.inJustDecodeBounds=false;opt.inSampleSize=1;
   while(opt.outWidth/opt.inSampleSize>1920||opt.outHeight/opt.inSampleSize>1200)opt.inSampleSize*=2;
   if(!current(ticket))return false;
   Bitmap bm=BitmapFactory.decodeFile(raw.getPath(),opt);if(bm==null)return false;
   try{
    if(!current(ticket))return false;
    // Keep an original JPEG only after confirming that it decodes.
    if(opt.inSampleSize==1&&"image/jpeg".equals(opt.outMimeType))return raw.renameTo(file);
    out=File.createTempFile("img",".tmp",dir);
    try(FileOutputStream stream=new FileOutputStream(out)){
     if(!bm.compress(Bitmap.CompressFormat.JPEG,89,stream))return false;
    }
    return current(ticket)&&out.renameTo(file);
   }finally{bm.recycle();}
  }finally{raw.delete();if(out!=null)out.delete();}
 }
 private WebResourceResponse art(String path,int ticket,boolean renew){
  try{
   String address=URLDecoder.decode(path,"UTF-8");
   if(!valid(address))throw new IOException();
   File file=new File(dir,UUID.nameUUIDFromBytes(address.getBytes("UTF-8")).toString());
   if((renew||!file.isFile())&&current(ticket)){
    FutureTask<Boolean> task=posters.request(ticket,address,()->{
     if(!current(ticket))return false;
     if(file.isFile()&&(!renew||System.currentTimeMillis()-file.lastModified()<=86400000L))return true;
     if(!storePoster(address,file,ticket))return false;
     if(!prefetch.isShutdown())prefetch.execute(()->trim(ticket));
     return true;
    });
    // FutureTask runs the loader only once. Other callers wait without
    // using another decoding slot. Each gets its own file descriptor.
    task.run();
    try{task.get();}catch(ExecutionException failed){/* Serve an existing cached image if possible. */}
    catch(InterruptedException stopped){Thread.currentThread().interrupt();}
   }
   return new WebResourceResponse("image/jpeg",null,new FileInputStream(file));
  }catch(Exception e){return new WebResourceResponse("text/plain","UTF-8",null);}
 }
}
