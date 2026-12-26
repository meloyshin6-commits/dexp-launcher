"""Offline, read-only survey of one TX68 ZIP. Never boot or repack the image."""
import argparse
from hashlib import sha256
import json
import re
from mmap import mmap, ACCESS_READ
from pathlib import Path
from struct import unpack_from, error as StructError
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED, BadZipFile

import board_dtb as dt
import sunxi_layout
from h618_boot_paths import choices, embedded
from review_dz432 import PHYSICAL_TARGET, DATA_MIN, primary_gpt, check_layout, check_trees

LIMIT = 6 << 30
MAX_ARCHIVE = 1350000000
MAX_HITS = 256


def positions(data, flag):
    cursor = 0
    for _ in range(MAX_HITS):
        start = data.find(flag, cursor)
        if start < 0:
            return
        yield start
        cursor = start + len(flag)
    dt.require(data.find(flag, cursor) == -1, "Excessive signature count")


def sdk_hints(data):
    # Only allow-listed numeric labels. A raw string alone cannot identify the running OS.
    labels = {}
    for prop in ("ro.system.build.version.sdk", "ro.build.version.sdk",
                 "ro.system.build.version.release", "ro.build.version.release"):
        key = (prop + "=").encode("ascii")
        values = set()
        for pos in positions(data, key):
            if pos and data[pos-1] not in (0, 10, 13):
                continue
            start = pos + len(key)
            value = re.match(rb"([0-9]{1,3}(?:[.][0-9]{1,2})?)[\x00\r\n]", data[start:start+10])
            if value:
                values.add(value.group(1).decode("ascii"))
        if values:
            labels[prop] = sorted(values)
    return labels


def scenario(data, report, pin):
    from simulate_dz432 import merge, differences
    dt.require(report["image_sha256"] == pin["image"]["sha256"]
               and len(data) == pin["image"]["bytes"], "Unexpected 6521 IMG")
    def pick(key, overlay):
        matches = [t for t in report["trees"] if t["sha256"] == pin[key] and t["overlay"] == overlay]
        dt.require(matches, "Pinned tree not found")
        offset = matches[0]["offset"]
        size = unpack_from(">I", data, offset + 4)[0]
        blob = data[offset:offset + size]
        dt.require(sha256(blob).hexdigest() == pin[key], "Incorrect reference")
        return blob
    base = pick("tree", False)
    patch = pick("overlay", True)
    before = dt.describe(base)
    after = merge(base, patch)
    return {"reference_conditions": choices(dt.nodes(base)),
            "selection": "pinned experiment only", "bootloader_selection_known": False,
            "changes": differences(before, after), "after_sha256": after["sha256"],
            "pmic": after["pmic"], "cpu_supplies": after["cpu_supplies"],
            "controllers": after.get("controllers", {}), "signals": after.get("signals", {}),
            "usb_ready": False, "device_tested": False}


