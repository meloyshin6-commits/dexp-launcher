package studio.varden.tv;

import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.FutureTask;
import java.util.concurrent.Semaphore;

/** The hero, row, and prefetcher can all request the same image on cold start.
 * Share a single fetch and decode. The file remains the only long-term cache.
 */
final class PosterRequests {
 private final Semaphore slots=new Semaphore(2);
 private final ConcurrentHashMap<String,FutureTask<Boolean>> pending=new ConcurrentHashMap<>();

 FutureTask<Boolean> request(int generation,String url,Callable<Boolean> load){
  // A resume must never join a request cancelled by the preceding pause.
  final String key=generation+"\n"+url;
  FutureTask<Boolean> task=new FutureTask<Boolean>(()->{
   slots.acquire();
   try{return load.call();}finally{slots.release();}
  }){
   @Override protected void done(){pending.remove(key,this);}
  };
  FutureTask<Boolean> existing=pending.putIfAbsent(key,task);
  return existing==null?task:existing;
 }
}
