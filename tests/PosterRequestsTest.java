package studio.varden.tv;

import java.io.IOException;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class PosterRequestsTest {
 static void check(boolean ok){if(!ok)throw new AssertionError();}
 public static void main(String[] args)throws Exception{
  PosterRequests queue=new PosterRequests();
  AtomicInteger hits=new AtomicInteger();
  Callable<Boolean> load=()->{hits.incrementAndGet();return true;};
  FutureTask<Boolean> hero=queue.request(42,"a",load);
  FutureTask<Boolean> card=queue.request(42,"a",load);
  FutureTask<Boolean> background=queue.request(42,"a",load);
  check(hero==card&&card==background&&queue.request(43,"a",load)!=hero);
  ExecutorService pool=Executors.newFixedThreadPool(3);
  try{
   for(FutureTask<?> job:new FutureTask<?>[]{hero,card,background})pool.execute(job);
   check(hero.get(4,TimeUnit.SECONDS)&&card.get()&&background.get()&&hits.get()==1);
   // A bad download must not poison future attempts or occupy a slot.
   FutureTask<Boolean> bad=queue.request(42,"b",()->{throw new IOException();});
   bad.run();
   try{bad.get();throw new AssertionError();}catch(ExecutionException e){check(e.getCause() instanceof IOException);}
   FutureTask<Boolean> retry=queue.request(42,"b",load);
   retry.run();check(retry.get()&&hits.get()==2);
   CountDownLatch started=new CountDownLatch(2),release=new CountDownLatch(1);
   Callable<Boolean> busy=()->{started.countDown();return release.await(5,TimeUnit.SECONDS);};
   FutureTask<Boolean> first=queue.request(1,"x",busy),second=queue.request(1,"y",busy);
   pool.execute(first);pool.execute(second);
   check(started.await(4,TimeUnit.SECONDS));
   FutureTask<Boolean> third=queue.request(1,"z",load);
   pool.execute(third);
   try{third.get(150,TimeUnit.MILLISECONDS);throw new AssertionError();}catch(TimeoutException expected){}
   release.countDown();
   check(first.get()&&second.get()&&third.get(4,TimeUnit.SECONDS)&&hits.get()==3);
  }finally{pool.shutdownNow();}
  System.out.println("PASS poster sharing, foreground generations, failure retry, two concurrent images");
 }
}
