"""Read-only, offline triage of Android A/B ZIP candidates. No install or signature decisions."""
import argparse
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile, BadZipFile, ZIP_STORED

META = "META-INF/com/android/metadata"
PROPS = "payload_properties.txt"
MAX_TEXT = 128 * 1024
MAX_MANIFEST = 32 * 1024 * 1024

def _wire_fields(raw):
    """Scan one protobuf level. Skip operation blobs in place."""
    data = memoryview(raw)
    position = 0
    def integer():
        nonlocal position
        value = 0
        for shift in range(0,70,7):
            if position >= len(data):
                raise ValueError("truncated protobuf integer")
            byte = data[position]
            position += 1
            if shift == 63 and byte > 1:
                raise ValueError("protobuf integer overflow")
            value |= (byte & 127) << shift
            if byte < 128:
                return value
        raise ValueError("invalid protobuf integer")
    while position < len(data):
        field, wire = divmod(integer(),8)
        if not 0 < field < 2**29 or wire not in (0,1,2,5):
            raise ValueError("invalid payload manifest field")
        if wire == 0:
            yield field,wire,integer()
            continue
        size = integer() if wire == 2 else (8 if wire == 1 else 4)
        end = position + size
        if end > len(data):
            raise ValueError("truncated payload manifest field")
        yield field,wire,data[position:end]
        position = end

def group_info(message, assigned):
    """Read DynamicPartitionGroup, preserving any declared maximum size."""
    name, limit, members = None, None, []
    for key, wire, data in _wire_fields(message):
        if key == 2:
            if wire != 0 or limit is not None:
                raise ValueError("invalid dynamic group size")
            limit = data
        elif key in (1, 3):
            if wire != 2 or len(data) > 128 or not re.fullmatch(rb"[a-zA-Z0-9_-]+", data):
                raise ValueError("invalid dynamic group or member")
            text = bytes(data).decode("ascii")
            if key == 1:
                if name is not None:
                    raise ValueError("repeated dynamic group name")
                name = text
            else:
                if text in assigned or len(assigned) >= 512:
                    raise ValueError("invalid or duplicate dynamic member")
                assigned.add(text)
                members.append(text)
    if name is None:
        raise ValueError("missing dynamic group name")
    return name, sorted(members), limit

def manifest_info(raw):
    """Read DeltaArchiveManifest and PartitionUpdate fields in update_metadata.proto."""
    if not 0 < len(raw) <= MAX_MANIFEST:
        raise ValueError("invalid manifest size")
    flags, names = {}, []
    groups, sizes, assigned = {}, {}, set()
    snapshots = None
    uses_source = False
    for field,wire,value in _wire_fields(raw):
        if field in (12,16):  # minor_version, partial_update
            if wire != 0 or field in flags:
                raise ValueError("invalid payload flags")
            flags[field] = value
        elif field == 15:  # Android 12 DynamicPartitionMetadata
            if wire != 2 or snapshots is not None:
                raise ValueError("invalid dynamic partition metadata")
            snapshots = {}
            for key,kind,item in _wire_fields(value):
                if key == 1:
                    if kind != 2 or len(groups) >= 512:
                        raise ValueError("invalid group list")
                    group, members, size = group_info(item, assigned)
                    if group in groups:
                        raise ValueError("duplicate dynamic group")
                    groups[group] = members
                    if size is not None:
                        sizes[group] = size
                    continue
                if key not in (2,3):
                    continue
                if kind != 0 or item not in (0,1) or key in snapshots:
                    raise ValueError("invalid snapshot flag")
                snapshots[key] = bool(item)
            if snapshots.get(3) and not snapshots.get(2):
                raise ValueError("compression without snapshots")
        elif field == 13:  # partitions
            if wire != 2 or len(names) >= 512:
                raise ValueError("invalid partition list")
            name = None
            for key,kind,item in _wire_fields(value):
                if key == 1:
                    if name is not None or kind != 2 or len(item) > 128:
                        raise ValueError("invalid partition name")
                    name = bytes(item).decode("ascii")
                elif key == 6:  # old_partition_info
                    uses_source = True
            if not name or not re.fullmatch(r"[a-zA-Z0-9_-]+",name) or name in names:
                raise ValueError("invalid or duplicate partition")
            names.append(name)
    if not names:
        raise ValueError("manifest has no partitions")
    return {"partitions": names, "delta": bool(flags.get(12) or uses_source),
            "dynamic_groups": groups, "group_sizes": sizes,
            "partial": bool(flags.get(16)), "has_dynamic_metadata": snapshots is not None,
            "snapshot_enabled": bool(snapshots and snapshots.get(2)),
            "vabc_enabled": bool(snapshots and snapshots.get(3))}

