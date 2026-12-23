package studio.varden.tv;
import android.content.*;
import android.content.pm.*;
import android.graphics.drawable.GradientDrawable;
import android.view.*;
import android.widget.*;
import java.util.*;

final class BackupGrid extends LinearLayout {
 final Home home;
 final GridLayout tiles;
 final int unit;
 BackupGrid(Home h){
  super(h); home=h;unit=Math.max(1,getResources().getDisplayMetrics().widthPixels/100);
  setOrientation(VERTICAL); setPadding(4*unit,3*unit,4*unit,unit);
  setBackground(new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{0xff233969,0xff101727,0xff080d18}));
  TextView title=new TextView(h);
  title.setText("VΛRDEN TV    /    Приложения");
  title.setTextColor(0xffffffff);title.setTextSize(0,unit*2);addView(title);
  TextView tip=new TextView(h);tip.setText("Упрощённый экран. Для показа афиш проверьте Android System WebView.");
  tip.setTextColor(0xffbdcce1);tip.setPadding(0,unit,0,unit);tip.setTextSize(0,unit*1.25f);addView(tip);
  ScrollView scroll=new ScrollView(h);tiles=new GridLayout(h);tiles.setColumnCount(5);
  scroll.addView(tiles);addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
  addTile("Повторить запуск",v->home.recreate());addTile("Настройки",v->home.open("settings"));addTile("Главный экран",v->home.open("home"));
  PackageManager pm=h.getPackageManager();Set<String> seen=new HashSet<>();
  for(String type:new String[]{Intent.CATEGORY_LEANBACK_LAUNCHER,Intent.CATEGORY_LAUNCHER}){
   Intent q=new Intent(Intent.ACTION_MAIN).addCategory(type);
   for(ResolveInfo r:pm.queryIntentActivities(q,0)){
    ActivityInfo a=r.activityInfo;
    if(!a.exported||a.packageName.equals(h.getPackageName())||!seen.add(a.packageName))continue;
    Intent launch=new Intent(q).setClassName(a.packageName,a.name).addFlags(0x10200000);
    addTile(r.loadLabel(pm).toString(),v->{
     try{h.startActivity(launch);}catch(Exception ignored){Toast.makeText(h,"Не удалось открыть",0).show();}
    });
   }
  }
  tiles.getChildAt(0).requestFocus();
 }
 void addTile(String name,OnClickListener fn){
  Button b=new Button(home);b.setText(name);b.setAllCaps(false);b.setMaxLines(2);
  b.setTextSize(0,unit*1.42f);b.setOnClickListener(fn);b.setFocusable(true);
  b.setOnFocusChangeListener((v,f)->paint(b,f));paint(b,false);
  GridLayout.LayoutParams lp=new GridLayout.LayoutParams();
  lp.width=unit*17;lp.height=unit*9;lp.setMargins(unit/2,unit/2,unit/2,unit/2);tiles.addView(b,lp);
 }
 void paint(Button b,boolean f){
  GradientDrawable bg=new GradientDrawable();bg.setCornerRadius(unit);
  bg.setColor(f?0xffffffff:0xff30456d);b.setTextColor(f?0xff12203a:0xffffffff);b.setBackground(bg);
 }
}
