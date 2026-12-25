package studio.varden.ota;

/**
 * Read-only observations, not a restore decision. An idle update engine and
 * the bootloader's choice for the next startup are independent observations.
 * A missing property or denied access must never be interpreted as "false".
 */
public final class BootReport {
    public interface Reader {
        String property(String key);
        String boot(String query);
        boolean successful(int slot);
    }
    public enum Scheme { VIRTUAL, PHYSICAL, AB_UNKNOWN, UNKNOWN, CONFLICT }
    public enum Merge { NONE, SNAPSHOTTED, MERGING, CANCELLED, UNKNOWN }
    public final Scheme scheme;
    public final Merge merge;
    public final int current, next;
    public final boolean confirmed, conflict;

    private static int slot(String value) {
        return "0".equals(value) ? 0 : "1".equals(value) ? 1 : -1;
    }

    public BootReport(Reader source) {
        String ab=source.property("ro.build.ab_update");
        String virtual=source.property("ro.virtual_ab.enabled");
        String suffix=source.property("ro.boot.slot_suffix");
        int system="_a".equals(suffix) ? 0 : "_b".equals(suffix) ? 1 : -1;
        boolean two="2".equals(source.boot("get-number-slots"));
        int running=two ? slot(source.boot("get-current-slot")) : -1;
        int planned=two ? slot(source.boot("get-active-boot-slot")) : -1;
        String status=two ? source.boot("get-snapshot-merge-status") : null;
        merge="none".equals(status) ? Merge.NONE :
                "snapshotted".equals(status) ? Merge.SNAPSHOTTED :
                "merging".equals(status) ? Merge.MERGING :
                "cancelled".equals(status) ? Merge.CANCELLED : Merge.UNKNOWN;
        boolean success=running>=0 && source.successful(running);
        int checked=two ? slot(source.boot("get-active-boot-slot")) : -1;
        boolean mismatch=(system>=0 && running>=0 && system!=running)
                || (planned>=0 && checked>=0 && checked!=planned)
                || ("false".equals(ab) && (two || "true".equals(virtual)))
                || ("false".equals(virtual) && (merge==Merge.MERGING || merge==Merge.SNAPSHOTTED));
        conflict=mismatch;
        current=mismatch ? -1 : running>=0 ? running : system;
        next=!mismatch && checked==planned ? planned : -1;
        confirmed=!mismatch && success;
        scheme=mismatch ? Scheme.CONFLICT : "true".equals(virtual) ? Scheme.VIRTUAL :
                !two && !"true".equals(ab) ? Scheme.UNKNOWN :
                "false".equals(virtual) ? Scheme.PHYSICAL : Scheme.AB_UNKNOWN;
    }

    /** Only for an already acknowledged reset. Does not imply a working backup. */
    public boolean stayingOnCurrentSlot() {
        return !conflict && confirmed && current>=0 && next==current && merge==Merge.NONE
                && (scheme==Scheme.PHYSICAL || scheme==Scheme.VIRTUAL);
    }
}
