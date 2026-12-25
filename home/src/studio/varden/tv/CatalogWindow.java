package studio.varden.tv;

/** Main-thread state. Only a completely published package scan starts the
 * reuse interval. A package broadcast also invalidates an in-flight result. */
final class CatalogWindow {
    static final long MAX_AGE_MS=120000;
    private long published=-1;
    private volatile int generation;

    int start(){return ++generation;}
    boolean current(int id){return generation==id;}
    void pause(){generation++;}
    void invalidate(){published=-1;pause();}
    void publish(int id,long now){if(current(id))published=now;}
    boolean reuse(long now,boolean watching){
        return watching && published>=0 && now>=published && now-published<MAX_AGE_MS;
    }
}
