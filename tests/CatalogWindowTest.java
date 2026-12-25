package studio.varden.tv;

public final class CatalogWindowTest {
    static void expect(boolean value){if(!value)throw new AssertionError();}
    public static void main(String[] args){
        CatalogWindow cache=new CatalogWindow();
        expect(!cache.reuse(10,true));
        int interrupted=cache.start();
        cache.pause();
        cache.publish(interrupted,20);
        expect(!cache.reuse(30,true));
        int complete=cache.start();
        cache.publish(complete,100);
        cache.pause();
        expect(cache.reuse(101,true));
        expect(!cache.reuse(101,false));
        expect(!cache.reuse(99,true));
        expect(cache.reuse(100+CatalogWindow.MAX_AGE_MS-1,true));
        expect(!cache.reuse(100+CatalogWindow.MAX_AGE_MS,true));
        int old=cache.start();
        cache.invalidate();
        cache.publish(old,150);
        expect(!cache.reuse(151,true));
        int fresh=cache.start();
        cache.publish(fresh,200);
        expect(cache.reuse(210,true));
        cache.invalidate();
        expect(!cache.reuse(211,true));
        System.out.println("PASS short return, expiry, missing watcher, interrupted scan and package changes");
    }
}
