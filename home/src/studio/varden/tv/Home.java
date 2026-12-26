package studio.varden.tv;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.provider.Settings;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.util.*;
import org.json.*;

public class Home extends Activity {
 Feeds feeds;
 volatile String channels="[]";
 volatile Map<String,Intent> links=new HashMap<>();
 final android.os.Handler timer=new android.os.Handler(android.os.Looper.getMainLooper());
 private final CatalogWindow packagesWindow=new CatalogWindow();
 private final android.util.LruCache<String,String> iconCache=new android.util.LruCache<String,String>(1750000){
  protected int sizeOf(String key,String value){return value.length();}
 };
 private volatile String systemState="{}";
 private final Runnable systemSync=()->{if(this.foreground)js("statusChanged()");};
 private final Runnable refreshed=()->{if(this.foreground)js("syncFeeds()");};
 private final Runnable rescan=()->{if(this.foreground&&!this.backup)scan();};
 private final Runnable updateChannels=()->{
  if(!this.foreground||this.backup)return;
  final int gen=packagesWindow.start();
  final Map<String,Intent> installed=this.apps;
  Feeds.worker(()->{
   refreshSystem(gen);
   if(packagesWindow.current(gen))readChannels(installed,gen);
  }).start();
 };
 private final BroadcastReceiver packages=new BroadcastReceiver(){
  public void onReceive(Context c,Intent i){
   synchronized(iconCache){packagesWindow.invalidate();iconCache.evictAll();}
   timer.removeCallbacks(updateChannels);timer.removeCallbacks(rescan);
   if(foreground)timer.postDelayed(rescan,500);
  }
 };
 private boolean watchingPackages;
 final Runnable poll=new Runnable(){public void run(){if(!foreground||backup)return;feeds.update(false);if(ready&&!apps.isEmpty()&&packagesWindow.reuse(android.os.SystemClock.elapsedRealtime(),watchingPackages))timer.postDelayed(updateChannels,500);else if(ready)timer.postDelayed(rescan,500);timer.postDelayed(this,900000);}};
 WebView web;
 Feedback feedback;
 volatile String catalog="[]";
 volatile Map<String,Intent> apps=Collections.emptyMap();
 boolean ready,held,foreground,waitingForJs,backup;
 final Runnable deadline=()->{if(foreground && web!=null)recovery();};
 final Runnable probe=new Runnable(){
  public void run(){
   if(!foreground||!ready||web==null||waitingForJs)return;
   waitingForJs=true;
   WebView source=web;
   timer.postDelayed(deadline,10000);
   source.evaluateJavascript("typeof key==='function' && !!document.querySelector('footer button')",v->{
    if(source!=web||!foreground||!waitingForJs)return;
    waitingForJs=false;timer.removeCallbacks(deadline);
    if(!"true".equals(v)){recovery();return;}
    timer.postDelayed(this,8000);
   });
  }
 };
 void stopWatch(){
  timer.removeCallbacks(deadline);timer.removeCallbacks(probe);waitingForJs=false;
 }
 void watch(){
  stopWatch();
  if(!foreground||web==null)return;
  if(ready)timer.postDelayed(probe,8000);else timer.postDelayed(deadline,15000);
 }
 // The product has one stable HOME. An unfinished device goes straight to
 // setup without starting a browser, feed threads or the background poll.
 private boolean routeFirstStart(){
  if(Settings.Global.getInt(getContentResolver(),Settings.Global.DEVICE_PROVISIONED,0)==1)return false;
  final String wizard="studio.varden.setup";
  PackageManager pm=getPackageManager();
  try{
   Intent start=new Intent(Intent.ACTION_MAIN)
       .setClassName(wizard,wizard+".FirstRun").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
   ActivityInfo info=start.resolveActivityInfo(pm,0);
   if(info==null||!info.exported)throw new ActivityNotFoundException();
   // Shipping Setup uses the platform certificate. In the isolated test
   // build both modules share one temporary certificate.
   if(pm.checkSignatures("android",wizard)!=PackageManager.SIGNATURE_MATCH&&
       pm.checkSignatures(getPackageName(),wizard)!=PackageManager.SIGNATURE_MATCH)
     throw new SecurityException();
   startActivity(start);
   finish();
  }catch(RuntimeException problem){
   LinearLayout panel=new LinearLayout(this);
   panel.setBackgroundColor(0xff102340);
   panel.setGravity(Gravity.CENTER);
   panel.setOrientation(LinearLayout.VERTICAL);
   TextView message=new TextView(this);
   message.setText("VΛRDEN  ·  Мастер настройки недоступен");
   message.setTextSize(26);
   message.setTextColor(Color.WHITE);
   panel.addView(message);
   Button retry=new Button(this);
   retry.setText("Повторить попытку");
   retry.setAllCaps(false);
   retry.setOnClickListener(v->recreate());
   panel.addView(retry);
   setContentView(panel);
   retry.requestFocus();
  }
  return true;
 }
 public void onCreate(android.os.Bundle b){
  super.onCreate(b);
  feeds=new Feeds(this,()->{
   timer.removeCallbacks(refreshed);timer.postDelayed(refreshed,160);
  });
  if(routeFirstStart())return;
  IntentFilter updates=new IntentFilter();
  updates.addAction(Intent.ACTION_PACKAGE_ADDED);updates.addAction(Intent.ACTION_PACKAGE_REMOVED);
  updates.addAction(Intent.ACTION_PACKAGE_CHANGED);updates.addDataScheme("package");
  try{registerReceiver(packages,updates);watchingPackages=true;}catch(RuntimeException ignored){}
  try {
   web=new WebView(this);
   web.setBackgroundColor(0xff102340);
   web.getSettings().setJavaScriptEnabled(true);
   web.getSettings().setAllowContentAccess(false);
   web.getSettings().setAllowFileAccess(false);
   web.getSettings().setAllowFileAccessFromFileURLs(false);
   web.getSettings().setAllowUniversalAccessFromFileURLs(false);
   web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
   web.setWebViewClient(new WebViewClient(){
    public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){
     String u=r.getUrl().toString(),prefix="https://art.varden.invalid/";
     if(u.startsWith(prefix))return feeds.art(u.substring(prefix.length()));
     if(u.matches("https://tv[.]varden[.]invalid/walls/(tide|prism|orbit)[.]webp")){
      try{return new WebResourceResponse("image/webp",null,getAssets().open("walls/"+r.getUrl().getLastPathSegment()));}
      catch(java.io.IOException ignored){return new WebResourceResponse("text/plain","UTF-8",null);}
     }
     if(u.matches("https://tv[.]varden[.]invalid/intro/(remote|globe|wifi|account|clock|display|gear|grid|sound)[.]webp")){
      try{
       return new WebResourceResponse("image/webp",null,getAssets().open("intro/"+r.getUrl().getLastPathSegment()));
      }catch(java.io.IOException ignored){return new WebResourceResponse("text/plain","UTF-8",null);}
     }
     if(u.matches("https://tv[.]varden[.]invalid/(index[.]html|ui[.]css|ui[.]js|controls[.]js)")){
      try{
       String path=r.getUrl().getLastPathSegment();
       String type=path.endsWith(".html")?"text/html":path.endsWith(".css")?"text/css":"application/javascript";
       return new WebResourceResponse(type,"UTF-8",getAssets().open(path));
      }catch(Exception ignored){}
     }
     return new WebResourceResponse("text/plain","UTF-8",null);
    }
    public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){return true;}
    public void onPageFinished(WebView w,String url){
     w.evaluateJavascript("typeof refresh === 'function' && !!document.querySelector('footer button')",value->{
      if(w!=web||backup||isDestroyed())return;
      if(!"true".equals(value)){recovery();return;}
      ready=true;watch();js(foreground?"refresh()":"pauseUI()");
     });
    }
    public boolean onRenderProcessGone(WebView w,RenderProcessGoneDetail detail){if(w==web)recovery();return true;}
   });
   web.addJavascriptInterface(new Bridge(),"TV");
   // Cold launch can start in touch mode. Establish the key target before
   // the first D-pad event so Android need not use that event to acquire it.
   web.setFocusableInTouchMode(true);
   android.widget.FrameLayout root=new android.widget.FrameLayout(this);
   root.addView(web,new android.widget.FrameLayout.LayoutParams(-1,-1));
   feedback=new Feedback(root);
   setContentView(root);
   web.requestFocus();
   web.loadUrl("https://tv.varden.invalid/index.html");
  }catch(Throwable t){web=null; recovery();}
 }
 void recovery(){
  if(backup||isDestroyed())return;
  if(feedback!=null){feedback.release();feedback=null;}
  backup=true;feeds.setActive(false);stopWatch();timer.removeCallbacks(poll);ready=false;
  setContentView(new BackupGrid(this));
  if(web!=null){web.destroy();web=null;}
 }
 void js(String s){if(web!=null&&ready)web.evaluateJavascript(s,null);}
 public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);if(f)getWindow().getDecorView().setSystemUiVisibility(5894);}
 public void onResume(){super.onResume();foreground=true;watch();if(web==null)return;feeds.setActive(true);web.onResume();js("resumeUI()");timer.removeCallbacks(poll);feeds.update(false);timer.postDelayed(poll,900000);
  // Leave the first frames for the existing UI. A quick round trip still
  // refreshes watch progress, without reloading every package label and icon.
  if(ready&&packagesWindow.reuse(android.os.SystemClock.elapsedRealtime(),watchingPackages)){
   timer.postDelayed(updateChannels,250);
   android.util.Log.d("VardenHome","Warm resume, refreshing TV channels");
  }else if(ready&&!apps.isEmpty())timer.postDelayed(rescan,250);
  else scan();
 }
 private void refreshSystem(int gen){
  String result=readSystem();
  timer.post(()->{if(packagesWindow.current(gen)){systemState=result;systemSync.run();}});
 }
 private void scan(){
  final int gen=packagesWindow.start();
  Feeds.worker(()->{
   refreshSystem(gen);
   PackageManager pm=getPackageManager();JSONArray rows=new JSONArray();
   Map<String,Intent> next=new HashMap<>();
   for(String cat:new String[]{Intent.CATEGORY_LEANBACK_LAUNCHER,Intent.CATEGORY_LAUNCHER}){
    Intent query=new Intent(Intent.ACTION_MAIN).addCategory(cat);
    for(ResolveInfo ri:pm.queryIntentActivities(query,0)){
     if(!packagesWindow.current(gen))return;ActivityInfo ai=ri.activityInfo;String id=ai.packageName;
     if(!ai.exported||id.equals(getPackageName())||next.containsKey(id))continue;
     try{
      JSONObject row=new JSONObject().put("id",id).put("name",ri.loadLabel(pm).toString());
      String icon=iconCache.get(id);
      if(icon==null){
      Drawable d=null;
      try{
       int res=ai.getIconResource();
       if(res!=0)d=pm.getResourcesForApplication(ai.applicationInfo).getDrawableForDensity(res,480,null);
      }catch(RuntimeException ignored){}catch(PackageManager.NameNotFoundException ignored){}
      if(d==null)d=ri.loadIcon(pm);
      Bitmap bm=Bitmap.createBitmap(144,144,Bitmap.Config.ARGB_8888);
      d.setBounds(0,0,144,144);d.draw(new Canvas(bm));
      java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();bm.compress(Bitmap.CompressFormat.PNG,100,out);bm.recycle();
      icon="data:image/png;base64,"+android.util.Base64.encodeToString(out.toByteArray(),2);
      synchronized(iconCache){
       if(!packagesWindow.current(gen))return;
       iconCache.put(id,icon);
      }
      }
      row.put("icon",icon);
      next.put(id,new Intent(query).setClassName(id,ai.name).addFlags(0x10200000));rows.put(row);
     }catch(Exception ignored){}
    }
   }
   if(!packagesWindow.current(gen))return;
   String found=rows.toString();
   runOnUiThread(()->{
    if(!packagesWindow.current(gen)||isDestroyed())return;
    packagesWindow.publish(gen,android.os.SystemClock.elapsedRealtime());
    boolean changed=!catalog.equals(found);
    apps=next;if(changed){catalog=found;js("refresh()");}
   });
   readChannels(next,gen);
  }).start();
 }
 protected void onPause(){foreground=false;if(feedback!=null)feedback.pause();packagesWindow.pause();feeds.setActive(false);stopWatch();
  timer.removeCallbacks(updateChannels);
  held=false;timer.removeCallbacks(poll);timer.removeCallbacks(refreshed);timer.removeCallbacks(rescan);
  js("pauseUI()");if(web!=null)web.onPause();super.onPause();}
 protected void onDestroy(){foreground=false;if(feedback!=null){feedback.release();feedback=null;}packagesWindow.pause();feeds.setActive(false);if(watchingPackages)unregisterReceiver(packages);timer.removeCallbacksAndMessages(null);stopWatch();ready=false;feeds.pool.shutdownNow();feeds.prefetch.shutdownNow();if(web!=null)web.destroy();super.onDestroy();}
 void readChannels(Map<String,Intent> installed,int gen){
  JSONArray result=new JSONArray();Map<String,Intent> targets=new HashMap<>();
  for(String table:new String[]{"watch_next_program","preview_program"}){
   boolean resume=table.startsWith("watch");
   String[] fields=resume?new String[]{"package_name","title","poster_art_uri","intent_uri","_id","last_playback_position_millis","duration_millis","watch_next_type"}:new String[]{"package_name","title","poster_art_uri","intent_uri","_id"};
   try(android.database.Cursor c=getContentResolver().query(android.net.Uri.parse("content://android.media.tv/"+table),fields,null,null,null)){
    while(c!=null&&c.moveToNext()&&result.length()<100){
     if(!packagesWindow.current(gen))return;
     if(resume&&(c.isNull(7)||c.getInt(7)!=0))continue;
     String name=c.getString(1),pkg=c.getString(0),pic=c.getString(2),link=c.getString(3);
     if(name==null||name.trim().isEmpty()||name.length()>140||pic==null||pic.length()>4096)continue;
     if(!installed.containsKey(pkg)||link==null||!Feeds.valid(pic)||!pkg.matches("[A-Za-z0-9_.]+"))continue;
     try{
      android.net.Uri uri=Intent.parseUri(link,Intent.URI_INTENT_SCHEME).getData();if(uri==null)continue;
      String scheme=uri.getScheme();if(scheme==null||scheme.matches("(?i)file|content|javascript|data|intent"))continue;
      Intent it=new Intent(Intent.ACTION_VIEW,uri).addCategory(Intent.CATEGORY_BROWSABLE).setPackage(pkg);
      String id=table+c.getLong(4);
      targets.put(id,it);
      JSONObject item=new JSONObject().put("name",name).put("pkg",pkg).put("target",id).put("resume",resume).put("image",pic);
      if(resume&&c.getLong(6)>0&&c.getLong(5)>0)item.put("progress",Math.min(100,100d*c.getLong(5)/c.getLong(6)));
      result.put(item);
     }catch(Exception ignored){}
    }
   }catch(Exception ignored){}
  }
  String found=result.toString();
  runOnUiThread(()->{
   if(!packagesWindow.current(gen)||isDestroyed())return;
   links=targets;if(!found.equals(channels)){channels=found;js("syncFeeds()");}
  });
 }
 void movie(String url,String pkg){
  try{
   if(links.containsKey(url)&&pkg.equals(links.get(url).getPackage())){startActivity(links.get(url));return;}
   if(url.startsWith("watch_next_program")||url.startsWith("preview_program"))throw new ActivityNotFoundException();
   if(!url.matches("https://(www[.]ivi[.]ru/watch|start[.]ru/watch|kion[.]ru/(film|serial))/[a-zA-Z0-9_-]+"))return;
   Intent i=new Intent(Intent.ACTION_VIEW,android.net.Uri.parse(url)).addCategory(Intent.CATEGORY_BROWSABLE);
   if(apps.containsKey(pkg))try{startActivity(new Intent(i).setPackage(pkg));return;}catch(Exception ignored){}
   startActivity(i);
  }catch(Exception e){
   if(apps.containsKey(pkg)){Toast.makeText(this,"Нет прямой ссылки. Открываю приложение",0).show();open(pkg);}
   else Toast.makeText(this,"Нет приложения или браузера для этой ссылки",1).show();
  }
 }
 // Use only the installed stores. The web UI cannot pass an arbitrary URI or activity.
 private static boolean storePackage(String id){
  return "com.android.vending".equals(id)||"ru.vk.store.tv".equals(id)||"ru.vk.store".equals(id);
 }
 private void listing(String store,String id){
  if(!foreground||!storePackage(store)||id==null)return;
  boolean play="com.android.vending".equals(store);
  switch(id){
   case "ru.rt.video.app.tv":case "ru.kinopoisk.tv":case "ru.ivi.client":
   case "tv.okko.androidtv":case "com.vk.tv":case "ru.rutube.app.tv":
   case "com.yandex.browser.tv":break;
   case "com.android.chrome":if(!play)return;break;
   default:return;
  }
  if(apps.containsKey(id)){open(id);return;}
  if(!apps.containsKey(store)){
   Toast.makeText(this,"Магазин недоступен",Toast.LENGTH_SHORT).show();return;
  }
  if(!hasInternet()){
   Toast.makeText(this,"Подключите интернет",Toast.LENGTH_SHORT).show();return;
  }
  // The Play list for these two services may use a different package from RuStore TV.
  String search=id.equals("tv.okko.androidtv")?"Okko":id.equals("ru.rutube.app.tv")?"RUTUBE":null;
  String target=play?(search==null?"https://play.google.com/store/apps/details?id="+id:
                  "https://play.google.com/store/search?c=apps&q="+search):
                 "rustore://apps.rustore.ru/app/"+id;
  packagesWindow.invalidate();
  try{
   startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse(target)).setPackage(store));
  }catch(RuntimeException unavailable){
   Toast.makeText(this,"Открываю магазин. Найдите приложение через поиск.",Toast.LENGTH_LONG).show();
   open(store);
  }
 }
 private boolean hasInternet(){
  try{
   android.net.ConnectivityManager cm=getSystemService(android.net.ConnectivityManager.class);
   if(cm==null)return false;
   android.net.NetworkCapabilities net=cm.getNetworkCapabilities(cm.getActiveNetwork());
   return net!=null&&net.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_VALIDATED);
  }catch(RuntimeException unavailable){return false;}
 }
 void open(String id){
  try{
   if(id.equals("apps-panel"))systemPage(Settings.ACTION_MANAGE_APPLICATIONS_SETTINGS);
   else if(id.equals("storage"))systemPage(Settings.ACTION_INTERNAL_STORAGE_SETTINGS);
   else if(id.equals("locale"))systemPage(Settings.ACTION_LOCALE_SETTINGS);
   else if(id.equals("about"))systemPage(Settings.ACTION_DEVICE_INFO_SETTINGS);
   else if(id.equals("access"))systemPage(Settings.ACTION_ACCESSIBILITY_SETTINGS);
   else if(id.equals("updates"))systemPage("android.settings.SYSTEM_UPDATE_SETTINGS");
   else if(id.equals("update-status")){
    String wizard="studio.varden.setup";
    PackageManager pm=getPackageManager();
    if(pm.checkSignatures("android",wizard)!=PackageManager.SIGNATURE_MATCH&&
       pm.checkSignatures(getPackageName(),wizard)!=PackageManager.SIGNATURE_MATCH)
      throw new SecurityException();
    startActivity(new Intent().setClassName(wizard,wizard+".UpdateStatus"));
   }
   else if(id.equals("google")){
    boolean available=false;
    for(android.accounts.AuthenticatorDescription a:getSystemService(android.accounts.AccountManager.class).getAuthenticatorTypes())
     if("com.google".equals(a.type)&&("com.google.android.gms".equals(a.packageName)||"com.google.android.gsf.login".equals(a.packageName)))available=true;
    if(!available){Toast.makeText(this,"Системная служба Google не найдена",1).show();return;}
    startActivity(new Intent(Settings.ACTION_ADD_ACCOUNT).putExtra(Settings.EXTRA_ACCOUNT_TYPES,new String[]{"com.google"}));
   }else if(id.equals("accounts"))systemPage(Settings.ACTION_SYNC_SETTINGS);
   else if(id.equals("home"))systemPage(Settings.ACTION_HOME_SETTINGS);
   else if(id.equals("settings"))startActivity(new Intent(Settings.ACTION_SETTINGS));
   else if(id.equals("wifi"))systemPage(Settings.ACTION_WIFI_SETTINGS);
   else if(id.equals("bt"))systemPage(Settings.ACTION_BLUETOOTH_SETTINGS);
   else if(id.equals("pair")){
    Intent request=new Intent("com.google.android.intent.action.CONNECT_INPUT");
    try{
     for(ResolveInfo ri:getPackageManager().queryIntentActivities(request,PackageManager.MATCH_SYSTEM_ONLY|PackageManager.MATCH_DEFAULT_ONLY)){
      if(!ri.activityInfo.exported)continue;
      startActivity(request.setClassName(ri.activityInfo.packageName,ri.activityInfo.name));return;
     }
    }catch(RuntimeException ignored){}
    systemPage(Settings.ACTION_BLUETOOTH_SETTINGS);
   }
   else if(id.equals("clock"))systemPage(Settings.ACTION_DATE_SETTINGS);
   else if(id.equals("screen"))systemPage(Settings.ACTION_DISPLAY_SETTINGS);
   else if(id.equals("sound"))systemPage(Settings.ACTION_SOUND_SETTINGS);
   else if(apps.containsKey(id)){
    if(storePackage(id))packagesWindow.invalidate();
    startActivity(apps.get(id));
   }
   else throw new ActivityNotFoundException();
  }catch(Exception e){Toast.makeText(this,"Недоступно на этой прошивке",Toast.LENGTH_LONG).show();}
 }
 void systemPage(String action){
  try{
   Intent target=new Intent(action);
   for(ResolveInfo ri:getPackageManager().queryIntentActivities(target,PackageManager.MATCH_SYSTEM_ONLY|PackageManager.MATCH_DEFAULT_ONLY)){
    if(!ri.activityInfo.exported||("android.settings.SYSTEM_UPDATE_SETTINGS".equals(action)&&ri.priority<=0))continue;
    startActivity(target.setClassName(ri.activityInfo.packageName,ri.activityInfo.name));return;
   }
  }catch(Exception ignored){}
  if(!action.equals(Settings.ACTION_SETTINGS)){
   Toast.makeText(this,"Открываю общие настройки устройства",Toast.LENGTH_SHORT).show();
   try{startActivity(new Intent(Settings.ACTION_SETTINGS));}catch(Exception ignored){}
  }
 }
 private String readSystem(){
   JSONObject result=new JSONObject();
   try{
    Display d=getWindowManager().getDefaultDisplay();Display.Mode m=d.getMode();
    result.put("mode",m.getPhysicalWidth()+" × "+m.getPhysicalHeight()+"  ·  "+Math.round(m.getRefreshRate())+" Гц");
    result.put("name",android.os.Build.MODEL);result.put("version",android.os.Build.VERSION.RELEASE);
    result.put("build",android.os.Build.DISPLAY);result.put("tz",TimeZone.getDefault().getID());
    android.net.ConnectivityManager cm=getSystemService(android.net.ConnectivityManager.class);
    android.net.NetworkCapabilities net=cm.getNetworkCapabilities(cm.getActiveNetwork());
    result.put("network",net==null?"":net.hasTransport(android.net.NetworkCapabilities.TRANSPORT_ETHERNET)?"Ethernet":net.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)?"Wi-Fi":"Сеть");
    int removable=0;
    for(android.os.storage.StorageVolume volume:getSystemService(android.os.storage.StorageManager.class).getStorageVolumes()){
     String state=volume.getState();
     if(volume.isRemovable()&&("mounted".equals(state)||"mounted_ro".equals(state)))removable++;
    }
    result.put("removable",removable);
   }catch(Exception ignored){}
   return result.toString();
  }
 public class Bridge{
  @JavascriptInterface public void cue(int code){
   timer.post(()->{if(foreground&&feedback!=null&&code>=0&&code<3)feedback.cue(code);});
  }
  @JavascriptInterface public void notice(int icon,String title,String body,boolean audible){
   timer.post(()->{if(foreground&&feedback!=null)feedback.notice(icon,title,body,audible);});
  }
  @JavascriptInterface public void volume(){
   timer.post(()->{if(foreground&&feedback!=null)feedback.volume();});
  }
  @JavascriptInterface public void clearCard(){
   timer.post(()->{if(feedback!=null)feedback.clear();});
  }
  @JavascriptInterface public String system(){return systemState;}
  @JavascriptInterface public void requestSystem(){
   if(!feeds.pool.isShutdown())try{
    feeds.pool.execute(()->{systemState=readSystem();timer.post(systemSync);});
   }catch(java.util.concurrent.RejectedExecutionException ignored){}
  }
  @JavascriptInterface public void weather(boolean enabled){feeds.weather(enabled);}
  @JavascriptInterface public String feeds(){return feeds.snapshot();}
  @JavascriptInterface public void reload(){feeds.update(true);timer.removeCallbacks(rescan);timer.postDelayed(rescan,500);}
  @JavascriptInterface public String channelList(){return channels;}
  @JavascriptInterface public boolean online(){return hasInternet();}
  @JavascriptInterface public void listing(String store,String id){
   runOnUiThread(()->Home.this.listing(store,id));
  }
  @JavascriptInterface public void movie(String url,String pkg){runOnUiThread(()->Home.this.movie(url,pkg));}
  @JavascriptInterface public String list(){return catalog;}
  @JavascriptInterface public String prefs(){return getPreferences(0).getString("state","{}");}
  @JavascriptInterface public void save(String s){getPreferences(0).edit().putString("state",s).apply();}
  @JavascriptInterface public void launch(String id){runOnUiThread(()->open(id));}
 }
 protected void onNewIntent(Intent i){super.onNewIntent(i);js("goHome()");}
 // Only non-text hardware shortcuts can be learned. Leave power, Home, audio,
 // media sessions, microphone, system pairing and mouse mode to the platform.
 // Android 13 named these key codes publicly. Some TV firmware sends
 // the same numeric events to Android 12. Do not depend on API 33 fields.
 private static final int VIDEO_APP_FIRST=289, VIDEO_APP_LAST=296;
 private static final int FEATURED_APP_FIRST=297, FEATURED_APP_LAST=300;
 private static final int DEMO_APP_FIRST=301, DEMO_APP_LAST=304;
 static boolean shortcut(KeyEvent e){
  int k=e.getKeyCode();
  if((k>=KeyEvent.KEYCODE_F1&&k<=KeyEvent.KEYCODE_F12)||
     (k>=KeyEvent.KEYCODE_PROG_RED&&k<=KeyEvent.KEYCODE_PROG_BLUE)||
     (k>=VIDEO_APP_FIRST&&k<=VIDEO_APP_LAST)||
     (k>=FEATURED_APP_FIRST&&k<=FEATURED_APP_LAST)||
     (k>=DEMO_APP_FIRST&&k<=DEMO_APP_LAST))return true;
  InputDevice d=e.getDevice();
  return k==KeyEvent.KEYCODE_UNKNOWN&&e.getScanCode()>0&&d!=null&&
    d.getKeyboardType()!=InputDevice.KEYBOARD_TYPE_ALPHABETIC&&!d.isVirtual();
 }
 private boolean shortcutEvent(KeyEvent e){
  InputDevice d=e.getDevice();
  int v=d==null?0:d.getVendorId(),p=d==null?0:d.getProductId();
  if(e.getAction()==KeyEvent.ACTION_DOWN&&e.getRepeatCount()==0)
   js("remoteSignal("+v+","+p+","+e.getKeyCode()+","+e.getScanCode()+")");
  return true;
 }
 public boolean dispatchKeyEvent(KeyEvent e){
  if(foreground&&web!=null&&ready){
   if(shortcut(e))return shortcutEvent(e);
   String k=null;
   switch(e.getKeyCode()){
    case KeyEvent.KEYCODE_DPAD_UP:k="Up";break;
    case KeyEvent.KEYCODE_DPAD_DOWN:k="Down";break;
    case KeyEvent.KEYCODE_DPAD_LEFT:k="Left";break;
    case KeyEvent.KEYCODE_DPAD_RIGHT:k="Right";break;
    case KeyEvent.KEYCODE_DPAD_CENTER:case KeyEvent.KEYCODE_ENTER:case KeyEvent.KEYCODE_NUMPAD_ENTER:k="Enter";break;
    case KeyEvent.KEYCODE_BACK:case KeyEvent.KEYCODE_ESCAPE:k="Escape";break;
    case KeyEvent.KEYCODE_MENU:k="Menu";break;
    case KeyEvent.KEYCODE_SETTINGS:k="Settings";break;
    case KeyEvent.KEYCODE_BOOKMARK:k="Bookmarks";break;
    case KeyEvent.KEYCODE_SEARCH:k="Search";break;
    case KeyEvent.KEYCODE_CHANNEL_UP:case KeyEvent.KEYCODE_PAGE_UP:k="PageUp";break;
    case KeyEvent.KEYCODE_CHANNEL_DOWN:case KeyEvent.KEYCODE_PAGE_DOWN:k="PageDown";break;
   }
   if(k!=null){
    if(k.equals("Enter")){
     if(e.getAction()==KeyEvent.ACTION_DOWN&&e.getRepeatCount()==0)held=false;
     if(e.getAction()==KeyEvent.ACTION_DOWN&&e.getRepeatCount()==1){held=true;js("key('Menu')");}
     if(e.getAction()==KeyEvent.ACTION_UP&&!held&&!e.isCanceled())js(e.getEventTime()-e.getDownTime()>=600?"key('Menu')":"key('Enter')");
    }else if(e.getAction()==KeyEvent.ACTION_DOWN&&(e.getRepeatCount()==0||k.length()<=5))js("key('"+k+"',true)");
    return true;
   }
  }return super.dispatchKeyEvent(e);
 }
}
