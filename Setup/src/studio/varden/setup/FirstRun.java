package studio.varden.setup;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.*;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import java.util.TimeZone;

public final class FirstRun extends Activity {
 private int step,unit;
 private FrameLayout stage;
 private Illustration art;
 private boolean skipAccount;
 private LinearLayout panel;
 private boolean active;
 private static final int ADD_GOOGLE=81;
 private boolean supportsGoogle(){
  try{
   for(android.accounts.AuthenticatorDescription a:getSystemService(android.accounts.AccountManager.class).getAuthenticatorTypes())
    if("com.google".equals(a.type)&&("com.google.android.gms".equals(a.packageName)||"com.google.android.gsf.login".equals(a.packageName)))return true;
  }catch(Exception ignored){}
  return false;
 }
 private void google(){
  if(!online()){move(2);return;}
  if(!supportsGoogle()){show();return;}
  try{
   Intent intent=new Intent(Settings.ACTION_ADD_ACCOUNT).putExtra(Settings.EXTRA_ACCOUNT_TYPES,new String[]{"com.google"});
   startActivityForResult(intent,ADD_GOOGLE);
  }catch(Exception ex){Toast.makeText(this,"Вход недоступен. Его можно настроить позже.",1).show();}
 }
 protected void onActivityResult(int request,int result,Intent data){
  super.onActivityResult(request,result,data);
  if(request==ADD_GOOGLE&&result==RESULT_OK)move(4);
 }
 private void networkNext(){networkChoice(!online());}
 private void networkChoice(boolean skip){
  skipAccount=skip;getPreferences(0).edit().putBoolean("skipAccount",skip).apply();
  move(skip?4:3);
 }

