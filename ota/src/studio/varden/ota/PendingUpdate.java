package studio.varden.ota;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.BooleanSupplier;

/**
 * One foreground review of a system OTA. Invoked off the UI thread.
 * This can only withdraw a pending handoff, never select an older installed OS.
 */
public final class PendingUpdate {
    public enum Status { IDLE, PENDING_REBOOT, BUSY, UNAVAILABLE }
    public enum Result { IDLE_REPORTED, NOT_SENT, UNCONFIRMED }

    public interface Engine {
        Status read();
        void resetPending();
    }

    private final Engine engine;
    private final AtomicBoolean consumed = new AtomicBoolean();
    public final Status status;

    public PendingUpdate(Engine engine) {
        this.engine = engine;
        status = read();
    }

    private Status read() {
        try {
            Status current = engine == null ? null : engine.read();
            if (current != null) return current;
        } catch (RuntimeException | LinkageError unavailable) {
            // No permission, inaccessible system service or unsupported API.
        }
        return Status.UNAVAILABLE;
    }

    /** The caller supplies a fresh native confirmation, never an Intent extra. */
    public Result cancel(boolean confirmed, BooleanSupplier foreground) {
        if (!consumed.compareAndSet(false, true) || !confirmed
                || status != Status.PENDING_REBOOT || foreground == null
                || !foreground.getAsBoolean() || read() != Status.PENDING_REBOOT
                || !foreground.getAsBoolean()) return Result.NOT_SENT;
        try {
            engine.resetPending();
        } catch (RuntimeException | LinkageError error) {
            // The remote service might have committed before losing the response.
            return Result.UNCONFIRMED;
        }
        return read() == Status.IDLE ? Result.IDLE_REPORTED : Result.UNCONFIRMED;
    }
}
