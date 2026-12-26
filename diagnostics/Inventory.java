package studio.varden.diagnostics;

import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.zip.*;
import static studio.varden.diagnostics.Probe.*;

final class Inventory {
 static final String[] MOD={"aic8800_bsp","aic8800_fdrv","aic8800_btlpm","sunxi_rfkill","bluetooth","mali_kbase","r8152","sunxi-hci","gpio-sunxi","ehci-sunxi","ohci-sunxi","fd650"};
 static final String[] LIB={"libbt-aic.so","egl/libGLES_mali.so","hw/hwcomposer.apollo.so","hw/gralloc.apollo.so","hw/audio.primary.apollo.so","libOmxVdec.so","libvdecoder.so","libvideoengine.so"};
 static final String[] RADIO_DIRS={"vendor/etc/firmware/","vendor/firmware/","system/etc/firmware/"};
 static final String[] MEDIA={"media_codecs.xml","media_codecs_performance.xml","media_codecs_allwinner_video.xml"};
 static final String[] PROP={"ro.build.display.id","ro.build.version.release","ro.build.version.incremental","ro.build.version.security_patch","ro.build.fingerprint","ro.vendor.build.fingerprint","ro.build.tags","ro.build.type","ro.build.id","ro.product.brand","ro.product.name","ro.product.device","ro.board.platform","ro.product.cpu.abilist","ro.vendor.api_level","ro.vndk.version"};
 static final int MB=1024*1024, TOTAL=20*MB;
 final File root;
 final Map<String,byte[]> files=new LinkedHashMap<>();
 final Map<String,String> hashes=new LinkedHashMap<>();
 final Map<String,String> moduleVersions=new LinkedHashMap<>();
 final Set<String> releases=new TreeSet<>();
 final Set<String> labels=new LinkedHashSet<>();
 final Set<String> seen=new HashSet<>();
 StringBuilder log=new StringBuilder("VARDEN 2.0 | Files read locally. Selected properties only. No partition images.\n");
 int bytes;
 Inventory(File r){root=r;}
 static String digest(byte[] buf)throws Exception{
  StringBuilder s=new StringBuilder();
  for(byte b:MessageDigest.getInstance("SHA-256").digest(buf))s.append(String.format(Locale.US,"%02x",b&255));
  return s.toString();
 }
 static String host(String value){
  try{
   URI uri=new URI(value);
   String h=uri.getHost();
   if(!("https".equalsIgnoreCase(uri.getScheme())||"http".equalsIgnoreCase(uri.getScheme()))||
      uri.getUserInfo()!=null||h==null||!h.matches("(?i)[a-z0-9.-]{1,94}\\.[a-z]{2,18}")||h.endsWith(".local"))return "";
   return h;
  }catch(Exception e){return "";}
 }
 static String ota(){
  for(String key:new String[]{"ro.ota.server","ro.ota.url","ro.vendor.ota.url","ro.vendor.ota.server","ro.fota.server","ro.fota.url","ro.product.ota.url","ro.update.server"}){
   String h=host(get(key)); if(!h.isEmpty())return h;
  }
  return "";
 }
 static byte[] filtered(byte[] buf,String path){
  if(!path.endsWith("build.prop")&&!path.endsWith("hwinfo.conf")&&!path.endsWith("aic_userconfig.txt"))return buf;
  String text=new String(buf,StandardCharsets.UTF_8);
  if(path.endsWith("aic_userconfig.txt")){
   if(text.toLowerCase(Locale.US).matches("(?s).*(password|ssid|passwd|psk|mac_addr|[0-9a-f]{2}([:-][0-9a-f]{2}){5}).*"))return new byte[0];
   return buf;
  }
  Set<String> allowed=path.endsWith("build.prop")?new HashSet<>(Arrays.asList(PROP)):
   new HashSet<>(Arrays.asList("bus_type","device_id","module_name","driver_name","driver_module_name","vendor_name","bt_support"));
  StringBuilder out=new StringBuilder();
  for(String line:text.split("\n")){
   if(path.endsWith("hwinfo.conf")&&line.trim().equals("[module]"))out.append("[module]\n");
   int p=line.indexOf('=');if(p<1)continue;
   String k=line.substring(0,p).trim();
   if(allowed.contains(k))out.append(k).append('=').append(clean(line.substring(p+1))).append('\n');
  }
  return out.toString().getBytes(StandardCharsets.UTF_8);
 }
 void take(String path,String group){
  try{
   File file=new File(root,path);
   if(!file.isFile()||file.length()<=0||!file.canRead())return;
   String canonical=file.getCanonicalPath();
   if(!canonical.startsWith(root.getCanonicalPath().replaceAll("/$","")+"/")||!seen.add(canonical))return;
   boolean library=path.endsWith(".so");
   int limit=library?32*MB:path.endsWith(".ko")?8*MB:path.endsWith(".bin")?4*MB:MB;
   if(file.length()>limit){log.append(path+" | size limit\n");return;}
   MessageDigest md=MessageDigest.getInstance("SHA-256");
   ByteArrayOutputStream copy=library?null:new ByteArrayOutputStream();
   int len=0;
   try(InputStream in=new BufferedInputStream(new FileInputStream(file))){
    byte[] b=new byte[16384]; int n;
    while((n=in.read(b))>0){
     if(n>limit-len)return;
     len+=n;if(copy!=null)copy.write(b,0,n);else md.update(b,0,n);
    }
   }
   if(len==0)return;
   byte[] raw=library?null:copy.toByteArray();
   byte[] safe=library?null:filtered(raw,path);
   if(path.endsWith(".ko")){
    String version=ModuleInfo.release(raw);
    moduleVersions.put(path,version);
    if(!version.isEmpty())releases.add(version);
   }
   String hash;
   if(library){
    StringBuilder s=new StringBuilder();
    for(byte b:md.digest())s.append(String.format(Locale.US,"%02x",b&255));
    hash=s.toString();
   }else if(path.endsWith("build.prop")||path.endsWith("hwinfo.conf"))hash=digest(safe);
   else hash=digest(raw);
   if(path.endsWith("aic_userconfig.txt")&&!hash.equals(Reference.APOLLO.get("aic_userconfig.txt"))&&
       !hash.equals(Reference.RADXA.get("aic_userconfig.txt")))safe=null;
   String desc="hash only";
   if(safe!=null&&safe.length>0&&bytes+safe.length<=TOTAL){
    files.put(path,safe);bytes+=safe.length;
    desc=path.endsWith("build.prop")||path.endsWith("hwinfo.conf")?"filtered":"copy";
   }
   hashes.put(path,hash);labels.add(group);
   log.append(path+" | "+desc+" | "+hash+"\n");
  }catch(Exception e){log.append(path+" | unavailable\n");}
 }
 void scan(){
  take("system/build.prop","system");take("vendor/build.prop","vendor");
  take("vendor/etc/hwinfo.conf","hwinfo");
  for(String dir:new String[]{"vendor/etc/","odm/etc/","system/etc/"}){
   for(String n:MEDIA)take(dir+n,"video");
   for(String n:names(new File(root,dir).getPath()))
    if(n.matches("media_codecs_[a-zA-Z0-9_.-]{1,64}\\.xml"))take(dir+n,"video");
  }
  for(String dir:RADIO_DIRS){
   for(String n:new TreeSet<>(Reference.APOLLO.keySet()))if(!n.endsWith(".xml"))take(dir+n,"radio");
  }
  for(String dir:new String[]{"vendor/usr/keylayout/","odm/usr/keylayout/","system/usr/keylayout/"}){
   for(String n:new String[]{"Vendor_1d5a_Product_c081.kl","TVM_Remote_Keyboard.kl","Generic.kl"})
    take(dir+n,n.equals("Generic.kl")?"generic":"remote");
   for(String n:names(new File(root,dir).getPath()))
    if(n.matches("Vendor_1d5a_Product_c081_Version_[a-f0-9]{4}\\.kl"))take(dir+n,"remote");
  }
  for(String dir:new String[]{"vendor/lib/modules/","vendor_dlkm/lib/modules/","system/lib/modules/"}){
   modulesAt(dir);
   String version=System.getProperty("os.version","");
   if(version.matches("[a-zA-Z0-9._+-]{1,100}")&&!version.contains(".."))modulesAt(dir+version+"/");
  }
  for(String dir:new String[]{"vendor/lib/","vendor/lib64/","system/lib/","system/lib64/"}){
   for(String n:LIB)take(dir+n,n.equals("libbt-aic.so")?"btlib":n.contains("mali")?"gpu":n.contains("audio")?"audio":"media");
  }
 }
 void modulesAt(String dir){
  take(dir+"modules.load","load");take(dir+"modules.builtin","builtin");
  for(String m:MOD)take(dir+m+".ko","mod");
 }
 String found(String name){return labels.contains(name)?"читается":"нет данных";}
 String media(){
  for(String dir:new String[]{"vendor/etc/","odm/etc/","system/etc/"}){
   String sha=hashes.get(dir+MEDIA[0]);if(sha!=null)return dir.split("/")[0]+"  ·  "+sha.substring(0,12)+(sha.equals(Reference.APOLLO.get(MEDIA[0]))?"  ·  Apollo":"");
  }
  return "нет данных";
 }
 // All comparisons use one directory. A tie keeps the first one in scan order.
 String radioDir(){
  String chosen="";int most=0;
  for(String dir:RADIO_DIRS){
   int n=0;
   for(String key:Reference.RADXA.keySet())if(hashes.containsKey(dir+key))n++;
   if(n>most){most=n;chosen=dir;}
  }
  return chosen;
 }
 String radio(){
  int n=0,a=0,r=0;
  String dir=radioDir();
  for(String key:Reference.RADXA.keySet()){
   String h=hashes.get(dir+key);
   if(h==null)continue;
   n++;
   if(h.equals(Reference.APOLLO.get(key)))a++;
   if(h.equals(Reference.RADXA.get(key)))r++;
  }
  return n==0?"нет данных":n+"/8   ·   Apollo "+a+"   ·   Radxa "+r;
 }
 String match(String name){
  String h=hashes.get(radioDir()+name);
  if(h==null)return "нет данных";
  boolean a=h.equals(Reference.APOLLO.get(name)),r=h.equals(Reference.RADXA.get(name));
  return a&&r?"Apollo + Radxa":a?"Apollo":r?"Radxa":"отличается";
 }
 String moduleRelease(String name){
  Set<String> found=new LinkedHashSet<>();
  for(Map.Entry<String,String> m:moduleVersions.entrySet()){
   if(m.getKey().endsWith("/"+name+".ko"))found.add(m.getValue().isEmpty()?"?":m.getValue());
  }
  return found.isEmpty()?"—":join(found);
 }
 String mods(){
  List<String> values=new ArrayList<>();
  for(String key:new String[]{"aic8800_bsp","aic8800_fdrv","aic8800_btlpm","mali_kbase","r8152","bluetooth"})
   for(String path:hashes.keySet())if(path.endsWith("/"+key+".ko")){values.add(key.replace("aic8800_",""));break;}
  return values.isEmpty()?"нет данных":join(values);
 }
 static void entry(ZipOutputStream z,String name,byte[] buf)throws IOException{
  z.putNextEntry(new ZipEntry(name));z.write(buf);z.closeEntry();
 }
 void zip(OutputStream stream,String report)throws IOException{
  try(ZipOutputStream z=new ZipOutputStream(new BufferedOutputStream(stream))){
   z.setLevel(2);
   entry(z,"Varden-Report.txt",report.getBytes(StandardCharsets.UTF_8));
   entry(z,"SHA256.txt",log.toString().getBytes(StandardCharsets.UTF_8));
   for(Map.Entry<String,byte[]> f:files.entrySet())entry(z,f.getKey(),f.getValue());
  }
 }
}
