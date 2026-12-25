package studio.varden.tv;

import java.net.HttpURLConnection;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

/** Connections belong to the foreground Home session that opened them.
 * A pause takes ownership of those connections under the same lock as
 * registration. A delayed disconnect must never touch a resumed session. */
final class ActiveDownloads {
    private final Set<HttpURLConnection> open=
            Collections.newSetFromMap(new IdentityHashMap<HttpURLConnection,Boolean>());
    private volatile int generation;
    private volatile boolean active;

    int generation(){return generation;}
    boolean current(int ticket){
        return active && generation==ticket && !Thread.currentThread().isInterrupted();
    }

    synchronized Runnable setActive(boolean on){
        if(on==active)return null;
        if(!on)active=false;
        generation++;
        if(on)active=true;
        if(open.isEmpty())return null;
        HttpURLConnection[] previous=open.toArray(new HttpURLConnection[open.size()]);
        open.clear();
        // disconnect() may block the caller until the transport releases a
        // lock. The caller dispatches this task outside the UI and feed pools.
        return ()->{for(HttpURLConnection connection:previous)disconnect(connection);};
    }
    synchronized boolean register(int ticket,HttpURLConnection connection){
        return current(ticket) && open.add(connection);
    }
    void finish(HttpURLConnection connection){
        synchronized(this){if(!open.remove(connection))return;}
        disconnect(connection);
    }
    private static void disconnect(HttpURLConnection connection){
        try{connection.disconnect();}catch(RuntimeException ignored){}
    }
}
