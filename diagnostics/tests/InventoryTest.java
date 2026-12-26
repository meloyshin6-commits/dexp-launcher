package studio.varden.diagnostics;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import static java.nio.charset.StandardCharsets.UTF_8;
public final class InventoryTest {
 static void write(Path dir,String name,String data)throws IOException{
  Path f=dir.resolve(name);
  Files.createDirectories(f.getParent());Files.write(f,data.getBytes(UTF_8));
 }
 static void check(boolean ok){if(!ok)throw new AssertionError();}
 public static void main(String[] args)throws Exception{
  Path root=Paths.get(args[0]);
  Files.createDirectories(root);
  Inventory empty=new Inventory(root.toFile());
  empty.scan();check(empty.files.isEmpty()&&empty.releases.isEmpty());
  ByteArrayOutputStream bytes=new ByteArrayOutputStream();empty.zip(bytes,"test");
  try(ZipInputStream zip=new ZipInputStream(new ByteArrayInputStream(bytes.toByteArray()))){
   check(zip.getNextEntry().getName().equals("Varden-Report.txt"));
   check(zip.getNextEntry().getName().equals("SHA256.txt")&&zip.getNextEntry()==null);
  }
  check(Inventory.host("https://ota.example.org/path?secret=token").equals("ota.example.org"));
  check(Inventory.host("https://somebody:pass@ota.example.org/path").isEmpty());
  check(Inventory.host("http://192.168.1.1/").isEmpty());
  write(root,"system/build.prop","ro.serialno=SECRET\nro.build.display.id=TEST\n");
  write(root,"vendor/build.prop","ro.vendor.build.fingerprint=vendor\nro.boot.serialno=SECRET\n");
  write(root,"vendor/etc/hwinfo.conf","[module]\nmodule_name = aic8800\nother=SECRET\n");
  write(root,"vendor/etc/firmware/aic_userconfig.txt","SECRET");
  write(root,"vendor/lib/libbt-aic.so","SECRET");
  write(root,"vendor/usr/keylayout/Vendor_1d5a_Product_c081.kl","key 106 DPAD_RIGHT");
  write(root,"vendor/etc/media_codecs.xml","<MediaCodecs/>");
  write(root,"data/accounts.xml","SECRET");
  write(root,"vendor/lib/modules/aic8800_bsp.ko","vermagic=wrong");
  write(root,"vendor/lib/modules/sunxi_rfkill.ko","radio dependency");
  write(root,"vendor/lib/modules/unrelated.ko","SECRET");
  check(Probe.radio("sunxi_rfkill")&&!Probe.radio("unrelated"));
  Inventory inv=new Inventory(root.toFile());inv.scan();
  check(inv.files.containsKey("vendor/lib/modules/sunxi_rfkill.ko"));
  check(inv.files.size()==7&&inv.releases.isEmpty());
  check(inv.labels.contains("remote")&&inv.labels.contains("btlib"));
  check(!inv.files.containsKey("vendor/lib/libbt-aic.so"));
  check(new String(inv.files.get("system/build.prop"),UTF_8).equals("ro.build.display.id=TEST\n"));
  for(byte[] b:inv.files.values())check(!new String(b,UTF_8).contains("SECRET"));
  check(!inv.log.toString().contains("SECRET"));
  if(args.length>1){
   Inventory real=new Inventory(new File(args[1]));real.scan();
   check(real.radio().contains("Apollo 8")&&real.media().contains("Apollo"));
   check(real.releases.equals(Collections.singleton("4.9.191")));
   check(real.labels.contains("remote"));
   try(OutputStream o=new FileOutputStream(args[2])){real.zip(o,"test");}
   System.out.println("reference files="+real.files.size()+" "+real.radio()+" / "+real.media()+" / "+real.mods()+" / "+real.releases);
  }
  System.out.println("PASS");
 }
}
