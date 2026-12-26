"""Read selected board properties from FDT v17 and Android vendor_boot v3/v4.

No overlay selection, hardware access, executable code or writes. Keep each
tree separate. A shared model string is common across unrelated H618 boards.
"""
from hashlib import sha256
import re
from struct import unpack_from

FDT = b"\xd0\x0d\xfe\xed"
TABLE = b"\xd7\xb7\xab\x1e"
MAX_DTB = 8 << 20
MAX_REGION = 32 << 20
MAX_TREES = 32
# sha256 over the FDT totalsize, without the zero padding of sunxi.fex.
TX68 = "0472c3bd49f0f4e21704dd8ddca2d76e0f644bd4caf49b830acce4b9109b69f1"
SIGNALS = ("wlan_regon", "wlan_hostwake", "bt_rst_n", "bt_hostwake", "bt_wake", "cd-gpios")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def aligned(size, page=4):
    return (size + page - 1) // page * page


def word(data, offset=0):
    require(offset + 4 <= len(data), "Truncated cell")
    return unpack_from(">I", data, offset)[0]


def cell(node, name):
    if name in node:
        require(len(node[name]) == 4, "Expected a single cell for " + name)
        return word(node[name])


def strings(data):
    if not data:
        return []
    require(len(data) <= 2048 and data.endswith(b"\0"), "Malformed DT string list")
    return data[:-1].decode("ascii").split("\0")


def cstring(data, start, limit):
    stop = data.find(b"\0", start, min(limit, start + 256))
    require(stop >= start, "Invalid DT name")
    return data[start:stop].decode("ascii"), stop + 1


def nodes(blob):
    """Resolve property names inside the strings block, never by searching raw bytes."""
    require(40 <= len(blob) <= MAX_DTB and blob[:4] == FDT, "Expected an FDT")
    size, pos, names, reserve, version, compat, _, nlen, slen = unpack_from(">9I", blob, 4)
    end = pos + slen
    require(size == len(blob) and version == 17 and compat <= 17, "Unsupported DT header")
    require(40 <= reserve <= pos - 16 and reserve % 8 == 0 and pos % 4 == 0 and slen % 4 == 0
            and pos < end <= names <= names + nlen <= size, "Invalid DT blocks")
    require(any(blob[i:i+16] == bytes(16) for i in range(reserve, pos - 15, 16)),
            "Unterminated reservation block")
    result, stack = {}, []
    count = 0
    while pos < end:
        token = word(blob, pos)
        pos += 4
        if token == 1:  # FDT_BEGIN_NODE
            name, pos = cstring(blob, pos, end)
            pos = aligned(pos)
            require(len(stack) < 64 and len(result) < 8192 and "/" not in name, "Invalid DT node")
            require(bool(name) == bool(stack), "Invalid DT root")
            path = stack[-1].rstrip("/") + "/" + name if stack else "/"
            require(path not in result and len(path) <= 1024, "Repeated or long DT path")
            result[path] = {}
            stack.append(path)
        elif token == 2:
            require(stack, "Unexpected end of DT node")
            stack.pop()
        elif token == 3:  # FDT_PROP
            count += 1
            require(stack and pos + 8 <= end and count <= 65536, "Invalid DT property")
            length, key = unpack_from(">II", blob, pos)
            pos += 8
            require(key < nlen and pos + length <= end, "DT property out of bounds")
            name, _ = cstring(blob, names + key, names + nlen)
            props = result[stack[-1]]
            require(name and name not in props, "Invalid or duplicate DT property")
            props[name] = blob[pos:pos + length]
            pos += aligned(length)
        elif token == 4:
            continue
        elif token == 9:
            require(not stack and "/" in result and pos == end, "Unclosed or extra DT data")
            return result
        else:
            raise ValueError("Unknown DT token")
    raise ValueError("Missing DT end")


def power_details(tree, hardware, handles, overlay):
    """Keep the photographed marking, the BSP name and actual wiring separate."""
    chips, supplies = {}, {}
    for path, props in hardware.items():
        # Child devices such as axp1530-pek aren't separate PMICs.
        names = [s for s in strings(props.get("compatible"))
                 if re.fullmatch(r"x-powers,axp[0-9]+[a-z]?", s)]
        if names:
            evidence = {"x-powers,axp313a": "marking",
                        "x-powers,axp1530": "possible_bsp_name"}.get(names[0], "other")
            chips[path] = {"compatible": names, "axp313a_evidence": evidence,
                           "status": strings(props.get("status")) or ["unspecified"],
                           "reg": word(props["reg"]) if len(props.get("reg", b"")) == 4 else None}
        if "cpu-supply" in props:
            # A DTBO may reference an external provider. A matching integer
            # alone does not prove that the handle belongs to this overlay.
            offsets = tree.get("/__local_fixups__" + path, {}).get("cpu-supply")
            name = None
            if not overlay or offsets == bytes(4):
                provider = handles.get(cell(props, "cpu-supply"), {})
                name = strings(provider.get("regulator-name")) or None
            supplies[path] = name
    return {"pmic": sorted({s for info in chips.values() for s in info["compatible"]}),
            "power_nodes": chips, "cpu_supplies": supplies}