def check_hashes(z, payload, props, metadata_bytes, errors):
    """Check integrity, not origin. Android excludes the signature from METADATA_HASH."""
    whole, prefix = sha256(), sha256()
    remaining = metadata_bytes
    with z.open(payload) as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            whole.update(chunk)
            if remaining:
                prefix.update(chunk[:remaining])
                remaining -= min(remaining, len(chunk))
    ok = True
    for key, digest in (("FILE_HASH",whole), ("METADATA_HASH",prefix)):
        if props.get(key) != b64encode(digest.digest()).decode("ascii"):
            errors.append(key+" mismatch")
            ok = False
    return ok

def fields(z, name):
    member = z.getinfo(name)
    if member.file_size > MAX_TEXT:
        raise ValueError("metadata too large")
    result = {}
    for line in z.read(name).decode("utf-8").splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition("=")
        if not sep or not key or key.strip() != key or key in result:
            raise ValueError("malformed or duplicate metadata")
        result[key] = value.strip()
    return result

def review(path, device=None, fingerprint=None, incremental=None):
    info = {"format": "unknown", "blocks": [], "installation_allowed": False, "hashes_match": False,
            "signature": "not checked", "board": "not checked", "recovery": "not checked"}
    errors = info["blocks"]
    try:
        with ZipFile(path) as z:
            names = set(z.namelist())
            if len(names) != len(z.infolist()):
                raise ValueError("duplicate ZIP members")
            if META not in names:
                info["format"] = "other ZIP"
                raise ValueError("missing Android OTA text metadata")
            meta = fields(z, META)
            info["format"] = meta.get("ota-type", "unknown")
            if info["format"] != "AB":
                raise ValueError("not a supported Android A/B candidate")
            if not {PROPS, "payload.bin"} <= names:
                raise ValueError("incomplete A/B container")
            info["device"] = meta.get("pre-device")
            info["fingerprint"] = meta.get("post-build")
            info["incremental"] = meta.get("post-build-incremental")
            info["sdk"] = meta.get("post-sdk-level")
            info["kind"] = ("incremental" if {"pre-build", "pre-build-incremental"} & meta.keys()
                            else "possible full update")
            for key, current in (("pre-device",device), ("pre-build",fingerprint),
                                 ("pre-build-incremental",incremental)):
                expected = meta.get(key)
                if key == "pre-device" and not expected:
                    errors.append("missing pre-device")
                elif expected and not current:
                    errors.append("no local value to compare with "+key)
                elif expected and current not in expected.split("|"):
                    errors.append("mismatch for "+key)
            for key in ("ota-wipe", "ota-downgrade", "spl-downgrade", "serialno",
                        "ota-retrofit-dynamic-partitions"):
                if meta.get(key):
                    errors.append("requires manual review of "+key)
            if not meta.get("post-build"):
                errors.append("missing post-build")
            props = fields(z, PROPS)
            if props.get("POWERWASH","0") != "0":
                errors.append("payload requests userdata wipe or has an ambiguous POWERWASH value")
            if props.get("SWITCH_SLOT_ON_REBOOT","1") != "1":
                errors.append("nonstandard slot handoff requires manual review")
            payload = z.getinfo("payload.bin")
            if payload.compress_type != ZIP_STORED or payload.compress_size != payload.file_size:
                raise ValueError("payload is not stored uncompressed")
            if props.get("FILE_SIZE") != str(payload.file_size):
                errors.append("payload size mismatch")
            with z.open(payload) as stream:
                header = stream.read(24)
            if len(header) != 24 or header[:4] != b"CrAU" or int.from_bytes(header[4:12],"big") != 2:
                errors.append("unexpected payload header")
            else:
                manifest = int.from_bytes(header[12:20],"big")
                signatures = int.from_bytes(header[20:24],"big")
                if not 0 < manifest <= MAX_MANIFEST or 24+manifest+signatures >= payload.file_size:
                    raise ValueError("invalid payload sizes")
                if not signatures:
                    errors.append("missing metadata signature")
                if props.get("METADATA_SIZE") != str(24+manifest):
                    errors.append("metadata size mismatch")
                if not errors:
                    info["hashes_match"] = check_hashes(z,payload,props,24+manifest,errors)
                with z.open(payload) as stream:
                    stream.read(24)
                    details = manifest_info(stream.read(manifest))
                info.update(details)
                if details["partial"]:
                    errors.append("partial payload")
                if details["delta"] and info["kind"] != "incremental":
                    errors.append("delta payload without source-build requirements")
            info["file_bytes"] = Path(path).stat().st_size
    except (OSError, EOFError, KeyError, BadZipFile, ValueError, RuntimeError, NotImplementedError) as e:
        errors.append(str(e))
    return info

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    for name in ("device","fingerprint","incremental"):
        parser.add_argument("--"+name)
    args = parser.parse_args()
    result = review(args.archive,args.device,args.fingerprint,args.incremental)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    raise SystemExit(2 if result["blocks"] else 0)
