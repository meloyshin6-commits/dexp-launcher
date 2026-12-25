package studio.varden.setup;

import android.os.UpdateEngine;
import android.os.UpdateEngineCallback;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import studio.varden.ota.PendingUpdate;
import studio.varden.ota.PendingUpdate.Status;

/** Android 12 system SDK. Called only on the wizard's worker, never a WebView. */
final class SystemUpdatePort implements PendingUpdate.Engine {
    private final UpdateEngine service = new UpdateEngine();

    @Override public Status read() {
        CountDownLatch ready = new CountDownLatch(1);
        AtomicReference<Status> current = new AtomicReference<>(Status.UNAVAILABLE);
        UpdateEngineCallback callback = new UpdateEngineCallback() {
            @Override public void onStatusUpdate(int state, float fraction) {
                switch (state) {
                    case UpdateEngine.UpdateStatusConstants.IDLE:
                        current.set(Status.IDLE);
                        break;
                    case UpdateEngine.UpdateStatusConstants.UPDATED_NEED_REBOOT:
                        current.set(Status.PENDING_REBOOT);
                        break;
                    case UpdateEngine.UpdateStatusConstants.DISABLED:
                        current.set(Status.UNAVAILABLE);
                        break;
                    default:
                        current.set(Status.BUSY);
                }
                ready.countDown();
            }
            @Override public void onPayloadApplicationComplete(int code) {
                // A payload result alone says nothing about the next boot.
            }
        };
        // A new binding obtains the current state, not a cached broadcast.
        if (!service.bind(callback)) return Status.UNAVAILABLE;
        try {
            return ready.await(4, TimeUnit.SECONDS) ? current.get() : Status.UNAVAILABLE;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Status.UNAVAILABLE;
        } finally {
            service.unbind();
        }
    }

    @Override public void resetPending() { service.resetStatus(); }
}
