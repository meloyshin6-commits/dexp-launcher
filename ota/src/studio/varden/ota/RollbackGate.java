package studio.varden.ota;
import java.util.Set;
import java.util.EnumSet;

/** Preflight for a future system OTA client. No partition writes or slot switches.
 * Each check requires positive evidence for the current device and package.
 * Only use a fresh, trusted snapshot, never an update archive's declarations alone. */
public final class RollbackGate {
 private RollbackGate(){}
 public enum Check {
  AUTHORIZED_OTA, EXACT_HARDWARE, CURRENT_BUILD_SUPPORTED,
  BOOT_CONTROL_AVAILABLE, CURRENT_SLOT_SUCCESSFUL, RETRY_AND_FALLBACK_TESTED,
  SNAPSHOT_STATE_SAFE, PREVIOUS_BUILD_STILL_ALLOWED,
  USERDATA_BACKWARD_COMPATIBLE, NO_SHARED_BOOT_COMPONENT_CHANGES,
  RECOVERY_IMAGE_VERIFIED, RESTORE_PATH_TESTED
 }
 public static EnumSet<Check> missing(Set<Check> confirmed){
  EnumSet<Check> needs=EnumSet.allOf(Check.class);
  if(confirmed!=null)needs.removeAll(confirmed);
  return needs;
 }
 public static boolean canStage(int current,int target,Set<Check> confirmed){
  return (current==0||current==1)&&target==1-current&&missing(confirmed).isEmpty();
 }
}
