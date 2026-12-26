package studio.varden.diagnostics;
import java.io.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import java.util.regex.*;

final class Probe {
 static String join(Collection<String> ss){return String.join("  ·  ",ss);}
 static String clean(String s){
  if(s==null)return "";
  return s.replaceAll("[\\p{Cntrl}\\s]+"," ").replaceAll("(?i)\\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\\b","…").trim();
 }
 static String read(String path){
  try(InputStream f=new FileInputStream(path)){
   byte[] data=new byte[65536]; int size=0,n;
   while(size<data.length&&(n=f.read(data,size,data.length-size))>0)size+=n;
   return new String(data,0,size,"UTF-8").trim();
  }catch(Exception e){return "";}
 }
 static String pick(String... values){
  for(String v:values){String s=clean(v);if(!s.isEmpty()&&!s.equalsIgnoreCase("unknown"))return s;}
  return "";
 }
 static String sys(String... paths){
  for(String p:paths){String s=clean(read(p));if(!s.isEmpty())return s;}return "";
 }
 static String[] names(String directory){
  try{String[] a=new File(directory).list();if(a!=null){Arrays.sort(a);return a;}}catch(Exception ignored){}
  return new String[0];
 }
 static String get(String key){
  Process p=null;
  try{
   p=new ProcessBuilder("/system/bin/getprop",key).start();
   if(!p.waitFor(350,TimeUnit.MILLISECONDS))return "";
   try(BufferedReader r=new BufferedReader(new InputStreamReader(p.getInputStream(),"UTF-8"))){return pick(r.readLine());}
  }catch(Exception e){return "";}finally{if(p!=null)p.destroy();}
 }
 static String props(String keys){
  Set<String> set=new LinkedHashSet<>();
  for(String k:keys.split(" ")){String v=get(k);if(!v.isEmpty())set.add(v);}
  return join(set);
 }
 static String field(String data,String key){
  Matcher m=Pattern.compile("(?m)^"+Pattern.quote(key)+"\\s*[:=]\\s*([^\\r\\n]+)").matcher(data);
  return m.find()?clean(m.group(1)):"";
 }
 static String sdio(){
  Set<String> set=new LinkedHashSet<>();
  for(String dev:names("/sys/bus/sdio/devices")){
   String raw=read("/sys/bus/sdio/devices/"+dev+"/uevent");
   String id=field(raw,"SDIO_ID"),driver=field(raw,"DRIVER");
   if(!id.isEmpty()||!driver.isEmpty())set.add(clean(id+" "+driver));
  }
  return join(set);
 }
 static String driver(){
  String base="/sys/class/net/wlan0/device/";
  String d=field(read(base+"uevent"),"DRIVER");
  if(!d.isEmpty())return d;
  try{String path=new File(base+"driver").getCanonicalPath();if(path.contains("/drivers/"))return new File(path).getName();}catch(Exception ignored){}
  return "";
 }
 static boolean radio(String name){
  if("sunxi_rfkill".equals(name))return true;
  return name.toLowerCase(Locale.ROOT).matches(".*(wifi|wlan|bluetooth|btusb|btrtl|btmt|bthci|hci_uart|rtl[0-9]|8[1278][0-9]{2}|uwe[0-9]|ssv[0-9]|sprdwl|aic[0-9]|xradio|dhd|brcm|bcm[0-9]|aw8[0-9]|atbm|ap6[0-9]|mt76|mt79).*");
 }
 static String loadedModules(){
  Set<String> set=new LinkedHashSet<>();
  for(String line:read("/proc/modules").split("\n")){String n=line.split(" ")[0];if(radio(n))set.add(n);}
  return join(set);
 }
 static String sysModules(){
  Set<String> set=new LinkedHashSet<>();
  for(String n:names("/sys/module"))if(radio(n))set.add(n);
  return join(set);
 }
 static String modules(){
  Set<String> all=new LinkedHashSet<>();
  for(String s:new String[]{loadedModules(),sysModules()})if(!s.isEmpty())all.addAll(Arrays.asList(s.split("  ·  ")));
  return join(all);
 }
 static String files(){
  Set<String> set=new LinkedHashSet<>();
  for(String dir:new String[]{"/vendor/lib/modules","/vendor_dlkm/lib/modules","/vendor/firmware","/vendor/etc/firmware","/system/lib/modules"})
   for(String n:names(dir))if(radio(n)&&set.size()<14)set.add(n);
  return join(set);
 }
 static String partitions(){
  Set<String> parts=new LinkedHashSet<>();
  for(String n:names("/dev/block/by-name"))if(n.matches("(boot|vendor_boot|recovery|dtbo|super|vbmeta|system|vendor|product)(_[ab])?"))parts.add(n);
  return join(parts);
 }
}
