import studio.varden.ota.PendingUpdate;
import studio.varden.ota.PendingUpdate.Status;
import studio.varden.ota.PendingUpdate.Result;

public final class PendingUpdateTest {
    static class Fake implements PendingUpdate.Engine {
        Status[] samples;
        int reads, resets;
        boolean lostReply;
        Fake(Status... samples) { this.samples=samples; }
        public Status read() {
            if (reads >= samples.length) throw new AssertionError("Extra read");
            Status next=samples[reads++];
            if (next == null) throw new SecurityException();
            return next;
        }
        public void resetPending() {
            resets++;
            if (lostReply) throw new IllegalStateException();
        }
    }
    static void check(boolean b) { if (!b) throw new AssertionError(); }
    public static void main(String[] args) {
        int count=0;
        for (Status before:Status.values()) for (Status recheck:Status.values())
            for (Status after:Status.values()) for (boolean yes:new boolean[]{true,false})
                for (boolean visible:new boolean[]{true,false}) {
                    Fake f=new Fake(before,recheck,after);
                    PendingUpdate session=new PendingUpdate(f);
                    boolean send=yes && visible && before==Status.PENDING_REBOOT
                            && recheck==Status.PENDING_REBOOT;
                    Result expected=!send ? Result.NOT_SENT :
                            (after==Status.IDLE?Result.IDLE_REPORTED:Result.UNCONFIRMED);
                    check(session.cancel(yes,()->visible)==expected);
                    check(session.cancel(true,()->true)==Result.NOT_SENT);
                    check(f.resets==(send?1:0));
                    count++;
                }
        Status p=Status.PENDING_REBOOT;
        Fake left=new Fake(p,p);
        check(new PendingUpdate(left).cancel(true,()->left.reads<2)==Result.NOT_SENT);
        check(left.resets==0);
        Fake denied=new Fake(p,null);
        check(new PendingUpdate(denied).cancel(true,()->true)==Result.NOT_SENT);
        check(denied.resets==0);
        Fake missing=new Fake(p,p,null);
        check(new PendingUpdate(missing).cancel(true,()->true)==Result.UNCONFIRMED);
        check(missing.resets==1);
        Fake failed=new Fake(p,p); failed.lostReply=true;
        check(new PendingUpdate(failed).cancel(true,()->true)==Result.UNCONFIRMED);
        check(failed.resets==1);
        check(new PendingUpdate(null).status==Status.UNAVAILABLE);
        System.out.println("PASS "+count+" pending OTA combinations, duplicate input, background, service failures");
    }
}
