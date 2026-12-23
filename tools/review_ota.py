"""Read-only, offline triage of Android A/B ZIP candidates. No install or signature decisions."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile, BadZipFile, ZIP_STORED

META = "META-INF/com/android/metadata"
PROPS = "payload_properties.txt"
MAX_TEXT = 128 * 1024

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
    info = {"format": "unknown", "blocks": [], "installation_allowed": False,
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
            for key, current in (("pre-device",device), ("pre-build",fingerprint),
                                 ("pre-build-incremental",incremental)):
                expected = meta.get(key)
                if key == "pre-device" and not expected:
                    errors.append("missing pre-device")
                elif expected and not current:
                    errors.append("no local value to compare with "+key)
                elif expected and current not in expected.split("|"):
                    errors.append("mismatch for "+key)
            for key in ("ota-wipe", "ota-downgrade", "spl-downgrade", "serialno"):
                if meta.get(key):
                    errors.append("requires manual review of "+key)
            if not meta.get("post-build"):
                errors.append("missing post-build")
            props = fields(z, PROPS)
            payload = z.getinfo("payload.bin")
            if payload.compress_type != ZIP_STORED:
                errors.append("payload is not stored uncompressed")
            if props.get("FILE_SIZE") != str(payload.file_size):
                errors.append("payload size mismatch")
            with z.open(payload) as stream:
                header = stream.read(24)
            if len(header) != 24 or header[:4] != b"CrAU" or int.from_bytes(header[4:12],"big") != 2:
                errors.append("unexpected payload header")
            else:
                manifest = int.from_bytes(header[12:20],"big")
                signatures = int.from_bytes(header[20:24],"big")
                if not manifest or not signatures or 24+manifest+signatures >= payload.file_size:
                    errors.append("invalid payload sizes")
                if props.get("METADATA_SIZE") != str(24+manifest):
                    errors.append("metadata size mismatch")
            info["file_bytes"] = Path(path).stat().st_size
            info["kind"] = "incremental" if meta.get("pre-build") else "possible full update"
    except (OSError, KeyError, BadZipFile, ValueError, RuntimeError, NotImplementedError) as e:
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
