"""Model one explicit B4 device-tree scenario on copies, without booting or flashing."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from board_dtb import MAX_DTB, MAX_REGION, describe, require, tree_members, vendor_region
from review_dz432 import PHYSICAL_TARGET, check_trees, read_file, review


def select(region, index, role):
    members = tree_members(region)
    if index is None:
        require(len(members) == 1, f"Multiple {role} entries, specify --{role}-index")
        index = 0
    require(0 <= index < len(members), f"Invalid {role} index")
    blob, meta = members[index]
    info = describe(blob)
    require(info["overlay"] == (role == "overlay"), f"Expected {role} tree")
    info.update(index=index, entries=len(members), **meta)
    return blob, info


def merge(base, overlay):
    """Use the host's libfdt for fixups. Never execute a utility from the firmware."""
    tool = shutil.which("fdtoverlay")
    require(tool, "Install device-tree-compiler with fdtoverlay to model an overlay")
    with tempfile.TemporaryDirectory(prefix="dz432-") as work:
        tmp = Path(work)
        (tmp / "base.dtb").write_bytes(base)
        (tmp / "change.dtbo").write_bytes(overlay)
        try:
            result = subprocess.run(
                [str(Path(tool).resolve()), "-i", "base.dtb", "-o", "merged.dtb", "change.dtbo"],
                cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError("Could not run fdtoverlay to completion") from exc
        require(result.returncode == 0, "fdtoverlay could not resolve this base and overlay")
        combined = describe(read_file(tmp / "merged.dtb", MAX_DTB))
        require(not combined["overlay"], "Unexpected overlay in result")
        return combined


def differences(before, after):
    """Compare only recognized properties. No dump of /chosen, serials or command lines."""
    changes = {}
    for group in ("power_nodes", "cpu_supplies", "controllers", "signals", "fd650"):
        old, new = before.get(group, {}), after.get(group, {})
        changed = {}
        for key in sorted(old.keys() | new.keys()):
            if key not in old or key not in new or old[key] != new[key]:
                changed[key] = {label: values[key] for label, values in
                                (("before", old), ("after", new)) if key in values}
        if changed:
            changes[group] = changed
    return changes


def simulate(*, dtb=None, vendor_boot=None, dtbo=None, base_index=None, overlay_index=None,
             gpt=None, fex=None):
    require((dtb is None) != (vendor_boot is None), "Choose DTB or vendor_boot")
    require(dtbo is not None or overlay_index is None, "Overlay index requires DTBO")
    if vendor_boot is not None:
        require(vendor_boot.is_file() and not vendor_boot.is_symlink(), "Expected regular vendor_boot")
        with vendor_boot.open("rb") as stream:
            region = vendor_region(stream)
    else:
        region = read_file(dtb, MAX_REGION)
    base, before = select(region, base_index, "base")
    overlay = after = None
    if dtbo is not None:
        patch, overlay = select(read_file(dtbo, MAX_REGION), overlay_index, "overlay")
        after = merge(base, patch)

    issues = []
    active = after or before
    # Keep foreign origin visible even when the merged FDT acquires a new digest.
    if before.get("reference") and not active.get("reference"):
        issues.append("Known TX68 reference DTB before overlay. No verified DZ-432 provenance")
    check_trees({"base": [active]}, issues)
    unknown = ["bootloader_selection_and_fixups", "dram_initialization", "board_wiring",
               "hardware_video_playback", "verified_boot", "independent_restore"]
    if not active["power_nodes"]:
        unknown.append("power_controller")
    if not active["cpu_supplies"] or not all(active["cpu_supplies"].values()):
        unknown.append("cpu_regulator")
    for address, label in (("4022000", "eMMC"), ("4021000", "SDIO")):
        matches = [info["status"] for path, info in active["controllers"].items()
                   if path.endswith("/sdmmc@" + address)]
        if len(matches) != 1 or matches[0] == ["unspecified"]:
            unknown.append(label)
        elif matches[0] not in (["ok"], ["okay"]):
            if not (label == "eMMC" and matches[0] == ["disabled"]):
                issues.append(label + " is not enabled in the selected tree")
    storage = {}
    if gpt is not None or fex is not None:
        layout = review(gpt=gpt, fex=fex)
        issues.extend(layout["issues"])
        storage = {k: layout[k] for k in ("gpt", "layout") if k in layout}
    if gpt is None:
        unknown.append("disk_geometry")
    return {"physical_target": PHYSICAL_TARGET, "before": before, "overlay": overlay,
            "after": after, "changes": differences(before, after) if after else {},
            "storage": storage, "issues": issues, "unverified": unknown,
            "result": "review_required" if issues else "inconclusive",
            "overlays_applied": after is not None, "board_revision": "unverified",
            "device_tested": False, "usb_ready": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--dtb", type=Path)
    source.add_argument("--vendor-boot", type=Path)
    for name in ("dtbo", "gpt", "fex"):
        parser.add_argument("--" + name, type=Path)
    for name in ("base", "overlay"):
        parser.add_argument("--" + name + "-index", type=int, help="Zero-based member index")
    try:
        result = simulate(**vars(parser.parse_args()))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 2 if result["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
