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
 final ExecutorService pool=Executors.newFixedThreadPool(3);
 final Runnable changed;
 final ExecutorService prefetch=Executors.newSingleThreadExecutor();
 final Semaphore slots=new Semaphore(2);
 static final String WEATHER="https://api.open-meteo.com/v1/forecast?latitude=53.20&longitude=50.15&current=temperature_2m,weather_code";
 Feeds(Context c,Runnable r){
  cache=c.getSharedPreferences("feeds",0);dir=new File(c.getCacheDir(),"art");dir.mkdirs();changed=r;
 }
 void weather(boolean enabled){
  cache.edit().putBoolean("showWeather",enabled).apply();
  if(enabled)update(false);
 }
 static byte[] download(String address,int limit)throws Exception{
  HttpURLConnection c=(HttpURLConnection)new URL(address).openConnection();
  c.setConnectTimeout(8500);c.setReadTimeout(15000);c.setInstanceFollowRedirects(false);
  c.setRequestProperty("Accept-Language","ru-RU,ru;q=0.9");
  try{
   if(c.getResponseCode()!=200)throw new IOException();
   try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
    byte[] b=new byte[16384];int n;
    while((n=in.read(b))!=-1){if(out.size()+n>limit)throw new IOException();out.write(b,0,n);}
    return out.toByteArray();
   }
  }finally{c.disconnect();}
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
  long now=System.currentTimeMillis();if(pool.isShutdown()||(force&&now>=last&&now-last<5000))return;
  if(force)last=now;
  for(int k=0;k<4;k++){
   final int i=k;
   if(i==3&&!cache.getBoolean("showWeather",false))continue;
   long age=now-cache.getLong("stamp"+i,0);
   if(running[i]||(!force&&age>=0&&age<(i==3?1800000:14400000)))continue;
   running[i]=true;
   pool.execute(()->{
    try{
     String html=new String(download(i==3?WEATHER:Catalog.urls[i],4800000),"UTF-8");
     String value=i==3?Math.round(new JSONObject(html).getJSONObject("current").getDouble("temperature_2m"))+"°":new Catalog().parse(i,html).toString();
     cache.edit().putString(i==3?"temp":Catalog.sources[i],value).putLong("stamp"+i,System.currentTimeMillis()).apply();
     changed.run();
     if(i!=3&&!prefetch.isShutdown())prefetch.execute(()->{
      try{
       JSONArray entries=new JSONArray(value);
       for(int j=0;j<Math.min(3,entries.length())&&!Thread.currentThread().isInterrupted();j++){
        String src=entries.getJSONObject(j).getString("image");
        if(!valid(src))continue;
        File existing=new File(dir,UUID.nameUUIDFromBytes(src.getBytes("UTF-8")).toString());
        if(existing.exists()&&System.currentTimeMillis()-existing.lastModified()>86400000L)existing.delete();
        WebResourceResponse response=art(URLEncoder.encode(src,"UTF-8"));
        if(response.getData()!=null)response.getData().close();
       }
      }catch(Exception ignored){}
     });
    }catch(Exception ignored){}finally{synchronized(Feeds.this){running[i]=false;}}
   });
  }
  pool.execute(this::trim);
 }
 synchronized void trim(){
   File[] files=dir.listFiles();if(files==null)return;
   Arrays.sort(files,(a,b)->Long.compare(b.lastModified(),a.lastModified()));
   long bytes=0;for(File f:files){
    if(f.getName().endsWith(".tmp")){if(System.currentTimeMillis()-f.lastModified()>3600000)f.delete();continue;}
    if((bytes+=f.length())>48000000)f.delete();
   }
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
 WebResourceResponse art(String path){
  boolean acquired=false;
  try{
   String address=URLDecoder.decode(path,"UTF-8");
   if(!valid(address))throw new IOException();
   String key=UUID.nameUUIDFromBytes(address.getBytes("UTF-8")).toString();
   File file=new File(dir,key);
   if(!file.isFile()){
    slots.acquire();acquired=true;
    if(!file.isFile()){
     byte[] bytes=download(address,7000000);
     BitmapFactory.Options opt=new BitmapFactory.Options();opt.inJustDecodeBounds=true;
     BitmapFactory.decodeByteArray(bytes,0,bytes.length,opt);
     if(opt.outWidth<1||opt.outHeight<1||opt.outWidth>8500||opt.outHeight>8500)throw new IOException();
     opt.inJustDecodeBounds=false;opt.inSampleSize=1;
     while(opt.outWidth/opt.inSampleSize>1920||opt.outHeight/opt.inSampleSize>1200)opt.inSampleSize*=2;
     Bitmap bm=BitmapFactory.decodeByteArray(bytes,0,bytes.length,opt);if(bm==null)throw new IOException();
     File tmp=File.createTempFile("img",".tmp",dir);
     try(FileOutputStream out=new FileOutputStream(tmp)){if(!bm.compress(Bitmap.CompressFormat.JPEG,89,out))throw new IOException();}finally{bm.recycle();}
     if(!tmp.renameTo(file))tmp.delete();else if(!prefetch.isShutdown())prefetch.execute(this::trim);
    }
   }
   return new WebResourceResponse("image/jpeg",null,new FileInputStream(file));
  }catch(Exception e){return new WebResourceResponse("text/plain","UTF-8",null);}
  finally{if(acquired)slots.release();}
 }
}