def describe(blob):
    tree = nodes(blob)
    root = tree["/"]
    overlay = any(path.endswith("/__overlay__") for path in tree)
    models = strings(root.get("model"))
    compatible = strings(root.get("compatible"))
    out = {"sha256": sha256(blob).hexdigest(), "overlay": overlay,
           "model": models, "compatible": compatible,
           "same_dt_strings_only": not overlay and models == ["sun50iw9"]
           and compatible == ["allwinner,h616", "arm,sun50iw9p1"]}
    if out["sha256"] == TX68:
        out["reference"] = "TX68 Android pack (minhdangoz/build 9a3fdd6)"
    # Overlay IDs can be placeholders. Never treat them as the board revision.
    # __symbols__ and __fixups__ map labels to paths, not hardware properties.
    hardware = {path: p for path, p in tree.items() if not path.startswith("/__")}
    handles = {}
    for props in hardware.values():
        ids = {cell(props, key) for key in ("phandle", "linux,phandle") if key in props}
        if ids:
            require(len(ids) == 1, "Conflicting phandles")
            handle = ids.pop()
            require(0 < handle < 0xffffffff and handle not in handles, "Invalid or duplicate phandle")
            handles[handle] = props

    def gpio(value):
        if len(value) != 16:
            return None
        handle, bank, pin, flags = unpack_from(">4I", value)
        controller = handles.get(handle, {})
        if ("gpio-controller" not in controller or cell(controller, "#gpio-cells") != 3
                or "allwinner,sun50iw9-pinctrl" not in strings(controller.get("compatible"))
                or bank > 25 or pin > 31):
            return None
        return {"pin": f"P{chr(65 + bank)}{pin}", "flags": flags, "active_low": bool(flags & 1)}

    out.update(power_details(tree, hardware, handles, overlay))
    if overlay:
        return out
    out["signals"], out["controllers"] = {}, {}
    for path, p in hardware.items():
        for key in SIGNALS:
            if key in p:
                out["signals"].setdefault(key, []).append({"node": path, "gpio": gpio(p[key])})
        types = strings(p.get("compatible"))
        if "oranth,fd650" in types:
            # Report this tree's wiring only. Legacy seven-cell GPIO tuples use
            # a different format, so leave them unresolved like missing pins.
            out.setdefault("fd650", {})[path] = {
                "status": strings(p.get("status")) or ["unspecified"],
                "clk": gpio(p.get("fd650_gpio_clk", b"")),
                "dat": gpio(p.get("fd650_gpio_dat", b"")),
            }
        if not any(s.startswith(("allwinner,sunxi-mmc", "allwinner,sunxi-ehci",
                                 "allwinner,sunxi-ohci", "allwinner,sunxi-otg-manager",
                                 "allwinner,sunxi-hdmi")) for s in types):
            continue
        info = {"status": strings(p.get("status")) or ["unspecified"]}
        for key in ("bus-width", "usb_port_type", "hdmi_cec_support"):
            if key in p:
                info[key] = cell(p, key)
        if "drvvbus-supply" in p:
            supply = handles.get(cell(p, "drvvbus-supply"), {})
            info["vbus_gpio"] = gpio(supply.get("gpio", b""))
            if info["vbus_gpio"] and "regulator-fixed" in strings(supply.get("compatible")):
                info["enable_active_high"] = "enable-active-high" in supply
        out["controllers"][path] = info
    return out


def tree_members(region):
    """Return bounded FDT byte slices and table metadata. Parse each before use."""
    require(8 <= len(region) <= MAX_REGION, "Invalid DT region length")
    found = []
    if region[:4] == TABLE:
        require(len(region) >= 32, "Short DT table")
        total, header, stride, count, offset, _, version = unpack_from(">7I", region, 4)
        end = offset + count * stride
        require(version == 0 and 32 <= header <= offset and stride >= 32
                and 1 <= count <= MAX_TREES and end <= total <= len(region), "Invalid DT table")
        spans = []
        for i in range(count):
            length, start, ident, rev = unpack_from(">4I", region, offset + i * stride)
            span = (start, start + length)
            require(end <= start and 40 <= length <= MAX_DTB and span[1] <= total,
                    "Invalid DT table member")
            # Android can reuse the same blob with different selection keys.
            require(all(span == prev or start >= prev[1] or span[1] <= prev[0] for prev in spans),
                    "Overlapping DT table members")
            spans.append(span)
            require(sum(b - a for a, b in spans) <= MAX_REGION, "Excessive DT table contents")
            found.append((region[start:span[1]], {"table_id": ident, "table_rev": rev}))
        return found
    pos = 0
    while pos < len(region):
        if region[pos:pos+4] != FDT:
            require(found and not any(region[pos:]), "Unexpected DT data")
            break
        length = word(region, pos + 4)
        require(len(found) < MAX_TREES and 40 <= length <= MAX_DTB and pos + length <= len(region),
                "Invalid DT blob length or count")
        found.append((region[pos:pos + length], {}))
        pos += length
    return found


def trees(region):
    return [dict(describe(blob), **meta) for blob, meta in tree_members(region)]


def vendor_region(stream):
    """Seek past the vendor ramdisk. Never inspect the cmdline or extract a ramdisk."""
    head = stream.read(2128)
    require(len(head) >= 2112 and head[:8] == b"VNDRBOOT", "Expected vendor_boot")
    version, page = unpack_from("<II", head, 8)
    ramdisk, = unpack_from("<I", head, 24)
    header, size = unpack_from("<II", head, 2096)
    require(version in (3, 4) and header == {3: 2112, 4: 2128}[version] and len(head) >= header,
            "Invalid vendor_boot header")
    require(512 <= page <= 65536 and (page & (page - 1)) == 0, "Invalid vendor_boot page size")
    start = aligned(header, page) + aligned(ramdisk, page)
    require(0 < size <= MAX_REGION and start + size <= stream.seek(0, 2),
            "Invalid vendor_boot DTB bounds")
    stream.seek(start)
    region = stream.read(size)
    require(len(region) == size, "Short vendor_boot DTB read")
    return region


def vendor_trees(stream):
    return trees(vendor_region(stream))