def survey(data):
    # A magic may also occur in code or free space. Validate complete objects
    # and keep file offsets. Do not assume which copy the bootloader will use.
    result = {"target": PHYSICAL_TARGET["pcb"], "board_revision": "unverified",
              "device_tested": False, "usb_ready": False, "installation_allowed": False,
              "image_bytes": len(data), "image_sha256": sha256(data).hexdigest(),
              "scope": "embedded uncompressed FDT, primary GPT and Sunxi layout candidates only",
              "trees": [], "tables": [], "issues": [], "overlays_applied": False}
    examined = 0
    bases, overlays = [], []
    for start in positions(data, dt.FDT):
        if start + 40 > len(data):
            continue
        length = unpack_from(">I", data, start + 4)[0]
        if not 40 <= length <= min(dt.MAX_DTB, len(data) - start):
            continue
        examined += length
        dt.require(examined <= 128 << 20, "Excessive DT data")
        try:
            desc = dt.describe(data[start:start + length])
        except (ValueError, StructError):
            continue
        dt.require(len(result["trees"]) < 32, "Too many DT candidates")
        (overlays if desc["overlay"] else bases).append(desc)
        entry = {key: desc[key] for key in ("sha256", "overlay", "pmic", "same_dt_strings_only")}
        entry["offset"] = start
        entry["storage_usb"] = {path.rsplit("/", 1)[-1]: properties["status"]
                                for path, properties in desc.get("controllers", {}).items()}
        result["trees"].append(entry)
    issues = result["issues"]
    check_trees({"base": bases, "overlays": overlays}, issues)
    if not bases:
        issues.append("No validated base tree visible. Packing or compression may hide it")
    for position in positions(data, b"EFI PART"):
        start = position - 512
        if start < 0:
            continue
        try:
            table = primary_gpt(data[start:start + (4 << 20)])
        except (ValueError, StructError):
            continue
        dt.require(len(result["tables"]) < 8, "Too many GPT candidates")
        table["offset"] = start
        result["tables"].append(table)
        check_layout(table["bytes_by_name"], "GPT", issues)
        if table["declared_disk_bytes"] < DATA_MIN:
            issues.append("Declared disk smaller than observed /data. Check final layout")
    if not result["tables"]:
        issues.append("No validated primary GPT visible. Final layout unknown")
    result["sunxi_layout"] = sunxi_layout.inspect(data, positions, result["tables"])
    if result["sunxi_layout"]["package"]["status"] != "parsed":
        issues.append("Installer table not verified. MBR signatures alone do not identify selected items")
    if len(result["sunxi_layout"]["layouts"]) > 1:
        issues.append("Sunxi MBR candidates disagree. Installer layout unknown")
    result["android_headers"] = embedded(data, positions)
    result["issues"] = list(dict.fromkeys(issues))
    result["analysis"] = "review_required" if bases else "inconclusive"
    return result


def review(archive, pin=None):
    dt.require(archive.is_file() and not archive.is_symlink()
               and 0 < archive.stat().st_size <= MAX_ARCHIVE, "Invalid archive size or type")
    with ZipFile(archive) as z, TemporaryDirectory() as folder:
        matches = [m for m in z.infolist() if m.filename.lower().endswith(".img")]
        dt.require(len(matches) == 1, "Expected one IMG file in the ZIP")
        entry = matches[0]
        dt.require(0 < entry.file_size <= LIMIT and not entry.flag_bits & 1
                   and entry.compress_type in (ZIP_STORED, ZIP_DEFLATED), "Unsupported IMG member")
        # No archive-controlled paths, other files, mount, external extractor or execution.
        with (Path(folder) / "sample.img").open("w+b") as out:
            with z.open(entry) as stream:
                for buf in iter(lambda: stream.read(2 << 20), b""):
                    dt.require(out.tell() + len(buf) <= entry.file_size, "Oversized image")
                    out.write(buf)
            dt.require(out.tell() == entry.file_size, "Incomplete image")
            out.flush()
            with mmap(out.fileno(), 0, access=ACCESS_READ) as data:
                result = survey(data)
                result["unverified_android_labels"] = sdk_hints(data)
                if pin is not None:
                    result["scenario"] = scenario(data, result, pin)
                return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archive", type=Path)
    source.add_argument("--public-6521", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        path = args.archive
        pin = None
        if args.public_6521:
            from fetch_tx68 import fetch
            path = Path(tmp) / "input.zip"
            try:
                actual = fetch(path)
                print(json.dumps({"archive": actual}), flush=True)
                pin = json.loads((Path(__file__).resolve().parents[1] /
                                  "firmware/tx68-6521-reference.json").read_text())
                dt.require(actual == pin["archive"], "Archive changed since reference survey")
            except ValueError as error:
                print(str(error))
                return 2
        try:
            result = review(path, pin)
        except (BadZipFile, RuntimeError, OSError, ValueError, StructError) as exc:
            print("No usable IMG survey:", type(exc).__name__)
            return 2
        if pin is not None:
            print(json.dumps({"android_headers": result["android_headers"]}), flush=True)
            print(json.dumps({"scenario": result.pop("scenario"),
                              "unverified_android_labels": result["unverified_android_labels"]},
                             ensure_ascii=True, separators=(",", ":")))
        # No raw strings from archive as runner directives.
        print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
        return 0 if result["analysis"] == "review_required" else 2


if __name__ == "__main__":
    raise SystemExit(main())
