package studio.varden.diagnostics;
import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.media.*;
import android.opengl.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import static studio.varden.diagnostics.Probe.*;

public final class Report extends Activity {
 static final int AQUA=0xff6ef3d5,WHITE=0xfff4f7ff,DIM=0xffaabcd5;
 static final String EMPTY="Нет доступных данных";
 final ArrayList<Page> pages=new ArrayList<>();
 static class Page{
  String name;ArrayList<String[]> rows=new ArrayList<>();
  Page(String n){name=n;}
  void put(String k,String value){String s=clean(value);rows.add(new String[]{k,s.isEmpty()?EMPTY:s});}
 }
 LinearLayout panel;TextView status;int pos=START,u;boolean ready;String last="Нажмите стрелку";
 protected void onCreate(Bundle b){
  super.onCreate(b);
  u=Math.max(1,getResources().getDisplayMetrics().widthPixels/100);
  panel=new LinearLayout(this);panel.setOrientation(1);panel.setPadding(5*u,3*u,5*u,2*u);
  panel.setBackground(new GradientDrawable(GradientDrawable.Orientation.BL_TR,new int[]{0xff061020,0xff111f38,0xff0b3045}));setContentView(panel);
  panel.addView(label("VΛRDEN     /     ДИАГНОСТИКА",1.6f,AQUA));
  status=label("Читаю сведения об устройстве…",2.4f,WHITE);panel.addView(status);
  new Thread(()->{
   try{collect();}catch(Exception ex){page("Состояние").put("Ограничение",ex.getClass().getSimpleName());}
   try{collectPhotos();}catch(Exception ex){
    for(Page pg:photos)pg.put("Сведения","Часть данных недоступна");
   }
   transferPage();
   destinations=LocalDownloads.targets(this);
   runOnUiThread(()->{if(!isFinishing()&&!isDestroyed()){ready=true;show();}});
  }).start();
 }
 public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);if(f)getWindow().getDecorView().setSystemUiVisibility(5894);}
 Page page(String name){Page p=new Page(name);pages.add(p);return p;}
 TextView label(String text,float size,int color){
  TextView v=new TextView(this);v.setTextSize(0,size*u);v.setText(text);v.setTextColor(color);v.setGravity(Gravity.CENTER_VERTICAL);v.setIncludeFontPadding(false);
  return v;
 }
 String value(String... keys){
  LinkedHashSet<String> set=new LinkedHashSet<>();
  for(String k:keys)for(Page p:pages)for(String[] r:p.rows)
   if(k.equals(r[0])&&!EMPTY.equals(r[1]))set.add(r[1]);
  return set.isEmpty()?"—":join(set);
 }
 String compact(String v){
  return v.replace("   ·   "," · ").replace("   /   "," / ").replace("доступно ","").replace("свободно ","");
 }
 TextView fit(String text,float size,int color,int lines){
  TextView v=label(text,size,color);v.setMaxLines(lines);v.setEllipsize(android.text.TextUtils.TruncateAt.END);
  v.setAutoSizeTextTypeUniformWithConfiguration(Math.max(8,(int)(u*1.05f)),Math.max(10,(int)(u*size)),1,0);
  return v;
 }
 void item(LinearLayout col,String name,String text){
  LinearLayout line=new LinearLayout(this);line.setGravity(Gravity.CENTER_VERTICAL);
  line.setPadding(u/2,0,u/2,0);
  line.setBackgroundColor(col.getChildCount()%2==0?0x1a68b7d9:0x0a5790b1);
  line.addView(fit(name,1.32f,0xffbad2e9,1),u*12,-1);
  line.addView(fit(compact(text),1.53f,text.equals("—")?DIM:WHITE,2),new LinearLayout.LayoutParams(0,-1,1));
  col.addView(line,new LinearLayout.LayoutParams(-1,0,1));
 }
 void summary(){
  panel.removeAllViews();
  panel.setPadding(4*u,2*u,4*u,2*u);
  LinearLayout head=new LinearLayout(this);
  TextView title=fit("VΛRDEN   /   "+Build.MODEL+"     •     Android "+Build.VERSION.RELEASE,2.1f,WHITE,1);
  title.setTypeface(Typeface.DEFAULT_BOLD);
  head.addView(title,new LinearLayout.LayoutParams(0,-1,1));
  head.addView(fit("ГОТОВО   •   Сфотографируйте экран",1.45f,AQUA,1),u*32,-1);
  panel.addView(head,-1,4*u);
  LinearLayout grid=new LinearLayout(this),a=new LinearLayout(this),b=new LinearLayout(this);
  a.setOrientation(1);b.setOrientation(1);
  grid.addView(a,new LinearLayout.LayoutParams(0,-1,1));
  grid.addView(new View(this),u,-1);
  grid.addView(b,new LinearLayout.LayoutParams(0,-1,1));
  panel.addView(grid,new LinearLayout.LayoutParams(-1,0,12));
  item(a,"Плата",value("Плата  ·  Board"));
  item(a,"Ревизия",value("Ревизия"));
  item(a,"Платформа",value("Платформа","Аппаратное имя"));
  item(a,"Модель DT",value("Device tree"));
  item(a,"DT compatible",value("Совместимость"));
  item(a,"Сборка",value("Сборка"));
  item(a,"Ядро",value("Ядро Linux"));
  item(a,"Загрузчик",value("Загрузчик"));
  item(a,"AVB / vbmeta","AVB "+value("Verified Boot")+"  /  "+value("Состояние vbmeta"));
  item(a,"Flash locked",value("Flash locked"));
  item(a,"Слот / A/B",value("Слот и A/B")+"   •   dynamic "+value("Динамич. разделы"));
  item(a,"Разделы",value("Видимые разделы"));
  item(b,"Wi-Fi",value("Wi-Fi  ·  свойства","Интерфейс"));
  item(b,"Драйвер",value("Драйвер wlan0"));
  item(b,"SDIO",value("SDIO  ·  ID и драйвер"));
  item(b,"Bluetooth",value("Bluetooth"));
  item(b,"Модули",value("Имена модулей"));
  item(b,"Файлы радио",value("Файлы-кандидаты"));
  item(b,"SoC / ABI",value("SoC","ABI"));
  item(b,"Графика",value("GPU","Видеовыход"));
  item(b,"ОЗУ",value("ОЗУ Android"));
  item(b,"Накопитель",value("Накопитель","Раздел данных"));
  StringBuilder hw=new StringBuilder();
  for(String t:new String[]{"avc","hevc","av01","x-vnd.on2.vp9","dolby-vision"})
   if(value("video/"+t).contains("(HW)"))hw.append(t.replace("x-vnd.on2.","")).append("  ");
  item(b,"Видео HW",hw.length()==0?"—":hw.toString());
  String inputs="—";
  for(int id:InputDevice.getDeviceIds()){
   InputDevice device=InputDevice.getDevice(id);
   if(device==null||device.isVirtual())continue;
   if(inputs.equals("—"))inputs=input(device);
   if(device.supportsSource(InputDevice.SOURCE_DPAD)&&device.isExternal()){inputs=input(device);break;}
  }
  item(b,"Ввод",inputs);
  LinearLayout wide=new LinearLayout(this);wide.setOrientation(1);
  item(wide,"Система",value("Build fingerprint"));
  item(wide,"Vendor",value("Vendor fingerprint"));
  panel.addView(wide,new LinearLayout.LayoutParams(-1,0,2));
  panel.addView(fit("—  нет данных         ОК  подробности         Меню  сохранить TXT         Назад  К фото",1.3f,AQUA,1),-1,3*u);
  panel.setOnClickListener(v->turn(1));panel.setOnLongClickListener(v->{export();return true;});
 }
 final Inventory inv=new Inventory(new File("/"));
 final Page[] photos={new Page("Система и связь"),new Page("Доступ к драйверам")};
 boolean saving;
 void collectPhotos(){
  String module=pick(get("persist.log.tag.module_info"));
  if(!module.matches("[a-zA-Z0-9_.-]{1,20}:[a-zA-Z0-9_.-]{1,25}:0x[0-9a-fA-F]{1,8}:0x[0-9a-fA-F]{1,8}"))module="";
  String wifi=pick(get("persist.log.tag.wlan_vendor"));
  String bt=pick(get("persist.log.tag.bluetooth_vendor"));
  String btSupport=get("persist.log.tag.bluetooth_support");
  Page p=photos[0];
  p.put("Сборка",Build.DISPLAY+"  /  "+Build.VERSION.INCREMENTAL);
  String vendor=get("ro.vendor.build.fingerprint");
  int slash=vendor.lastIndexOf('/'),colon=vendor.indexOf(':',slash+1);
  p.put("Vendor  /  ядро",(slash>=0&&colon>slash?vendor.substring(slash+1,colon):"—")+"  /  "+System.getProperty("os.version","—"));
  p.put("Модуль",module);
  p.put("Wi-Fi",pick(wifi,"—")+"  /  "+pick(value("Драйвер wlan0"),"—"));
  p.put("Коды SDIO",value("SDIO  ·  ID и драйвер"));
  p.put("Bluetooth",pick(bt,"—")+"  /  "+("1".equals(btSupport)?"включён в конфигурации":"0".equals(btSupport)?"отключён в конфигурации":"нет флага"));
  p.put("Сервер обновлений",pick(Inventory.ota(),"адрес в свойствах не найден"));
  inv.scan();
  p=photos[1];
  p.put("Параметры ОС","system  "+inv.found("system")+"   /   vendor  "+inv.found("vendor"));
  p.put("Файлы AIC",inv.radio());
  p.put("Связь","hwinfo  "+inv.found("hwinfo")+"   /   libbt-aic  "+inv.found("btlib"));
  p.put("Модули .ko",inv.mods());
  p.put("Ядро модулей",pick(join(inv.releases),"нет данных"));
  p.put("Видео XML",inv.media());
  p.put("Пульт TVM",inv.labels.contains("remote")?"есть раскладка TVM":inv.labels.contains("generic")?"видна только общая раскладка":"нет данных");
  p.put("В архиве",inv.files.size()==0?"Только отчёт и список проверок":inv.files.size()+" файлов + отчёт и список проверок");
  Page info=page("Файлы и модули");
  info.put("Из /proc/modules",loadedModules());
  info.put("Из /sys/module",sysModules());
  info.put("Списки модулей","load  "+inv.found("load")+"   /   builtin  "+inv.found("builtin"));
  info.put("Библиотека Mali",inv.found("gpu"));
  info.put("Аудио",inv.found("audio"));
  info.put("Файлы AIC","Показано число совпадений SHA-256. В каждой группе до 8 файлов.");
  info.put("Нет данных","Файл может отсутствовать или быть закрыт для приложения");
 }
 void photo(int n){
  Page p=photos[n];panel.removeAllViews();panel.setPadding(5*u,3*u,5*u,2*u);
  LinearLayout top=new LinearLayout(this);
  TextView title=fit("VΛRDEN    /    ДИАГНОСТИКА    2.1",1.62f,AQUA,1);
  top.addView(title,new LinearLayout.LayoutParams(0,-1,1));
  TextView badge=fit("ФОТО   "+(n+1)+"   ИЗ   2",1.75f,AQUA,1);
  badge.setGravity(Gravity.RIGHT|Gravity.CENTER_VERTICAL);top.addView(badge,u*23,-1);
  panel.addView(top,-1,4*u);
  TextView t=fit(p.name,3.05f,WHITE,1);t.setTypeface(Typeface.DEFAULT_BOLD);
  panel.addView(t,-1,6*u);
  for(int i=0;i<p.rows.size();i++){
   String[] row=p.rows.get(i);
   LinearLayout line=new LinearLayout(this);
   line.setBackgroundColor((i%2==0)?0x2443b7c2:0x14398ca6);
   line.setPadding(u,0,u,0);
   line.addView(fit(row[0],1.84f,0xffb5cfeb,1),25*u,-1);
   line.addView(fit(row[1],2.15f,WHITE,2),new LinearLayout.LayoutParams(0,-1,1));
   panel.addView(line,new LinearLayout.LayoutParams(-1,0,1));
  }
  status=fit(n==0?"Сфотографируйте экран     •     ОК   Второе фото     •     Назад   К сверке":
    "ОК   К сверке и ZIP     •     ◀   Первое фото     •     ▶   Подробности     •     Назад   К сверке",1.64f,AQUA,1);
  panel.addView(status,-1,5*u);
  panel.setOnClickListener(v->{if(n==0)turn(1);else exportZip();});
  panel.setOnLongClickListener(v->{exportZip();return true;});
 }
 // The first screen remains useful even if the TV has no file picker or mounted USB.
 static final int START=-4;
 static final String ZIP="Varden-Diagnostics-2.1.zip";
 List<LocalDownloads.Target> destinations;
 int targetIndex;
 String result="";
 boolean failed;
 final Map<String,String> lastSaved=new HashMap<>();

 void radioLine(String name,String hash,String match,int color,int index){
  LinearLayout line=new LinearLayout(this);
  if(index>0)line.setBackgroundColor(index%2==0?0x2443b7c2:0x14398ca6);
  line.setPadding(u,0,u,0);
  float size=index==0?1.48f:1.92f;
  line.addView(fit(name,size,index==0?DIM:WHITE,1),36*u,-1);
  line.addView(fit(hash,size,index==0?DIM:0xffbed6f1,1),25*u,-1);
  line.addView(fit(match,size,color,1),new LinearLayout.LayoutParams(0,-1,1));
  panel.addView(line,new LinearLayout.LayoutParams(-1,0,1));
 }
 void startScreen(){
  panel.removeAllViews();panel.setPadding(5*u,2*u,5*u,2*u);
  panel.addView(fit("VΛRDEN   /   ДИАГНОСТИКА    2.1                         "+Build.DISPLAY,1.65f,AQUA,1),-1,4*u);
  TextView title=fit("Сверка драйверов",2.95f,WHITE,1);
  title.setTypeface(Typeface.DEFAULT_BOLD);panel.addView(title,-1,5*u);
  radioLine("Файл AIC","Начало SHA-256","Совпадение",DIM,0);
  String dir=inv.radioDir();int i=0;
  for(String name:new TreeSet<>(Reference.RADXA.keySet())){
   String h=inv.hashes.get(dir+name),match=inv.match(name);
   radioLine(name,h==null?"—":h.substring(0,12),match,
    h==null?DIM:match.equals("отличается")?0xffffcf8c:AQUA,++i);
  }
  String modules="Ядро модулей     BSP  "+inv.moduleRelease("aic8800_bsp")+"     FDRV  "+inv.moduleRelease("aic8800_fdrv")
     +"     BT  "+inv.moduleRelease("aic8800_btlpm")+"     Mali  "+inv.moduleRelease("mali_kbase");
  panel.addView(fit(modules,1.67f,WHITE,1),-1,4*u);
  String selected=destinations.get(targetIndex).label;
  if(Build.VERSION.SDK_INT>=29)selected+="   /   Download";
  TextView target=fit(destinations.size()>1?"◀     "+selected+"     ▶":selected,1.91f,WHITE,1);
  target.setGravity(Gravity.CENTER);target.setBackgroundColor(0xff1b6084);
  panel.addView(target,-1,5*u);
  String message=result;
  if(message.isEmpty())message=destinations.size()>1?"Выберите накопитель стрелками ◀  ▶":"Для сверки можно просто сфотографировать этот экран";
  status=fit(message,1.91f,failed?0xffffc384:AQUA,1);
  panel.addView(status,-1,4*u);
  String hint=saving?"Не отключайте накопитель до завершения записи":
   "ОК   Сохранить ZIP      •      ↓   Сведения      •      Меню   Обновить список      •      Назад   Выход";
  panel.addView(fit(hint,1.59f,WHITE,1),-1,3*u);
  panel.setOnClickListener(v->exportZip());panel.setOnLongClickListener(v->{refreshTargets();return true;});
 }
 void selectTarget(int step){
  if(saving||destinations.size()<2)return;
  targetIndex=(targetIndex+destinations.size()+step)%destinations.size();
  result="";failed=false;show();
 }
 void refreshTargets(){
  if(!ready||saving)return;
  saving=true;result="Проверяю накопители…";failed=false;show();
  new Thread(()->{
   List<LocalDownloads.Target> next=LocalDownloads.targets(this);
   runOnUiThread(()->{
    if(isFinishing()||isDestroyed())return;
    destinations=next;targetIndex=0;lastSaved.clear();saving=false;
    result=next.size()>1?"Выберите накопитель стрелками ◀  ▶":"Для записи доступен только один вариант";
    show();
   });
  }).start();
 }
 void directSave(boolean zip,String text){
  if(saving||!ready)return;
  LocalDownloads.Target target=destinations.get(targetIndex);
  String key=target.id+(zip?"/zip":"/txt");
  pos=START;
  if(zip&&lastSaved.containsKey(key)){
   result="Уже сохранён   ·   "+lastSaved.get(key);failed=false;show();return;
  }
  saving=true;failed=false;result="Запись и проверка…";show();
  new Thread(()->{
   String path=null;
   try{
    path=LocalDownloads.save(this,target,zip?ZIP:"Varden-Diagnostics.txt",zip?"application/zip":"text/plain",
     out->{if(zip)inv.zip(out,archiveText());else out.write(text.getBytes("UTF-8"));});
   }catch(Exception ignored){}
   final String location=path;
   runOnUiThread(()->{
    if(isFinishing()||isDestroyed())return;
    saving=false;failed=location==null;
    if(failed)result=destinations.size()>1?"Запись не подтверждена. Выберите другой накопитель или пришлите фото.":"Запись не подтверждена. Сфотографируйте этот экран.";
    else{
     result=(zip?"ZIP":"TXT")+" сохранён и проверен   ·   "+location;
     if(zip)lastSaved.put(key,location);
    }
    show();
   });
  }).start();
 }

 void exportZip(){
  if(saving||!ready)return;
  if(pos!=START){pos=START;show();return;}
  if(Build.VERSION.SDK_INT>=29){directSave(true,null);return;}
  try{
   startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
    .setType("application/zip").putExtra(Intent.EXTRA_TITLE,ZIP),8);
  }catch(Exception ex){notice("Выбор папки недоступен. Сфотографируйте сверку драйверов.");}
 }
 void notice(String s){
  if(isDestroyed()||isFinishing())return;
  Toast.makeText(this,s,Toast.LENGTH_LONG).show();
 }
 String archiveText(){
  StringBuilder b=new StringBuilder("VΛRDEN Diagnostics 2.1\nЛокальная диагностика. Только доступные данные.\n");
  for(Page p:photos)for(String[] row:p.rows)b.append(row[0]+" = "+row[1]+"\n");
  b.append("Из /proc/modules = "+loadedModules()+"\nИз /sys/module = "+sysModules()+"\n");
  for(Page p:pages)if(p.name.equals("Декодеры видео"))for(String[] row:p.rows)b.append(row[0]+" = "+row[1]+"\n");
  return b.toString();
 }

 void show(){
  if(pos==START){startScreen();return;}
  if(pos<-1){photo(pos+3);return;}
  if(pos<0){summary();return;}
  panel.setPadding(5*u,3*u,5*u,2*u);
  panel.removeAllViews(); Page p=pages.get(pos);
  TextView header=label("VΛRDEN     /     ДИАГНОСТИКА                                      "+(pos+1)+"   /   "+pages.size(),1.35f,AQUA);
  panel.addView(header,-1,3*u);TextView title=label(p.name,2.85f,WHITE);title.setTypeface(Typeface.DEFAULT_BOLD);panel.addView(title,-1,6*u);
  for(String[] r:p.rows){
   LinearLayout line=new LinearLayout(this);line.setGravity(Gravity.CENTER_VERTICAL);line.setPadding(u,0,u,0);
   if((panel.getChildCount()&1)==0)line.setBackgroundColor(0x1513bfce);
   line.addView(label(r[0],1.48f,DIM),u*25,-1);
   String val=r[0].equals("Последняя кнопка")?last:r[1];
   TextView value=label(val,1.8f,val.equals(EMPTY)?DIM:WHITE);
   value.setMaxLines(2);value.setEllipsize(android.text.TextUtils.TruncateAt.END);
   value.setAutoSizeTextTypeUniformWithConfiguration(u,Math.max(u+1,(int)(u*1.82)),1,0);
   line.addView(value,new LinearLayout.LayoutParams(0,-1,1));panel.addView(line,new LinearLayout.LayoutParams(-1,0,1));
  }
  status=label("◀  ▶   Страницы         ОК   Далее         Меню   Сохранить TXT         Назад   Сводка",1.33f,AQUA);
  panel.addView(status,-1,4*u);
  panel.setOnClickListener(v->turn(1));panel.setOnLongClickListener(v->{export();return true;});
 }
 void turn(int d){if(ready&&!saving){pos=START+Math.floorMod(pos-START+d,pages.size()-START);show();}}
 public void onBackPressed(){
  if(saving)return;
  if(!ready||pos==START){finish();return;}
  pos=pos>=0?-1:pos==-1?-3:START;show();
 }
 static String input(InputDevice dev){
  if(dev==null)return "";
  return clean(dev.getName())+String.format(Locale.ROOT,"   [%04X / %04X]",dev.getVendorId(),dev.getProductId());
 }
 public boolean dispatchKeyEvent(KeyEvent e){
  int k=e.getKeyCode();
  if(k==4){
   if(e.getAction()==KeyEvent.ACTION_UP&&!e.isCanceled())onBackPressed();
   return true;
  }
  if(ready&&pos==START&&(k==82||k==165||k==21||k==22||k==23||k==66||k==160||k==19||k==20)){
   if(e.getAction()==KeyEvent.ACTION_DOWN&&e.getRepeatCount()==0&&!saving){
    if(k==21||k==22)selectTarget(k==21?-1:1);
    else if(k==82||k==165)refreshTargets();
    else if(k==19||k==20)turn(1);
    else exportZip();
   }
   return true;
  }
  if(e.getAction()==0&&e.getRepeatCount()==0){
   last=input(e.getDevice())+"   "+KeyEvent.keyCodeToString(k)+"   scan "+e.getScanCode();
   if(k==82||k==165){if(ready){if(pos<-1)exportZip();else export();}return true;}
   if(k==21||k==19){turn(-1);return true;}
   if(k==22||k==20||k==23||k==66||k==160){
    if(ready&&pos==-2&&(k==23||k==66||k==160))exportZip();
    else if(ready&&pos==pages.size()-1&&(k==23||k==66||k==160))export();
    else turn(1);return true;
   }
  }
  if(k==82||k==165||k==21||k==19||k==22||k==20||k==23||k==66||k==160)return true;
  return super.dispatchKeyEvent(e);
 }
 String textReport(){
  StringBuilder b=new StringBuilder("VΛRDEN Diagnostics 2.1\n");
  for(Page p:pages){b.append("\n").append(p.name).append("\n");for(String[] r:p.rows)b.append(r[0]).append(" = ").append(r[0].equals("Последняя кнопка")?last:r[1]).append("\n");}
  return b.toString();
 }
 void export(){
  if(!ready||saving)return;
  if(Build.VERSION.SDK_INT>=29){directSave(false,textReport());return;}
  try{startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("text/plain").putExtra(Intent.EXTRA_TITLE,"Varden-Diagnostics.txt"),7);}
  catch(Exception ex){Toast.makeText(this,"На приставке нет выбора файлов. Сфотографируйте сводку.",1).show();}
 }
 protected void onActivityResult(int req,int code,Intent data){
  super.onActivityResult(req,code,data);
  if(req==8){
   if(code!=RESULT_OK||data==null||data.getData()==null)return;
   if(!ready||saving){notice("Дождитесь завершения проверки и повторите сохранение");return;}
   saving=true;notice("Сохраняю ZIP…");
   new Thread(()->{
    boolean complete=false;
    try(OutputStream out=getContentResolver().openOutputStream(data.getData(),"wt")){
     if(out!=null){inv.zip(out,archiveText());complete=true;}
    }catch(Exception e){complete=false;}
    final boolean success=complete;
    runOnUiThread(()->{saving=false;notice(success?"Архив сохранён":"Ошибка записи. Используйте два фото.");});
   }).start();
   return;
  }
  if(req!=7||code!=RESULT_OK||data==null||data.getData()==null)return;
  try(OutputStream stream=getContentResolver().openOutputStream(data.getData(),"wt")){
   stream.write(textReport().getBytes("UTF-8"));Toast.makeText(this,"Отчёт сохранён",0).show();
  }catch(Exception ex){Toast.makeText(this,"Не удалось сохранить. Сфотографируйте сводку.",1).show();}
 }
 void collect(){
  Page p=page("Плата и прошивка");
  p.put("Устройство",Build.MANUFACTURER+"   /   "+Build.MODEL);
  p.put("Плата  ·  Board",Build.BOARD);
  p.put("Платформа",pick(props("ro.board.platform ro.hardware.chipname"),Build.HARDWARE)+"   /   "+Build.DEVICE);
  p.put("Ревизия",pick(props("ro.boot.hardware.revision ro.boot.hwrev ro.boot.boardrev ro.revision ro.boot.hardware.sku"),Build.VERSION.SDK_INT>=31?Build.SKU:""));
  p.put("Device tree",sys("/proc/device-tree/model","/sys/firmware/devicetree/base/model"));
  p.put("Совместимость",sys("/proc/device-tree/compatible","/sys/firmware/devicetree/base/compatible"));
  p.put("Сборка",Build.DISPLAY+"   /   "+Build.VERSION.INCREMENTAL);
  p.put("Android",Build.VERSION.RELEASE+"   ·   API "+Build.VERSION.SDK_INT+"   ·   "+Build.VERSION.SECURITY_PATCH);
  p=page("Wi-Fi и Bluetooth");
  p.put("Wi-Fi  ·  свойства",props("ro.boot.wificonfig ro.vendor.wifi.chip ro.hardware.wifi ro.wifi.chiptype wifi.chip.type vendor.wifi.chiptype persist.vendor.wifi.chiptype"));
  p.put("Драйвер wlan0",driver());
  p.put("SDIO  ·  ID и драйвер",sdio());
  p.put("Bluetooth",props("persist.log.tag.bluetooth_vendor ro.hardware.bluetooth ro.vendor.bluetooth.soc vendor.bluetooth.soc ro.bluetooth.soc persist.vendor.bluetooth.soc"));
  p.put("Имена модулей",modules());
  p.put("Файлы-кандидаты",files());
  p.put("Интерфейс",props("wifi.interface vendor.wifi.interface"));
  p.put("Подсказка","Названия файлов сами по себе не подтверждают модель чипа");
  p=page("Загрузка и разделы");
  p.put("Загрузчик",pick(Build.BOOTLOADER,get("ro.bootloader")));
  p.put("Ядро Linux",System.getProperty("os.version"));
  p.put("Verified Boot",get("ro.boot.verifiedbootstate"));
  p.put("Состояние vbmeta",get("ro.boot.vbmeta.device_state"));
  p.put("Flash locked",get("ro.boot.flash.locked"));
  p.put("Слот и A/B",props("ro.boot.slot_suffix ro.build.ab_update ro.virtual_ab.enabled"));
  p.put("Динамич. разделы",props("ro.boot.dynamic_partitions ro.boot.dynamic_partitions_retrofit"));
  p.put("Видимые разделы",partitions());
  p=page("Система и аппаратная платформа");
  p.put("Build fingerprint",Build.FINGERPRINT);
  p.put("Vendor fingerprint",get("ro.vendor.build.fingerprint"));
  p.put("Тип сборки",Build.TYPE+"   /   "+Build.TAGS);
  p.put("Аппаратное имя",Build.HARDWARE);
  p.put("SoC",pick(Build.VERSION.SDK_INT>=31?pick(Build.SOC_MODEL):"",field(read("/proc/cpuinfo"),"Hardware")));
  p.put("ABI",String.join(", ",Build.SUPPORTED_ABIS));
  p.put("Ядра CPU",pick(sys("/sys/devices/system/cpu/present"),""+Runtime.getRuntime().availableProcessors()));
  p.put("Vendor API / VNDK",props("ro.vendor.api_level ro.vndk.version ro.product.first_api_level"));
  p=page("Память, накопитель и графика");
  try{ActivityManager.MemoryInfo mem=new ActivityManager.MemoryInfo();getSystemService(ActivityManager.class).getMemoryInfo(mem);
   p.put("ОЗУ Android",mem.totalMem/1048576+" МиБ   ·   доступно "+mem.availMem/1048576+" МиБ");
   StatFs fs=new StatFs(getFilesDir().getPath());p.put("Раздел данных",fs.getTotalBytes()/1073741824.0>0?String.format(Locale.ROOT,"%.1f ГиБ   ·   свободно %.1f ГиБ",fs.getTotalBytes()/1073741824.0,fs.getAvailableBytes()/1073741824.0):"");
  }catch(Exception ignored){}
  p.put("Накопитель",sys("/sys/block/mmcblk0/device/name","/sys/block/mmcblk1/device/name"));
  p.put("GPU",gpu());
  try{Display.Mode mode=getWindowManager().getDefaultDisplay().getMode();p.put("Видеовыход",mode.getPhysicalWidth()+" × "+mode.getPhysicalHeight()+"   ·   "+Math.round(mode.getRefreshRate())+" Гц");}catch(Exception ignored){}
  p.put("Часовой пояс",TimeZone.getDefault().getID());
  p.put("Производитель SoC",Build.VERSION.SDK_INT>=31?Build.SOC_MANUFACTURER:"");
  p=page("Декодеры видео");
  String[] types={"video/avc","video/hevc","video/av01","video/x-vnd.on2.vp9","video/x-vnd.on2.vp8","video/dolby-vision","video/mpeg2"};
  try{
   MediaCodecInfo[] codecs=new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos();
   for(String t:types){Set<String> names=new LinkedHashSet<>();
    for(MediaCodecInfo c:codecs)if(!c.isEncoder()&&Arrays.asList(c.getSupportedTypes()).contains(t))names.add(c.getName()+(Build.VERSION.SDK_INT>=29&&c.isHardwareAccelerated()?" (HW)":""));
    p.put(t,join(names));}
  }catch(Exception e){p.put("Ошибка","Список кодеков недоступен");}
  p=page("Пульт и устройства ввода");
  p.put("Последняя кнопка",last);
  Set<String> devices=new LinkedHashSet<>();
  for(int id:InputDevice.getDeviceIds()){InputDevice dev=InputDevice.getDevice(id);if(dev!=null&&!dev.isVirtual())devices.add(input(dev));}
  int counter=0;for(String name:devices){if(++counter>6){p.put("Другие",join(new ArrayList<>(devices).subList(6,devices.size())));break;}p.put("Устройство "+counter,name);}
  if(devices.isEmpty())p.put("Подключено",EMPTY);
   }
 void transferPage(){
  Page p=page("Передача отчёта");
  p.put("ОК","Сохранить TXT на выбранный при старте накопитель");
  p.put("Без выбора файлов","Сфотографируйте экран «Сверка драйверов»");
  p.put("Данные","Включены версии системы и имена устройств ввода");
  p.put("Конфиденциальность","Приложение не запрашивает серийный номер, MAC или пароли");
  p.put("Ограничения","Пустые поля означают, что Android не отдал значение");
  p.put("Выход","Нажмите Назад");
 }
 static String gpu(){
  EGLDisplay d=EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);EGLSurface s=EGL14.EGL_NO_SURFACE;EGLContext c=EGL14.EGL_NO_CONTEXT;
  try{
   if(!EGL14.eglInitialize(d,null,0,null,0))return "";
   EGLConfig[] config=new EGLConfig[1];int[] count=new int[1];
   if(!EGL14.eglChooseConfig(d,new int[]{EGL14.EGL_SURFACE_TYPE,EGL14.EGL_PBUFFER_BIT,EGL14.EGL_RENDERABLE_TYPE,EGL14.EGL_OPENGL_ES2_BIT,EGL14.EGL_NONE},0,config,0,1,count,0)||count[0]<1)return "";
   c=EGL14.eglCreateContext(d,config[0],EGL14.EGL_NO_CONTEXT,new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION,2,EGL14.EGL_NONE},0);
   s=EGL14.eglCreatePbufferSurface(d,config[0],new int[]{EGL14.EGL_WIDTH,1,EGL14.EGL_HEIGHT,1,EGL14.EGL_NONE},0);
   return EGL14.eglMakeCurrent(d,s,s,c)?GLES20.glGetString(GLES20.GL_RENDERER):"";
  }catch(Exception e){return "";}finally{
   EGL14.eglMakeCurrent(d,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_CONTEXT);
   if(s!=EGL14.EGL_NO_SURFACE)EGL14.eglDestroySurface(d,s);
   if(c!=EGL14.EGL_NO_CONTEXT)EGL14.eglDestroyContext(d,c);
   EGL14.eglTerminate(d);
  }
 }
}
