"""Compare copied build properties and driver metadata to one DZ-432. No loading."""
from hashlib import sha256
import re
from struct import iter_unpack, unpack_from

from review_dz432 import PHYSICAL_TARGET

KERNEL = "5.4.125+"
# SHA-256 of the two distinct ASCII strings from Diagnostics 1.1, 23 Dec 2026.
# These compare firmware labels. They are not hashes of any system images.
BUILD_FP = "aa82aa5c2bcb78684d4a11a3c6f0cd61aa36c529f8f9c55705b491edd883eb68"
VENDOR_FP = "88666692316754e3ddf1890115d42ecdd2827c48c777a66499a559d897f7839e"
SYSTEM_PROPS = {
    "ro.build.display.id": PHYSICAL_TARGET["stock_build"],
    "ro.build.version.incremental": "20261013.111725",
    "ro.build.version.release": "12",
    "ro.build.version.security_patch": "2022-02-05",
}
FP_PARTS = ("ro.product.brand", "ro.product.name", "ro.product.device",
            "ro.build.version.release", "ro.build.id", "ro.build.version.incremental",
            "ro.build.type", "ro.build.tags")
SDIO_MODULES = {"aic8800_bsp": "544A:0146", "aic8800_fdrv": "5449:0145"}


def compare_props(path, data):
    """Only compare keys in their own file. Do not expose values from the input."""
    folder = path.rpartition("/")[0].lower()
    scope = "loose" if not folder else "vendor" if folder.endswith("vendor") else "system"
    allowed = set(SYSTEM_PROPS) | set(FP_PARTS) | {"ro.build.fingerprint", "ro.vendor.build.fingerprint"}
    values, duplicates = {}, set()
    for line in data.decode("utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or key not in allowed:
            continue
        if key in values and values[key] != value.strip():
            duplicates.add(key)
        values[key] = value.strip()

    def check(key, expected, digest=False):
        if key in duplicates:
            return "conflict"
        if not values.get(key):
            return "unavailable"
        actual = values[key]
        if digest:
            actual = sha256(actual.encode()).hexdigest()
        return "match" if actual == expected else "different"

    comparisons = {}
    source = "unavailable"
    if scope != "vendor":
        comparisons.update({k: check(k, v) for k, v in SYSTEM_PROPS.items()})
        # Build.FINGERPRINT uses ro.build.fingerprint or constructs it. Never
        # substitute ro.system.build.fingerprint, whose value we did not record.
        key = "ro.build.fingerprint"
        if values.get(key):
            source = "explicit"
        elif all(values.get(k) and k not in duplicates for k in FP_PARTS) and key not in duplicates:
            values[key] = "{}/{}/{}:{}/{}/{}:{}/{}".format(*(values[k] for k in FP_PARTS))
            source = "derived_from_same_file"
        comparisons["build_fingerprint"] = check(key, BUILD_FP, True)
    if scope != "system":
        comparisons["vendor_fingerprint"] = check("ro.vendor.build.fingerprint", VENDOR_FP, True)
    return {"scope": scope, "comparisons": comparisons, "build_fingerprint_source": source}


def property_pair(files):
    """No mixing of separate devices, backup files or alternative partition roots."""
    if not files:
        return "unavailable"
    if len(files) == 1 or "build.prop" in files:
        return "incomplete"
    for left, right in (("SYSTEM", "VENDOR"), ("system", "vendor")):
        system = left + "/build.prop"
        for vendor in (right + "/build.prop", left + "/vendor/build.prop"):
            if set(files) != {system, vendor}:
                continue
            checks = {**files[system]["comparisons"], **files[vendor]["comparisons"]}
            if any(value in ("conflict", "different") for value in checks.values()):
                return "different_or_conflicting"
            return "labels_match" if all(v == "match" for v in checks.values()) else "incomplete"
    return "ambiguous_roots"


def _elf(data, is_module):
    # Only ELF32/64 little-endian ARM with ordinary section indices. No ELF
    # relocations, executable code, imports or addresses are evaluated.
    if len(data) < 16 or data[:4] != b"\x7fELF" or data[4] not in (1, 2) or data[5:7] != b"\x01\x01":
        raise ValueError("unsupported ELF")
    wide = data[4] == 2
    header, stride = (64, 64) if wide else (52, 40)
    if len(data) < header:
        raise ValueError("short header")
    kind, machine, version = unpack_from("<HHI", data, 16)
    if kind != (1 if is_module else 3) or machine != (183 if wide else 40) or version != 1:
        raise ValueError("unexpected ELF type or machine")
    if unpack_from("<H", data, 52 if wide else 40)[0] != header:
        raise ValueError("bad size")
    if not is_module:
        return wide, None, None
    offset, = unpack_from("<Q" if wide else "<I", data, 40 if wide else 32)
    size, count, index = unpack_from("<HHH", data, 58 if wide else 46)
    if not (size == stride and 0 < index < count <= 8192 and header <= offset
            and offset + size * count <= len(data)):
        raise ValueError("invalid section table")

    def section(i, required_type):
        start = offset + i * stride
        section_type, = unpack_from("<I", data, start + 4)
        pos, length = unpack_from("<QQ" if wide else "<II", data, start + (24 if wide else 16))
        if section_type != required_type or pos < header or not 0 < length <= (1 << 20) or pos + length > len(data):
            raise ValueError("invalid section")
        return data[pos:pos+length]

    names = section(index, 3)
    found = None
    versions = None
    for i in range(1, count):
        name, = unpack_from("<I", data, offset + i * stride)
        if name >= len(names):
            raise ValueError("invalid name")
        if names.startswith(b".modinfo\0", name):
            if found is not None:
                raise ValueError("multiple module metadata sections")
            found = section(i, 1)
        if wide and names.startswith(b"__versions\0", name):
            if versions is not None:
                raise ValueError("multiple module version sections")
            versions = section(i, 1)
    if not found or not found.endswith(b"\0"):
        raise ValueError("missing module metadata")
    return wide, found, versions


def symbol_crcs(data):
    # Linux 5.4, AArch64, basic modversion_info (unsigned long + char[56]).
    # Do not interpret other layouts or guess from strings in the executable.
    if not data or len(data) % 64:
        raise ValueError("invalid symbol version section")
    table = {}
    for crc, field in iter_unpack("<Q56s", data):
        name, end, _ = field.partition(b"\0")
        if (not end or not re.fullmatch(rb"[A-Za-z0-9_.]+", name)
                or name in table or crc > 0xffffffff):
            raise ValueError("invalid symbol version entry")
        table[name] = crc
    return table


def driver_info(path, data, tables=None):
    """Report evidence about this particular file. Never certify an ABI match."""
    is_module = path.endswith(".ko")
    result = {"sha256": sha256(data).hexdigest(), "status": "unreadable_or_unsupported",
              "compatibility_verified": False}
    try:
        wide, section, versions = _elf(data, is_module)
        result["architecture"] = "aarch64" if wide else "arm"
        if not is_module:
            result["status"] = "elf_header_only"
            if "/lib64/" in "/" + path or "/lib/" in "/" + path:
                result["directory_class"] = "match" if wide == ("/lib64/" in "/" + path) else "different"
            return result
        fields = {}
        aliases = []
        for item in section.split(b"\0"):
            key, _, value = item.partition(b"=")
            if key in (b"name", b"vermagic", b"depends"):
                if key in fields or len(value) > 4096:
                    raise ValueError("ambiguous module info")
                fields[key] = value.decode("ascii")
            if key == b"alias" and value.startswith(b"sdio:"):
                aliases.append(value)
        magic = fields.get(b"vermagic", "").split()
        if not magic or not re.fullmatch(r"[a-zA-Z0-9._+-]{1,128}", magic[0]):
            raise ValueError("missing or invalid kernel release")
        expected = path.rsplit("/", 1)[-1][:-3].replace("-", "_")
        name = fields.get(b"name")
        result.update(status="modinfo", kernel_release=magic[0],
                      release_comparison="match" if magic[0] == KERNEL else "different",
                      modversions="modversions" in magic,
                      internal_name="unavailable" if not name else
                      ("match" if name.replace("-", "_") == expected else "different"),
                      depends=[n for n in fields.get(b"depends", "").split(",")
                               if re.fullmatch(r"[\w-]{1,64}", n, re.ASCII)])
        if expected in SDIO_MODULES:
            ids = set()
            for alias in aliases:
                match = re.fullmatch(rb"sdio:c\*v([0-9a-fA-F]{4})d([0-9a-fA-F]{4})\*?", alias)
                if match:
                    ids.add(b":".join(match.groups()).decode().upper())
            # A wildcard vendor or product does not confirm a specific chip.
            result["declared_sdio_ids"] = sorted(ids)
            result["observed_id"] = "listed" if SDIO_MODULES[expected] in ids else "not_explicit"
        if versions is not None and result["modversions"]:
            try:
                table = symbol_crcs(versions)
            except ValueError:
                result["symbol_crc_status"] = "unsupported_or_invalid"
            else:
                result["symbol_crc_entries"] = len(table)
                if tables is not None:
                    tables[path] = table
    except ValueError:
        pass
    return result
