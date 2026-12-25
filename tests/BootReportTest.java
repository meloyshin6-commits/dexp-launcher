import studio.varden.ota.BootReport;

public final class BootReportTest {
    static class Device implements BootReport.Reader {
        String ab="true", virtual="true", suffix="_a";
        String count="2", current="0", active="0", recheck="0", merge="none";
        boolean success=true;
        int reads;
        public String property(String key) {
            switch(key) {
                case "ro.build.ab_update": return ab;
                case "ro.virtual_ab.enabled": return virtual;
                case "ro.boot.slot_suffix": return suffix;
                default: throw new AssertionError(key);
            }
        }
        public String boot(String query) {
            switch(query) {
                case "get-number-slots": return count;
                case "get-current-slot": return current;
                case "get-active-boot-slot": return reads++==0?active:recheck;
                case "get-snapshot-merge-status": return merge;
                default: throw new AssertionError(query);
            }
        }
        public boolean successful(int slot) {
            if(!Integer.toString(slot).equals(current))throw new AssertionError();
            return success;
        }
    }
    static void check(boolean b){if(!b)throw new AssertionError();}
    public static void main(String[] args){
        int cases=0;
        for(String v:new String[]{"true","false",null})
         for(String slot:new String[]{"0","1"})
          for(String next:new String[]{"0","1",null,"3"})
           for(String status:new String[]{"none","snapshotted","merging","cancelled","unknown",null})
            for(boolean ok:new boolean[]{true,false}){
                Device d=new Device();
                d.virtual=v;d.current=slot;d.suffix=slot.equals("0")?"_a":"_b";
                d.active=d.recheck=next;d.merge=status;d.success=ok;
                BootReport r=new BootReport(d);
                check(r.stayingOnCurrentSlot()==(ok&&slot.equals(next)&&v!=null&&"none".equals(status)));
                cases++;
            }
        Device absent=new Device();
        absent.count=null;absent.virtual=null;
        BootReport unknown=new BootReport(absent);
        check(unknown.current==0&&unknown.next<0&&unknown.scheme==BootReport.Scheme.AB_UNKNOWN
                &&!unknown.stayingOnCurrentSlot()&&absent.reads==0);
        Device race=new Device();race.recheck="1";
        check(new BootReport(race).conflict);
        Device different=new Device();different.suffix="_b";
        check(new BootReport(different).conflict);
        Device noAB=new Device();noAB.ab="false";
        check(new BootReport(noAB).conflict);
        Device missing=new Device();missing.current=null;
        check(!new BootReport(missing).stayingOnCurrentSlot());
        Device interrupted=new Device();interrupted.recheck=null;
        check(!new BootReport(interrupted).stayingOnCurrentSlot());
        System.out.println("PASS "+cases+" boot status combinations, missing data and changed next boot");
    }
}
