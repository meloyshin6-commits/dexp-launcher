package studio.varden.tv;

import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/** No network traffic. Simulate blocking and broken disconnect implementations. */
public final class ActiveDownloadsTest {
    static final class Connection extends HttpURLConnection {
        final AtomicInteger closes=new AtomicInteger();
        final CountDownLatch started=new CountDownLatch(1);
        final CountDownLatch release=new CountDownLatch(1);
        boolean broken,blocking;
        Connection() throws Exception {super(new URL("https://example.invalid/art"));}
        public void connect(){throw new AssertionError("network");}
        public boolean usingProxy(){return false;}
        public void disconnect(){
            closes.incrementAndGet();
            started.countDown();
            if(broken)throw new IllegalStateException("test disconnect failure");
            if(blocking)try{
                if(!release.await(3,TimeUnit.SECONDS))throw new AssertionError("UI blocked");
            }catch(InterruptedException e){throw new AssertionError(e);}
        }
    }
    static void check(boolean ok){if(!ok)throw new AssertionError();}
    public static void main(String[] args)throws Exception{
        ActiveDownloads d=new ActiveDownloads();
        Connection a=new Connection(),b=new Connection(),c=new Connection();
        a.blocking=true;b.broken=true;
        check(!d.register(d.generation(),a));
        check(d.setActive(true)==null);
        int first=d.generation();
        check(d.register(first,a)&&d.register(first,b)&&d.register(first,c));
        d.finish(c);check(c.closes.get()==1);
        Runnable stop=d.setActive(false);
        check(stop!=null && a.closes.get()==0 && b.closes.get()==0);
        check(d.setActive(false)==null && !d.current(first));
        Thread closer=new Thread(stop);
        closer.start();
        check(a.started.await(1,TimeUnit.SECONDS));
        d.setActive(true);
        int second=d.generation();
        Connection fresh=new Connection();
        check(second!=first && !d.register(first,fresh) && d.register(second,fresh));
        d.finish(a);d.finish(b);
        a.release.countDown();closer.join(2000);
        check(!closer.isAlive()&&a.closes.get()==1&&b.closes.get()==1);
        check(d.current(second) && fresh.closes.get()==0);
        d.finish(fresh);check(fresh.closes.get()==1);
        check(d.setActive(false)==null);
        for(int i=0;i<100;i++){
            d.setActive(true);
            Connection same=new Connection();
            check(d.register(d.generation(),same));
            Thread done=new Thread(()->d.finish(same));done.start();
            Runnable paused=d.setActive(false);
            if(paused!=null)paused.run();
            done.join();
            check(same.closes.get()==1);
        }
        System.out.println("PASS background disconnect, immediate resume, denial and 100 pause/finish races");
    }
}
