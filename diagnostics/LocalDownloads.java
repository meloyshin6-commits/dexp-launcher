package studio.varden.diagnostics;

import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.storage.*;
import android.provider.MediaStore;
import static android.provider.MediaStore.MediaColumns.*;

import java.io.*;
import java.util.*;

// No document picker, filesystem paths or broad storage permissions on Android 10+.
final class LocalDownloads {
 static final String DIR=Environment.DIRECTORY_DOWNLOADS+"/";
 static final class Target {
  final String id,label;
  Target(String id,String label){this.id=id;this.label=label;}
 }
 static List<Target> targets(Context context){
  List<Target> result=new ArrayList<>();
  if(Build.VERSION.SDK_INT<29){
   result.add(new Target("picker","Системное окно"));
   return result;
  }
  if(Build.VERSION.SDK_INT>=30)try{
   StorageManager manager=context.getSystemService(StorageManager.class);
   Set<String> indexed=MediaStore.getExternalVolumeNames(context);
   for(StorageVolume v:manager.getStorageVolumes()){
    try{
     if(v.isPrimary()||!v.isRemovable()||!Environment.MEDIA_MOUNTED.equals(v.getState()))continue;
     String id=v.getMediaStoreVolumeName();
     File dir=v.getDirectory();
     if(id==null||!indexed.contains(id)||dir==null||id.equals(MediaStore.VOLUME_EXTERNAL_PRIMARY))continue;
     long bytes=dir.getTotalSpace();
     String name=Probe.clean(v.getDescription(context));
     if(!CheckedExport.usable(name,bytes))continue;
     if(name.length()>24)name=name.substring(0,23)+"…";
     String capacity=String.format(Locale.ROOT,"%.1f ГБ",bytes/1073741824.0);
     result.add(new Target(id,"Съёмный "+(result.size()+1)+"   ·   "+capacity+(name.isEmpty()?"":"   ·   "+name)));
    }catch(RuntimeException ignored){/* Volume removed during enumeration. */}
   }
  }catch(RuntimeException ignored){/* Primary downloads can still be available. */}
  result.add(new Target(MediaStore.VOLUME_EXTERNAL_PRIMARY,"Память приставки"));
  return result;
 }

 static String save(Context context,Target target,String file,String mime,CheckedExport.Payload payload)throws Exception{
  // Recheck the selected volume. Never silently redirect a write after hot-unplug.
  boolean present=false;
  for(Target t:targets(context))if(t.id.equals(target.id))present=true;
  if(!present)throw new FileNotFoundException("unmounted");
  ContentResolver resolver=context.getContentResolver();
  ContentValues values=new ContentValues();
  values.put(DISPLAY_NAME,file);
  values.put(MIME_TYPE,mime);
  values.put(RELATIVE_PATH,DIR);
  values.put(IS_PENDING,1);
  Uri item=resolver.insert(MediaStore.Downloads.getContentUri(target.id),values);
  if(item==null)throw new IOException("insert");
  long bytes=CheckedExport.save(new CheckedExport.Entry(){
   public OutputStream write()throws IOException{return resolver.openOutputStream(item,"w");}
   public InputStream read()throws IOException{return resolver.openInputStream(item);}
   public void publish()throws IOException{
    ContentValues done=new ContentValues();done.put(IS_PENDING,0);
    if(resolver.update(item,done,null,null)!=1)throw new IOException("publish");
   }
   public void discard(){try{resolver.delete(item,null,null);}catch(RuntimeException ignored){}}
  },payload);
  // MediaStore may add a numeric suffix if an export with this name already exists.
  String name="";
  try(Cursor c=resolver.query(item,new String[]{DISPLAY_NAME},null,null,null)){
   if(c!=null&&c.moveToFirst())name=Probe.clean(c.getString(0));
  }catch(RuntimeException ignored){}
  return DIR+name+"   ·   "+Math.max(1,(bytes+1023)/1024)+" КБ";
 }
}