 private final Handler handler=new Handler(Looper.getMainLooper());
 private Button city;
 private final Runnable refreshTime=new Runnable(){
  public void run(){
   if(!active||step!=4||city==null)return;
   java.text.SimpleDateFormat localClock=new java.text.SimpleDateFormat("HH:mm",java.util.Locale.ROOT);
   localClock.setTimeZone(TimeZone.getTimeZone("Europe/Samara"));
   long now=System.currentTimeMillis();
   city.setText("Самара  ·  UTC+4     "+localClock.format(new java.util.Date(now)));
   handler.postDelayed(this,60005-now%60000);
  }
 };
 private final Runnable pair=()->{
  if(active&&step==0&&!getPreferences(0).getBoolean("pairPrompt",false)){
   pairRemote();
  }
 };
 private void pairRemote(){
  handler.removeCallbacks(pair);
  getPreferences(0).edit().putBoolean("pairPrompt",true).apply();
  Intent request=new Intent("com.google.android.intent.action.CONNECT_INPUT");
  try{
   for(android.content.pm.ResolveInfo ri:getPackageManager().queryIntentActivities(request,
         PackageManager.MATCH_SYSTEM_ONLY|PackageManager.MATCH_DEFAULT_ONLY)){
    if(!ri.activityInfo.exported)continue;
    startActivity(request.setClassName(ri.activityInfo.packageName,ri.activityInfo.name));return;
   }
  }catch(RuntimeException ignored){}
  open(Settings.ACTION_BLUETOOTH_SETTINGS);
 }
 protected void onCreate(Bundle state){
  super.onCreate(state);
  int width=getResources().getDisplayMetrics().widthPixels;
  unit=Math.max(1,Math.round(width/100f));
  step=getPreferences(0).getInt("step",0);
  panel=new LinearLayout(this);panel.setOrientation(1);panel.setGravity(Gravity.CENTER_VERTICAL);
  panel.setPadding(unit*7,unit*2,unit*45,0);
  stage=new FrameLayout(this);
  art=new Illustration(this);
  int side=Math.round(width*.412f);
  FrameLayout.LayoutParams image=new FrameLayout.LayoutParams(side,side,Gravity.CENTER_VERTICAL|Gravity.LEFT);
  image.leftMargin=Math.round(width*.534f);image.bottomMargin=Math.round(width*.014f);
  stage.addView(art,image);stage.addView(panel);setContentView(stage);
  skipAccount=getPreferences(0).getBoolean("skipAccount",false);
  getWindow().getDecorView().setSystemUiVisibility(5894);
 }
 protected void onDestroy(){handler.removeCallbacks(refreshTime);handler.removeCallbacks(pair);art.dispose();super.onDestroy();}
 protected void onResume(){super.onResume();active=true;show();}
 protected void onPause(){downKeys=0;chord=false;active=false;handler.removeCallbacks(refreshTime);handler.removeCallbacks(pair);super.onPause();}
 private int downKeys;
 private boolean chord;
 // Pairing originates on the handset. If IR also reports the chord, do not
 // let either key dismiss the wizard or activate a focused button.
 public boolean dispatchKeyEvent(KeyEvent event){
  int k=event.getKeyCode();
  int bit=k==KeyEvent.KEYCODE_BACK?1:(k==KeyEvent.KEYCODE_DPAD_CENTER||k==KeyEvent.KEYCODE_ENTER?2:0);
  if(step==0&&bit!=0){
   if(event.getAction()==KeyEvent.ACTION_DOWN){
    if(downKeys==0){handler.removeCallbacks(pair);chord=false;}
    downKeys|=bit;if(downKeys==3)chord=true;
   }else if(event.getAction()==KeyEvent.ACTION_UP&&(downKeys&bit)!=0){
    downKeys&=~bit;
    if(event.isCanceled()){chord=false;downKeys=0;return true;}
    if(chord){if(downKeys==0){chord=false;pairRemote();}}
    else if(event.getEventTime()-event.getDownTime()>800){handler.postDelayed(pair,800);}
    else if(bit==1)onBackPressed();
    else if(getCurrentFocus() instanceof Button)getCurrentFocus().performClick();
   }
   return true;
  }
  if(event.getAction()==KeyEvent.ACTION_DOWN)handler.removeCallbacks(pair);
  return super.dispatchKeyEvent(event);
 }
 @Override public boolean dispatchTouchEvent(MotionEvent event){
  if(event.getActionMasked()==MotionEvent.ACTION_DOWN)handler.removeCallbacks(pair);
  return super.dispatchTouchEvent(event);
 }
 public void onBackPressed(){if(step==4&&(skipAccount||!online()))move(2);else if(step>0)move(step-1);else open(Settings.ACTION_SETTINGS);}
 private void move(int n){
  step=n;
  getPreferences(0).edit().putInt("step",n).remove("finishFailure").apply();
  show();
 }
 private static final int NO_HOME=1, NO_PERMISSION=2, FAILED_LAUNCH=3;
 private void retryFinish(int reason){
  getPreferences(0).edit().putInt("finishFailure",reason).apply();
  show();
 }
 private void open(String action){
  try{startActivity(new Intent(action));}
  catch(Exception e){Toast.makeText(this,"Раздел недоступен в этой сборке Android",1).show();}
 }
 private void text(String value,float size,int color){
  TextView t=new TextView(this);t.setText(value);t.setTextSize(0,size*unit);t.setTextColor(color);
  if(size>3){t.setLetterSpacing(-.026f);t.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));}
  t.setPadding(0,0,0,unit*2);panel.addView(t);
 }
 private void paint(Button b,boolean focus){
  int[] colors=focus?new int[]{0xffffffff,0xfff0f7ff,0xffd5e6ff}
                     :new int[]{0x3ba9caff,0x2093b2e8,0x258ba2db};
  GradientDrawable bg=new GradientDrawable(GradientDrawable.Orientation.TL_BR,colors);
  bg.setCornerRadius(1.45f*unit);
  bg.setStroke(Math.max(1,unit/11),focus?0xffffffff:0x38d4e5ff);
  b.setTextColor(focus?0xff101c37:0xfff4f8ff);
  b.setElevation(focus?unit*.66f:0);
  b.setBackground(bg);b.animate().scaleX(focus?1.035f:1).scaleY(focus?1.035f:1).setDuration(135).start();
 }
 private Button button(String label,Runnable action){
  Button b=new Button(this);b.setStateListAnimator(null);b.setFocusable(true);b.setFocusableInTouchMode(true);b.setAllCaps(false);b.setText(label);b.setTextSize(0,1.45f*unit);
  LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(unit*35,(int)(unit*4.5));params.bottomMargin=unit;
  b.setOnClickListener(v->action.run());b.setOnFocusChangeListener((v,f)->paint(b,f));paint(b,false);
  panel.addView(b,params);if(panel.getChildCount()==3)b.requestFocus();return b;
 }
 private void heading(String title,String detail){
  
  text(title,3.8f,Color.WHITE);text(detail,1.62f,0xffc9d6f1);
 }
 private boolean online(){
  ConnectivityManager cm=getSystemService(ConnectivityManager.class);
  NetworkCapabilities net=cm==null?null:cm.getNetworkCapabilities(cm.getActiveNetwork());
  return net!=null&&net.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);
 }
 private void show(){
  int failure=step==6?getPreferences(0).getInt("finishFailure",0):0;
  handler.removeCallbacks(refreshTime);city=null;handler.removeCallbacks(pair);panel.removeAllViews();panel.invalidate();stage.setBackground(new StageArt(step));art.showScene(failure==0?step:7);
  panel.setTranslationX(unit*1.5f);panel.setAlpha(.75f);panel.animate().translationX(0).alpha(1).setDuration(230).start();
  switch(step){
   case 0:
    boolean prompt=!getPreferences(0).getBoolean("pairPrompt",false);
    heading("Подключите пульт","Поднесите пульт к приставке на расстояние до 30 см. Зажмите ОК и Назад вместе. Когда индикатор замигает, отпустите обе кнопки.");
    button("Пульт работает",()->move(1));
    button("Подключить по Bluetooth",this::pairRemote);
    text(prompt?"Без нажатий через 12 секунд откроется Bluetooth.":"Если нужно, выберите пульт в настройках Bluetooth.",1.24f,0xffa8badb);
    if(prompt)handler.postDelayed(pair,12000);break;
   case 1:
    heading("Язык и регион","Сейчас выбран "+java.util.Locale.getDefault().getDisplayName());
    button("Продолжить",()->move(2));button("Изменить язык и регион",()->open(Settings.ACTION_LOCALE_SETTINGS));break;
   case 2:
    boolean ok=online();heading("Интернет",ok?"Интернет доступен.":"Выберите сеть Wi-Fi, подключите Ethernet или продолжите без сети.");
    if(!ok)button("Настроить Wi-Fi",()->open(Settings.ACTION_WIFI_SETTINGS));
    if(ok)button("Продолжить",this::networkNext);
    button(ok?"Войти в Google позже":"Продолжить без сети",()->networkChoice(true));
    if(ok)button("Изменить сеть",()->open(Settings.ACTION_WIFI_SETTINGS));
    button("Проверить снова",this::show);break;
   case 3:
    if(!online()){networkChoice(true);return;}
    boolean googleReady=supportsGoogle();
    heading("Аккаунт Google",googleReady?"Для Google Play войдите через системное окно. Можно сделать это позже.":"В этой сборке вход Google пока недоступен. Настройку можно продолжить.");
    if(googleReady)button("Войти в Google",this::google);
    button("Пропустить",()->move(4));break;
   case 4:
    heading("Часовой пояс","Часовой пояс устройства · "+TimeZone.getDefault().getID());
    city=button("Самара  ·  UTC+4",this::samara);refreshTime.run();
    button("Другой город и время",()->open(Settings.ACTION_DATE_SETTINGS));
    button("Оставить системную зону",()->move(5));break;
   case 5:
    heading("Экран и звук","Проверьте, видны ли края экрана и правильно ли выбран звуковой выход.");
    button("Продолжить",()->move(6));button("Изображение",()->open(Settings.ACTION_DISPLAY_SETTINGS));
    button("Звук",()->open(Settings.ACTION_SOUND_SETTINGS));break;
   case 6:
    if(failure!=0){
     String message=failure==NO_HOME?"Главный экран VΛRDEN недоступен. Ваши настройки сохранены.":
         failure==NO_PERMISSION?"Система не разрешила завершить настройку. Выбранные параметры сохранены.":
             "Не удалось открыть главный экран. Выбранные параметры сохранены.";
     heading("Настройка прервана",message);
     button("Повторить попытку",this::complete);
    }else{
     heading("Всё готово",TimeZone.getDefault().getID()+"    ·    "+(online()?"Сеть подключена":"Без сети"));
     button("На главный экран",this::complete);
    }
    button("Вернуться к началу",()->move(0));break;
  }
 }
 private void samara(){
  try{
   int previous=Settings.Global.getInt(getContentResolver(),Settings.Global.AUTO_TIME_ZONE,1);
   AlarmManager alarm=getSystemService(AlarmManager.class);
   if(alarm==null||checkSelfPermission("android.permission.SET_TIME_ZONE")!=PackageManager.PERMISSION_GRANTED)throw new SecurityException();
   if(!Settings.Global.putInt(getContentResolver(),Settings.Global.AUTO_TIME_ZONE,0))throw new SecurityException();
   try{alarm.setTimeZone("Europe/Samara");}catch(Exception e){
    Settings.Global.putInt(getContentResolver(),Settings.Global.AUTO_TIME_ZONE,previous);throw e;
   }
   TimeZone.setDefault(null);move(5);
  }catch(Exception ex){open(Settings.ACTION_DATE_SETTINGS);}
 }
 private boolean handingOff;
 private void complete(){
  if(handingOff||isFinishing())return;
  Intent home=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
      .setClassName("studio.varden.tv","studio.varden.tv.Home")
      .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
  PackageManager pm=getPackageManager();
  if(home.resolveActivityInfo(pm,0)==null){
   retryFinish(NO_HOME);
   return;
  }
  if(checkSelfPermission("android.permission.WRITE_SECURE_SETTINGS")!=PackageManager.PERMISSION_GRANTED){
   retryFinish(NO_PERMISSION);
   return;
  }
  handingOff=true;
  ContentResolver cr=getContentResolver();
  final String device=Settings.Global.DEVICE_PROVISIONED,user="user_setup_complete";
  String oldDevice=Settings.Global.getString(cr,device),oldUser=Settings.Secure.getString(cr,user);
  boolean deviceChanged=false,userChanged=false;
  try{
   if(!"1".equals(oldUser)){
    if(!Settings.Secure.putInt(cr,user,1))throw new SecurityException();
    userChanged=true;
   }
   if(!"1".equals(oldDevice)){
    if(!Settings.Global.putInt(cr,device,1))throw new SecurityException();
    deviceChanged=true;
   }
   startActivity(home);
   pm.setComponentEnabledSetting(getComponentName(),PackageManager.COMPONENT_ENABLED_STATE_DISABLED,PackageManager.DONT_KILL_APP);
   getPreferences(0).edit().remove("finishFailure").apply();
   finish();
  }catch(RuntimeException failure){
   // Roll back our own writes if an immediate failure leaves the wizard active.
   // A later process crash is a different case and cannot be fixed here.
   if(deviceChanged)try{Settings.Global.putString(cr,device,oldDevice);}catch(RuntimeException ignored){}
   if(userChanged)try{Settings.Secure.putString(cr,user,oldUser);}catch(RuntimeException ignored){}
   handingOff=false;
   retryFinish(FAILED_LAUNCH);
  }
 }
}
