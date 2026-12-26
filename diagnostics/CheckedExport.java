package studio.varden.diagnostics;

import java.io.*;
import java.security.*;
import java.util.Arrays;
import java.util.Locale;

// A pending entry belongs to this attempt only. Never replace an existing file.
final class CheckedExport {
 interface Entry {
  OutputStream write() throws IOException;
  InputStream read() throws IOException;
  void publish() throws IOException;
  void discard();
 }
 interface Payload { void writeTo(OutputStream out) throws IOException; }

 static boolean usable(String label,long bytes){
  String name=label.toUpperCase(Locale.ROOT).replaceAll("[^A-Z0-9]","");
  return bytes>=128L*1024*1024&&!name.contains("UEFINTFS");
 }

 // Verify the stored bytes before making the new file visible.
 static long save(Entry entry,Payload payload)throws Exception{
  boolean done=false;
  try{
   MessageDigest sha=MessageDigest.getInstance("SHA-256");
   OutputStream raw=entry.write();
   if(raw==null)throw new IOException("open");
   try(DigestOutputStream out=new DigestOutputStream(raw,sha)){
    // ZipOutputStream closes its delegate. Close the provider stream only once.
    payload.writeTo(new OutputStream(){
     public void write(int b)throws IOException{out.write(b);}
     public void write(byte[] b,int off,int n)throws IOException{out.write(b,off,n);}
     public void flush()throws IOException{out.flush();}
    });
   }
   byte[] expected=sha.digest();
   long size=0;
   try(InputStream in=entry.read()){
    if(in==null)throw new IOException("read");
    int n;byte[] buffer=new byte[32768];
    while((n=in.read(buffer))!=-1){
     if(n==0||(size+=n)>24L*1024*1024)throw new IOException("length");
     sha.update(buffer,0,n);
    }
   }
   if(size==0||!Arrays.equals(expected,sha.digest()))throw new IOException("verification");
   entry.publish();done=true;
   return size;
  }finally{if(!done)entry.discard();}
 }
}
