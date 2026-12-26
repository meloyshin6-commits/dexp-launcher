"""Reproduce a read-only comparison with one H618 Android 12 reference revision.

No Make, driver, firmware or installer from the reviewed tree is executed.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import urlopen
import xml.etree.ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
MANIFEST = PROJECT / "firmware/h618-reference.tsv"
MANIFEST_SHA256 = "fada9075c748838cce10ed890ed8e2b8cb4b538e5e7b31b7c333d04c2a03dd8b"
UPSTREAM = "BPI-SINOVOIP/BPI-H618-Android12"
REVISION = "250eabfc529518b7f26432663ed0a867ab2f625d"
RAW = f"https://raw.githubusercontent.com/{UPSTREAM}/{REVISION}/"
APOLLO = "device/softwinner/apollo/"
KERNEL = "longan/kernel/linux-5.4/"
AIC = KERNEL + "drivers/net/wireless/aic8800/"
# The two device/driver pairs came from SDIO uevents on the same DZ-432.
SDIO_DRIVERS = {"544A:0146": "aicbsp_sdio", "5449:0145": "aicwf_sdio"}


def load_manifest():
    data = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Reference manifest has changed")
    header, *lines = data.decode("ascii").splitlines()
    if header != "group\tpath\tbytes\tsha256":
        raise ValueError("Invalid reference header")
    entries = {}
    for line in lines:
        group, name, size, digest = line.split("\t")
        if (name in entries or not re.fullmatch(r"[A-Za-z0-9_./+-]+", name)
                or any(p in ("", ".", "..") for p in name.split("/"))):
            raise ValueError(f"Invalid reference path {name}")
        entries[name] = (group, int(size), digest)
    return entries


def validate(name, data, entry):
    _, size, digest = entry
    if len(data) != size or sha256(data).hexdigest() != digest:
        raise ValueError(f"Content mismatch for {name}")
    return data


def fetch(root, entries):
    # Never populate a working Android checkout or overwrite local files.
    if root == PROJECT or PROJECT in root.parents:
        raise ValueError("Choose a new directory outside the Varden project")
    root.mkdir(mode=0o700, exist_ok=False)

    def save(name):
        entry = entries[name]
        with urlopen(RAW + name, timeout=30) as response:
            data = validate(name, response.read(entry[1] + 1), entry)
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(data)

    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(save, entries))


def verified_files(root, entries):
    files = {}
    for name, entry in entries.items():
        path = root / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Missing or linked reference file {name}")
        with path.open("rb") as stream:
            files[name] = validate(name, stream.read(entry[1] + 1), entry)
    return files


def field(text, key):
    match = re.search(r"^[ \t]*" + re.escape(key) + r"[ \t]*:?=[ \t]*([^#\n]*)", text, re.M)
    if match is None:
        raise ValueError(f"Missing field {key}")
    return match[1].strip()


def board_strings(text):
    # Only the first model/compatible properties in these pinned board sources.
    # This is not a merged DTB inspection and cannot resolve bootloader overlays.
    def prop(key):
        return re.findall(r'"([^"]+)"', field(text, key))
    return prop("model") == ["sun50iw9"] and prop("compatible") == [
        "allwinner,h616", "arm,sun50iw9p1"]


def pin_settings(source):
    source = re.sub(r"(?s:/\*.*?\*/)|//[^\n]*", "", source)
    pins = {key: bank + pin + " " + polarity for key, bank, pin, polarity in re.findall(
        r"^\s*(bt_hostwake|bt_wake|cd-gpios|wlan_regon|wlan_hostwake|bt_rst_n)\s*=\s*<&pio\s+"
        r"(P[A-Z])\s+(\d+)\s+\(?GPIO_ACTIVE_(HIGH|LOW)\b", source, re.M)}
    for key, number in re.findall(r"^\s*(uart_index|wlan_busnum)\s*=\s*<(0x[\da-fA-F]+|\d+)>;", source, re.M):
        pins[key] = int(number, 16 if number.startswith("0x") else 10)
    return pins


def sdio_binding(source, header, device, macro):
    """Trace a named SDIO driver to its ID table in the pinned vendor sources."""
    source, header = (re.sub(r"(?s:/\*.*?\*/)|//[^\n]*", "", text)
                      for text in (source, header))
    name = re.search(r'^\s*#define\s+' + re.escape(macro) + r'\s+"(\w+)"', header, re.M)
    ids = set()
    for body in re.findall(r"struct\s+sdio_driver\s+\w+\s*=\s*\{(.*?)\};", source, re.S):
        if not re.search(r"\.name\s*=\s*" + re.escape(macro) + r"\s*,", body):
            continue
        field = re.search(r"\.id_table\s*=\s*(\w+)", body)
        if not field:
            continue
        table = re.search(r"struct\s+sdio_device_id\s+" + re.escape(field[1]) +
                          r"\[\]\s*=\s*\{(.*?)\};", source, re.S)
        if table:
            for vendor, product in re.findall(
                    r"SDIO_DEVICE\(\s*0x([\da-fA-F]{4}),\s*0x([\da-fA-F]{4})\s*\)", table[1]):
                ids.add((vendor + ":" + product).upper())
    driver = name[1] if name else None
    return {"name": driver, "ids": sorted(ids),
            "observed_pair": driver == SDIO_DRIVERS[device] and device in ids}


def radio_bindings(files):
    def read(path):
        return files[path].decode("utf-8")

    bindings = {}
    for identity, path, macro in (
        ("544A:0146", "aic8800_bsp/aicsdio", "AICBSP_SDIO_NAME"),
        ("5449:0145", "aic8800_fdrv/aicwf_sdio", "AICWF_SDIO_NAME"),
    ):
        bindings[identity] = sdio_binding(read(AIC + path + ".c"), read(AIC + path + ".h"),
                                          identity, macro)
    # libhwinfo contains defaults, which a particular Android product may override.
    hw = read("hardware/aw/wireless/hwinfo/libhwinfo.c")
    hw = re.sub(r"(?s:/\*.*?\*/)|//[^\n]*|\s+", "", hw)
    bt = read("hardware/aw/wireless/bluetooth/libbt/vendor/aic/Android.mk")
    return {"bindings": bindings,
            "android_wifi_bt_entry": '{0x1,0x54490145,"aic8800","aic8800_fdrv",'
                                     '"aic8800_fdrv","aic",1}' in hw,
            "android_bt_library": '{"aic",{"libbt-aic.so"}}' in hw
                                  and field(bt, "LOCAL_MODULE") == "libbt-aic",
            "driver_binaries_verified": False}


def product_models(registry, files):
    products = re.findall(r"\$\(LOCAL_DIR\)/([\w-]+)\.mk", registry)
    return {p: field(files[APOLLO + p + ".mk"].decode("utf-8"), "PRODUCT_MODEL") or None
            for p in products}


def work_firmware(source):
    result = {}
    for rev, block in re.findall(
            r"\bfw_(u0[23])\[\]\s*=\s*\{\s*\[AICBSP_CPMODE_WORK\]\s*=\s*\{([^}]+)\}", source):
        result[rev] = re.findall(r'\.(?:bt_adid|bt_patch|bt_table|wl_fw)\s*=\s*"([^"]+)"', block)
    if set(result) != {"u02", "u03"} or any(len(row) != 4 for row in result.values()):
        raise ValueError("Incomplete radio work-mode table")
    return result


def compare(files):
    def read(name):
        return files[name].decode("utf-8")

    models = product_models(read(APOLLO + "AndroidProducts.mk"), files)
    boards = [p for p in files if p.endswith("/linux-5.4/board.dts")]
    matching = {Path(p).parts[-3]: pin_settings(read(p)) for p in boards if board_strings(read(p))}
    config = read(KERNEL + "arch/arm64/configs/sun50iw9p1smp_h618_android_defconfig")
    version = read(KERNEL + "Makefile")
    fw = work_firmware(read(AIC + "aic8800_bsp/aic_bsp_8800d.c"))
    for row in fw.values():
        for name in row:
            section = "wlan" if name == "fmacfw.bin" else "libbt"
            if f"hardware/aic/{section}/firmware/aic8800/{name}" not in files:
                raise ValueError(f"Missing radio file {name}")
    points = {}
    for xml in ("media_codecs.xml", "media_codecs_allwinner_video.xml"):
        tree = ET.fromstring(files[APOLLO + "common/media/codec/" + xml])
        for codec in tree.findall(".//Decoders/MediaCodec"):
            if codec.get("type") not in ("video/avc", "video/hevc", "video/x-vnd.on2.vp9"):
                continue
            point = codec.find("Limit[@name='performance-point-1920x1080']")
            if point is not None:
                points[codec.get("name")] = point.get("value")
    return {
        "upstream": UPSTREAM, "commit": REVISION,
        "product_models": models,
        "dz432_literal_models": [p for p, model in models.items() if model and model.lower() == "dz-432"],
        "board_count": len(boards), "same_dt_strings_only": sorted(matching),
        "pins_in_reference_dts": matching,
        "kernel_base": ".".join(field(version, v) for v in ("VERSION", "PATCHLEVEL", "SUBLEVEL")),
        "arm64_defconfig": {k: field(config, k) for k in (
            "CONFIG_USB_RTL8152", "CONFIG_AIC8800_WLAN_SUPPORT",
            "CONFIG_AIC8800_BTLPM_SUPPORT", "CONFIG_SUNXI_GPU_TYPE",
            "CONFIG_MODVERSIONS", "CONFIG_SERIAL_8250", "CONFIG_BT")},
        "radio_source": radio_bindings(files),
        "sdio_entries": {
            "544A:0146": "0x544a, 0x0146, PRODUCT_ID_AIC8800D" in read(AIC + "aic8800_bsp/aicsdio.c"),
            "5449:0145": "SDIO_DEVICE(0x5449, 0x0145)" in read(AIC + "aic8800_fdrv/aicwf_sdio.c"),
        },
        "work_firmware_tables": fw, "declared_points_1920x1080": points,
        "dz432_board_verified": False, "device_tested": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", type=Path, help="Existing reference source root")
    mode.add_argument("--fetch", type=Path, help="New reference folder outside the project")
    args = parser.parse_args()
    root = (args.fetch or args.verify).resolve()
    try:
        entries = load_manifest()
        if args.fetch:
            fetch(root, entries)
        files = verified_files(root, entries)
        result = compare(files)
    except (OSError, ValueError, KeyError, ET.ParseError) as error:
        parser.error(str(error))
    result.update(files_verified=len(files), bytes_verified=sum(map(len, files.values())),
                  groups=Counter(e[0] for e in entries.values()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
