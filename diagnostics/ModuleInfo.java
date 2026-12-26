package studio.varden.diagnostics;
import java.nio.*;
import java.nio.charset.StandardCharsets;

final class ModuleInfo {
 // Read a release tag only from the named ELF section. Never load the module.
 static String release(byte[] b){
  if(b.length<64||b[0]!=127||b[1]!='E'||b[2]!='L'||b[3]!='F'||(b[4]!=1&&b[4]!=2)||b[5]!=1)return "";
  ByteBuffer data=ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
  boolean wide=b[4]==2;
  if(data.getShort(16)!=1||data.getShort(18)!=(wide?183:40))return "";
  int stride=wide?64:40;
  if(data.getShort(wide?58:46)!=stride)return "";
  int num=data.getShort(wide?60:48), table=data.getShort(wide?62:50);
  long offset=wide?data.getLong(40):data.getInt(32);
  if(num<2||num>8192||table<=0||table>=num||offset<0||offset>b.length-num*stride)return "";
  int idx=(int)offset+table*stride;
  long names=wide?data.getLong(idx+24):data.getInt(idx+16);
  long length=wide?data.getLong(idx+32):data.getInt(idx+20);
  if(data.getInt(idx+4)!=3||names<0||length<9||length>b.length||names>b.length-length)return "";
  for(int i=1;i<num;i++){
   int slot=(int)offset+i*stride;
   int off=data.getInt(slot);
   if(off<0||off>length-9||data.getInt(slot+4)!=1)continue;
   int loc=(int)names+off;
   if(b[loc]!='.'||b[loc+8]!=0||!".modinfo".equals(new String(b,loc,8,StandardCharsets.US_ASCII)))continue;
   long start=wide?data.getLong(slot+24):data.getInt(slot+16);
   long size=wide?data.getLong(slot+32):data.getInt(slot+20);
   if(size<=0||size>1048576||start<0||start>b.length-size)return "";
   for(int p=(int)start,j=p;j<start+size;j++){
    if(b[j]!=0)continue;
    if(j-p>=10&&j-p<=512){
     String item=new String(b,p,j-p,StandardCharsets.US_ASCII);
     if(item.startsWith("vermagic=")){
      String v=item.substring(9).split(" ",2)[0];
      return v.matches("[a-zA-Z0-9._+-]{1,100}")?v:"";
     }
    }
    p=j+1;
   }
  }
  return "";
 }
}
