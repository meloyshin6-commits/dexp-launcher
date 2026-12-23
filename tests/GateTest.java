import studio.varden.ota.RollbackGate;
import studio.varden.ota.RollbackGate.Check;
import java.util.EnumSet;
public class GateTest {
 public static void main(String[] args){
  int tested=0;
  if(RollbackGate.canStage(0,1,null))throw new AssertionError();
  for(int mask=0;mask<4096;mask++){
   EnumSet<Check> checks=EnumSet.noneOf(Check.class);
   for(Check c:Check.values())if((mask&(1<<c.ordinal()))!=0)checks.add(c);
   for(int a=-1;a<=2;a++)for(int b=-1;b<=2;b++){
    boolean expected=mask==4095&&((a==0&&b==1)||(a==1&&b==0));
    if(expected!=RollbackGate.canStage(a,b,checks))throw new AssertionError();
    tested++;
   }
  }
  System.out.println(tested+" combinations plus null input passed");
 }
}
