package studio.varden.diagnostics;

import java.io.*;
import java.util.*;
import java.util.zip.*;

public final class ExportTest {
 static void check(boolean value){if(!value)throw new AssertionError();}
 static final class Fake implements CheckedExport.Entry {
  final String fail;
  final ByteArrayOutputStream bytes=new ByteArrayOutputStream();
  boolean published,deleted,read;
  Fake(String f){fail=f;}
  public OutputStream write()throws IOException{
   if(fail.equals("removed"))throw new IOException();
   if(fail.equals("null output"))return null;
   if(fail.equals("close"))return new FilterOutputStream(bytes){
    public void close()throws IOException{super.close();throw new IOException("disk full");}
   };
   return bytes;
  }
  public InputStream read()throws IOException{
   read=true;
   if(fail.equals("null input"))return null;
   if(fail.equals("read"))throw new IOException();
   byte[] b=bytes.toByteArray();
   if(fail.equals("damage"))b[b.length/2]^=1;
   if(fail.equals("short"))b=Arrays.copyOf(b,b.length-1);
   return new ByteArrayInputStream(b);
  }
  public void publish()throws IOException{
   check(!deleted&&read);
   if(fail.equals("publish"))throw new IOException();
   published=true;
  }
  public void discard(){check(!published);deleted=true;}
 }
 public static void main(String[] args)throws Exception{
  check(!CheckedExport.usable("USB",0));
  check(!CheckedExport.usable("UEFI_NTFS",1L<<30));
  check(!CheckedExport.usable("Other",1<<20));
  check(CheckedExport.usable("Flash",28L<<30));
  Inventory inv=new Inventory(new File(args[0]));
  // Simulate the TV counters without assuming the identities of the matching files.
  String dir=Inventory.RADIO_DIRS[1];
  inv.hashes.put(Inventory.RADIO_DIRS[0]+"fw_patch.bin",Reference.APOLLO.get("fw_patch.bin"));
  for(String key:Reference.RADXA.keySet()){
   String h=key.startsWith("fw_adid")||key.equals("fw_patch.bin")?Reference.RADXA.get(key):Inventory.digest(key.getBytes("UTF-8"));
   inv.hashes.put(dir+key,h);
  }
  check(inv.radioDir().equals(dir)&&inv.radio().equals("8/8   ·   Apollo 2   ·   Radxa 3"));
  check(inv.match("fw_adid.bin").equals("Apollo + Radxa"));
  check(inv.match("fw_patch.bin").equals("Radxa")&&inv.match("fmacfw.bin").equals("отличается"));
  inv.hashes.put(dir+"fw_patch.bin",Reference.APOLLO.get("fw_patch.bin"));
  check(inv.match("fw_patch.bin").equals("Apollo")&&inv.match("missing").equals("нет данных"));
  check(inv.moduleRelease("mali_kbase").equals("—"));
  inv.moduleVersions.put("vendor/lib/modules/mali_kbase.ko","");
  check(inv.moduleRelease("mali_kbase").equals("?"));
  inv.moduleVersions.put("vendor/lib/modules/aic8800_bsp.ko","5.4.125+");
  check(inv.moduleRelease("aic8800_bsp").equals("5.4.125+"));
  Random r=new Random(1);
  for(int i=0;i<20;i++){
   byte[] data=new byte[15000];r.nextBytes(data);
   inv.files.put("vendor/etc/test"+i,data);
  }
  Fake test=new Fake("");
  long length=CheckedExport.save(test,o->inv.zip(o,"test"));
  check(test.published&&!test.deleted&&length==test.bytes.size());
  try(ZipInputStream zip=new ZipInputStream(new ByteArrayInputStream(test.bytes.toByteArray()))){
   int n=0;while(zip.getNextEntry()!=null){zip.closeEntry();n++;}
   check(n==22);
  }
  for(String failure:new String[]{"removed","null output","write","close","null input","read","damage","short","empty","publish"}){
   Fake f=new Fake(failure);
   try{
    CheckedExport.save(f,o->{
     if(failure.equals("write"))throw new IOException();
     if(!failure.equals("empty"))o.write(new byte[]{1,2,3,4});
    });
    throw new AssertionError(failure);
   }catch(IOException expected){check(f.deleted&&!f.published);}
  }
  System.out.println("PASS 20 files + 2 reports, 10 failed write/verify/publish paths, media filters, AIC and module rows");
 }
}
