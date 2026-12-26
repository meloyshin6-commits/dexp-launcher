"""Prepare and build a separate Android 12 TV engineering product. Never flash a device."""
import argparse
import json
from io import BytesIO
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile
from integrate_systemui import patch
from board_dtb import MAX_REGION, trees, vendor_trees
from review_dz432 import PHYSICAL_TARGET, check_trees
from review_vendor import from_zip as vendor_files
from review_ota import review as inspect_ota

SRC = Path(__file__).resolve().parents[1]
MODULE = Path("vendor/varden/tv")
UI = Path("frameworks/base/packages/SystemUI")
BASE_FILES = ("build/envsetup.sh", "build/make/core/Makefile",
              "build/soong/soong_ui.bash", "system/update_engine/update_engine.conf",
              # An extracted SystemUI review folder is not an Android build tree.
              "build/soong/Android.bp", "frameworks/base/core/java/android/os/Build.java",
              "frameworks/base/core/res/AndroidManifest.xml", "system/core/init/Android.bp",
              "bionic/libc/Android.bp", "art/runtime/Android.bp")
IMAGES = ("boot", "vendor_boot", "dtbo", "vbmeta", "system", "vendor")
ICONS = ("VardenStep.ogg", "VardenSelect.ogg", "VardenBack.ogg")
MARKER = "firmware/varden_dz432.mk"
# Any addition to the observed boot partitions and normal logical partitions
# requires review. In particular never assume that a bootloader is duplicated.
REVIEWED_PARTS = set(IMAGES) | {"odm","product","system_ext","system_dlkm",
    "vendor_dlkm","odm_dlkm","vbmeta_system","vbmeta_vendor"}

def boot_control_declarations(z,files):
    found=[]
    for path in sorted(files):
        if not re.fullmatch(r"(?:VENDOR|ODM|VENDOR/odm|SYSTEM/vendor)/etc/vintf/manifest(?:/[^/]+)?\.xml",path):
            continue
        xml=read_text(z,path)
        if "<!DOCTYPE" in xml or "<!ENTITY" in xml:
            raise ValueError("Unsupported declaration in "+path)
        try:
            manifest=ET.fromstring(xml)
        except ET.ParseError as exc:
            raise ValueError("Invalid VINTF manifest "+path) from exc
        if manifest.tag!="manifest" or manifest.get("type")!="device":
            continue
        for hal in manifest.findall("hal"):
            if hal.findtext("name","").strip()!="android.hardware.boot":
                continue
            interface=any(i.findtext("name","").strip()=="IBootControl" and
                          any((x.text or "").strip()=="default" for x in i.findall("instance"))
                          for i in hal.findall("interface"))
            fq=any(re.fullmatch(r"(?:@\d+\.\d+::)?IBootControl/default",(x.text or "").strip())
                   for x in hal.findall("fqname"))
            if interface or fq:
                found.append(path)
    return found

def dynamic_layout(misc, dynamic, files, parts, issues):
    """Check the layout declared by this package. Do not assume Apollo's groups on B4."""
    def value(key):
        if key in misc and key in dynamic and misc[key].strip()!=dynamic[key].strip():
            issues.append("Conflicting partition metadata: "+key)
        return dynamic.get(key, misc.get(key, "")).strip()

    def tokens(key):
        items=value(key).split()
        if len(items)>512 or len(items)!=len(set(items)) or not all(
                re.fullmatch(r"[A-Za-z0-9_-]{1,128}", x) for x in items):
            raise ValueError("Invalid partition metadata: "+key)
        return sorted(items)

    groups, sizes, members = {}, {}, set()
    declared=tokens("dynamic_partition_list")
    for group in tokens("super_partition_groups"):
        group_parts=tokens("super_"+group+"_partition_list")
        if members.intersection(group_parts):
            issues.append("Partition assigned to multiple dynamic groups")
        members.update(group_parts)
        groups[group]=group_parts
        size=value("super_"+group+"_group_size")
        if size:
            if not re.fullmatch("[0-9]{1,20}",size) or int(size)>=2**64:
                raise ValueError("Invalid size of dynamic group "+group)
            sizes[group]=int(size)
    if groups and sorted(members)!=declared:
        issues.append("Dynamic partition list differs from group membership")
    if not declared or not groups:
        issues.append("Missing dynamic partition group descriptions")
    for part in sorted(set(declared)|members):
        if part not in parts:
            issues.append("Logical partition absent from full A/B list: "+part)
        if "IMAGES/"+part+".img" not in files:
            issues.append("Missing logical image "+part)
    return {"dynamic_groups":groups, "group_sizes":sizes, "logical_partitions":declared}


def check_driver_layout(drivers, layout, parts, files, issues):
    """Do not satisfy a module list with a file from another partition."""
    modules={}
    for name in drivers["binary_paths"]:
        if name not in files or "/lib/modules/" not in name:
            continue
        modules.setdefault(Path(name).parent,set()).add(Path(name).name)
    unresolved=[]
    for name, requested in drivers["module_lists"].items():
        if "/lib/modules/" not in name:
            continue
        for module in sorted(set(requested)-modules.get(Path(name).parent,set())):
            unresolved.append(name+": "+module)
    drivers["unresolved_modules"]=unresolved
    issues.extend("Missing listed driver in "+item for item in unresolved)
    # On Android 12 a vendor/lib/modules link can lead to vendor_dlkm.
    # An init trigger might never fire. Report separate evidence, not a boot verdict.
    drivers["unconfirmed_init_modules"]=[]
    for name, requested in drivers["init_modules"].items():
        if not name.startswith(("VENDOR/etc/", "SYSTEM/vendor/etc/")):
            continue
        root="VENDOR_DLKM" if "vendor_dlkm" in parts else name.partition("/etc/")[0]
        absent=set(requested)-modules.get(Path(root)/"lib/modules",set())
        drivers["unconfirmed_init_modules"].extend(name+": "+m for m in sorted(absent))
    logical=set(layout["logical_partitions"])
    for path, data in drivers["fstab"].items():
        if not path.startswith(("VENDOR/etc/", "SYSTEM/vendor/etc/")):
            continue
        for part in sorted(set(data["logical"])-logical):
            issues.append(path+" references an undeclared logical partition: "+part)
    for part in ("vendor_dlkm","odm_dlkm"):
        if (part in parts or "IMAGES/"+part+".img" in files or
                any(f.startswith(part.upper()+"/lib/modules/") for f in files)):
            if part not in parts or "IMAGES/"+part+".img" not in files:
                issues.append("Inconsistent driver partition image and A/B list: "+part)


def review_return_path(z,files,misc,parts,issues):
    dynamic=props(read_text(z,"META/dynamic_partitions_info.txt")) if "META/dynamic_partitions_info.txt" in files else {}
    for key in ("virtual_ab","virtual_ab_compression","virtual_ab_retrofit"):
        if key in dynamic and key in misc and dynamic[key]!=misc[key]:
            issues.append("Conflicting "+key+" flags")
        if dynamic.get(key,misc.get(key,"false")) not in ("true","false"):
            issues.append("Unrecognized "+key+" flag")
    virtual=dynamic.get("virtual_ab",misc.get("virtual_ab"))=="true"
    compressed=dynamic.get("virtual_ab_compression",misc.get("virtual_ab_compression"))=="true"
    if not virtual and (compressed or dynamic.get("virtual_ab_retrofit",misc.get("virtual_ab_retrofit"))=="true"):
        issues.append("Virtual A/B options without Virtual A/B")
    if len(set(parts))!=len(parts):
        issues.append("Duplicate entries in A/B partition list")
    extra=sorted(set(parts)-REVIEWED_PARTS)
    if extra:
        issues.append("Unreviewed partition targets: "+", ".join(extra))
    for path in ("SYSTEM/bin/update_engine","SYSTEM/bin/update_verifier"):
        if path not in files:
            issues.append("Missing "+path)
    declarations=boot_control_declarations(z,files)
    if not declarations:
        issues.append("Missing VINTF declaration of IBootControl/default")
    return {**dynamic_layout(misc,dynamic,files,parts,issues),
            "virtual_ab_declared":virtual,"compression_declared":compressed,
            "boot_control_declarations":declarations,"unreviewed_partitions":extra,
            "fallback_tested":False,"independent_restore_tested":False}

def inspect_source(root, base):
    errors = []
    for path in BASE_FILES:
        if not (root/path).is_file():
            errors.append("Missing "+path)
    if not base:
        errors.append("Missing board product makefile for the confirmed DZ-432 revision")
    elif not re.fullmatch(r"(?:device|vendor)/[A-Za-z0-9_./+-]+\.mk", base) or ".." in base.split("/"):
        errors.append("Expected a relative board product under device/ or vendor/")
    elif not (root/base).is_file() or root not in (root/base).resolve().parents:
        errors.append("Board product is missing or outside this source tree")
    else:
        # Reject a plainly foreign product before staging anything. This only
        # recognizes unambiguous literal assignments and never evaluates Make.
        # The resolved Android build variables are still checked after lunch.
        product=(root/base).read_text()
        for key,expected in (("PRODUCT_MODEL","DZ-432"),("TARGET_BOARD_IC","h618")):
            values=re.findall(r"^[ \t]*"+key+r"[ \t]*:?=[ \t]*([^#\n]*)",product,re.M)
            literals={value.strip() for value in values}
            if len(literals)==1:
                value=literals.pop()
                if not value:
                    errors.append("Empty "+key+" in "+base)
                elif re.fullmatch(r"[A-Za-z0-9._ +()-]+",value) and value.lower()!=expected.lower():
                    errors.append("Incompatible "+key+" in "+base+": "+value)
    if not (root/UI/"Android.bp").is_file():
        errors.append("Missing Android 12 SystemUI platform sources")
    else:
        try:
            patch(root/UI)
        except (ValueError, OSError) as exc:
            errors.append(str(exc))
    if (root/MODULE).exists() or (root/MODULE).is_symlink():
        errors.append("Varden module path already occupied. Use a fresh staging checkout")
    if not (SRC/"boot/bootanimation.zip").is_file():
        errors.append("Generate boot assets with boot/build.py")
    return errors

def prepare(root, base):
    errors = inspect_source(root, base)
    if errors:
        raise ValueError("\n".join(errors))
    dest=root/MODULE
    if root not in dest.resolve().parents:
        raise ValueError("Invalid vendor tree")
    changes=patch(root/UI)
    original={path:(root/UI/path).read_bytes() for path in changes}
    if any((root/UI/path).is_symlink() or root not in (root/UI/path).resolve().parents for path in changes):
        raise ValueError("SystemUI files must belong to this staging checkout")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        temp=Path(tmp)/"product"
        temp.mkdir()
        # Explicit source allowlist. No local APKs, keys or host build outputs.
        for rel in ("Android.bp","varden-product.mk","boot/bootanimation.zip",
                    "firmware/AndroidProducts.mk","firmware/build.sh"):
            (temp/rel).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(SRC/rel,temp/rel)
        for folder in ("home","Setup","ota","systemui","overlay"):
            for src in (SRC/folder).rglob("*"):
                if not src.is_file() or src.suffix not in {
                        ".java",".xml",".css",".js",".html",".ogg",".webp"}:
                    continue
                target=temp/src.relative_to(SRC)
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,target)
        template=(SRC/(MARKER+".in")).read_text()
        (temp/MARKER).write_text(template.replace("@BOARD_PRODUCT@",base))
        touched=[]
        try:
            for path,text in changes.items():
                target=root/UI/path
                if target.read_bytes()!=original[path]:
                    raise ValueError("Concurrent edit in "+path)
                touched.append(path)
                target.write_text(text)
            if dest.exists():
                raise ValueError("Staging directory changed")
            temp.rename(dest)
        except BaseException:
            for path in touched:
                (root/UI/path).write_bytes(original[path])
            raise

def read_text(z,path):
    entry=z.getinfo(path)
    if entry.file_size>1024*1024 or entry.flag_bits & 1:
        raise ValueError("Unreadable metadata in "+path)
    return z.read(entry).decode("utf-8")

def props(raw):
    result={}
    for line in raw.splitlines():
        if line.startswith("#") or "=" not in line:
            continue
        key,value=line.split("=",1)
        if key in result and result[key]!=value:
            raise ValueError("Conflicting property "+key)
        result[key]=value
    return result

def component_assets(z,files,path,required):
    paths=[name for name in files if name.endswith("/"+path) and
           name.startswith(("SYSTEM/","PRODUCT/","SYSTEM_EXT/","VENDOR/"))]
    if len(paths)!=1:
        raise ValueError("Expected one packaged copy of "+path)
    entry=z.getinfo(paths[0])
    if entry.file_size>64*1024*1024:
        raise ValueError("Component too large to inspect: "+path)
    with ZipFile(BytesIO(z.read(entry))) as archive:
        members={x.filename for x in archive.infolist() if x.file_size}
        missing=set(required)-members
        if missing:
            raise ValueError("Missing resources in "+path+": "+", ".join(sorted(missing)))

def product_property(properties, field):
    """Resolve the effective Android 12 product value, not any matching partition."""
    key = "ro.product." + field
    if properties.get(key):
        return properties[key]
    order = properties.get("ro.product.property_source_order","product,odm,vendor,system_ext,system")
    for source in order.split(","):
        value = properties.get("ro.product." + source.strip() + "." + field)
        if value:
            return value
    return None

def match_update(report, ota):
    issues=report["issues"]
    result=inspect_ota(ota,device=report["device"])
    report["ota"]=result
    issues.extend("OTA: "+reason for reason in result["blocks"])
    if result.get("kind")!="possible full update":
        issues.append("Expected an engineering full OTA without source-build requirements")
    if sorted(result.get("partitions",[])) != sorted(report["ab_partitions"]):
        issues.append("OTA: partition set differs from target files")
    if not result.get("has_dynamic_metadata"):
        issues.append("OTA: missing dynamic partition metadata")
    path=report["return_path"]
    if result.get("dynamic_groups",{})!=path["dynamic_groups"]:
        issues.append("OTA: dynamic partition groups differ from target files")
    if result.get("group_sizes",{})!=path["group_sizes"]:
        issues.append("OTA: dynamic group sizes differ from target files")
    if result.get("snapshot_enabled")!=path["virtual_ab_declared"]:
        issues.append("OTA: snapshot policy differs from target files")
    if result.get("vabc_enabled") and not path["compression_declared"]:
        issues.append("OTA: undeclared snapshot compression")
    for key in ("device","sdk","incremental","fingerprint"):
        if not report.get(key) or report[key]!=result.get(key):
            issues.append("OTA: missing or mismatched "+key)

def packaged_trees(z, files, issues):
    """Inspect actual board descriptors inside target-files, including compressed ZIP entries."""
    result={"overlays_applied":False}
    for image,limit in (("vendor_boot",128 << 20),("dtbo",MAX_REGION)):
        path="IMAGES/"+image+".img"
        if path not in files:
            continue  # Already flagged by the required image checks.
        entry=z.getinfo(path)
        if (stat.S_IFMT(entry.external_attr >> 16) not in (0,stat.S_IFREG)
                or entry.flag_bits & 1 or entry.file_size>limit):
            issues.append("Unsupported board image: "+path)
            continue
        try:
            if image=="vendor_boot":
                with z.open(entry) as stream:
                    result["base"]=vendor_trees(stream)
            else:
                result["overlays"]=trees(z.read(entry))
        except ValueError as exc:
            issues.append(path+": "+str(exc))
    check_trees(result, issues)
    return result


def review(target, ota=None):
    """Report structural compatibility. No package extraction, key handling or trust decision."""
    issues=[]
    report={"product":"varden_dz432","physical_target":PHYSICAL_TARGET,"issues":issues,"usb_ready":False,
            "signature":"unverified","board_revision":"unverified","restore":"untested"}
    try:
        with ZipFile(target) as z:
            names={e.filename for e in z.infolist()}
            if len(names)!=len(z.infolist()):
                raise ValueError("Duplicate archive members")
            files={e.filename for e in z.infolist() if e.file_size and not e.is_dir()}
            if "META/misc_info.txt" not in files:
                raise ValueError("Missing target-files metadata. Not a complete Android build")
            misc=props(read_text(z,"META/misc_info.txt"))
            for k in ("ab_update","use_dynamic_partitions"):
                if misc.get(k)!="true":
                    issues.append(k+" not enabled")
            parts=read_text(z,"META/ab_partitions.txt").split()
            report["ab_partitions"]=parts
            report["return_path"]=review_return_path(z,files,misc,parts,issues)
            for part in IMAGES:
                if "IMAGES/"+part+".img" not in files:
                    issues.append("Missing image "+part)
                if part not in parts:
                    issues.append("Review partition absent from A/B list: "+part)
            report["board_trees"]=packaged_trees(z,files,issues)
            if "SYSTEM/build.prop" not in files:
                issues.append("Missing system build properties")
            properties={}
            for name in ("SYSTEM/build.prop","VENDOR/build.prop","PRODUCT/etc/build.prop",
                         "PRODUCT/build.prop","SYSTEM/product/etc/build.prop","SYSTEM/vendor/build.prop",
                         "ODM/etc/build.prop","VENDOR/odm/etc/build.prop","SYSTEM_EXT/etc/build.prop",
                         "SYSTEM/system_ext/etc/build.prop"):
                if name in files:
                    properties.update(props(read_text(z,name)))
            sdk=properties.get("ro.build.version.sdk",properties.get("ro.system.build.version.sdk"))
            arch=properties.get("ro.product.cpu.abilist",properties.get("ro.system.product.cpu.abilist",""))
            report["sdk"]=sdk
            report["abi"]=arch
            report["device"]=product_property(properties,"device")
            report["fingerprint"]=(properties.get("ro.build.fingerprint")
                                   or properties.get("ro.system.build.fingerprint"))
            report["incremental"]=(properties.get("ro.build.version.incremental")
                                   or properties.get("ro.system.build.version.incremental"))
            models={v for k,v in properties.items() if k in (
                "ro.product.model","ro.product.vendor.model","ro.product.product.model",
                "ro.product.system.model","ro.product.odm.model","ro.product.system_ext.model")}
            report["declared_models"]=sorted(models)
            report["model"]=product_property(properties,"model")
            if (report["model"] or "").strip().upper()!="DZ-432":
                issues.append("The reported product model does not identify DZ-432")
            if sdk!="31":
                issues.append("Android 12 API 31 required")
            if not any(a in ("armeabi-v7a","arm64-v8a") for a in arch.split(",")):
                issues.append("Missing ARM ABI")
            if properties.get("ro.varden.tv.version")!="0.11":
                issues.append("Missing Varden product property")
            installed={Path(n).name for n in files if re.match(
                r"^(?:SYSTEM|PRODUCT|SYSTEM_EXT|VENDOR)/(?:product/|system_ext/)?(?:priv-)?app/",n)}
            for app in ("VardenTVHome","VardenFirstRun","SystemUI"):
                if app+".apk" not in installed:
                    issues.append("Missing system component "+app)
            report["possible_other_homes"]=sorted(f for f in installed if re.fullmatch(
                r"(?:Launcher[23](?:QuickStep|Go)?|TvLauncher|LeanbackLauncher|AndroidTVLauncher)[.]apk",f,re.I))
            if report["possible_other_homes"]:
                issues.append("Check competing HOME handlers on the staged board")
            if "Provision.apk" in installed:
                issues.append("Competing Provision wizard")
            for path in ("SYSTEM/media/bootanimation.zip",
                         "SYSTEM/media/audio/notifications/VardenLight.ogg"):
                if path not in files:
                    issues.append("Missing "+path)
            for name in ICONS:
                if not any(root+"/media/audio/ui/"+name in files for root in ("PRODUCT","SYSTEM/product")):
                    issues.append("Missing "+name)
            drivers=report["drivers"]=vendor_files(z)
            check_driver_layout(drivers,report["return_path"],parts,files,issues)
            report["radio_modules"] = sorted({Path(n).name for n in drivers["binary_paths"]
                                               if n in files and "aic8800" in n.lower()})
            report["radio_firmware"] = {name+"/": value for name,value in drivers["radio"].items()
                if name in ("VENDOR/etc/firmware","SYSTEM/vendor/etc/firmware")}
            report["return_path"]["bootctl_present"]="SYSTEM/bin/bootctl" in files
            for prop,flag in (("ro.virtual_ab.enabled","virtual_ab_declared"),
                              ("ro.virtual_ab.compression.enabled","compression_declared")):
                value=properties.get(prop)
                if value is not None and (value not in ("true","false") or
                        (value=="true")!=report["return_path"][flag]):
                    issues.append("Inconsistent snapshot property: "+prop)
            report["stores_detected"] = sorted(f for f in installed if re.search(
                r"Phonesky|PlayStore|RuStore|Vending",f,re.IGNORECASE))
            for component,required in (
                ("VardenTVHome.apk",("AndroidManifest.xml","assets/index.html","assets/ui.js",
                                     "assets/intro/sound.webp","assets/sounds/VardenLight.ogg")),
                ("VardenFirstRun.apk",("AndroidManifest.xml","assets/intro/remote.webp",
                                     "assets/intro/clock.webp","assets/intro/done.webp")),
                ("media/bootanimation.zip",("desc.txt","part0/0000.png","part1/0107.png"))):
                try:
                    component_assets(z,files,component,required)
                except (ValueError,BadZipFile) as exc:
                    issues.append(component+" / "+str(exc))
        if ota is not None:
            match_update(report,ota)
    except (OSError,EOFError,ValueError,RuntimeError,KeyError,BadZipFile,NotImplementedError) as exc:
        issues.append(str(exc))
    return report

def build(root,output):
    if not (root/MODULE/MARKER).is_file():
        raise ValueError("Prepare a matching Android 12 board source tree first")
    output.mkdir(parents=True,exist_ok=False)
    subprocess.run(["bash",str(root/MODULE/"firmware/build.sh"),str(output)],cwd=root,check=True)
    files=list((output/"dist").glob("varden_dz432-target_files-*.zip"))
    if len(files)!=1:
        raise ValueError("Expected one fresh varden_dz432 target-files archive")
    target=files[0]
    ota=target.with_name(target.name.replace("-target_files-","-ota-",1))
    report=review(target,ota)
    report["target_files"]=target.name
    report["engineering_ota"]=ota.name
    (output/"inspection.json").write_text(json.dumps(report,indent=2)+"\n")
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for name in ("check","prepare","build"):
        cmd=sub.add_parser(name)
        cmd.add_argument("tree",type=Path)
        if name=="build":
            cmd.add_argument("new_output",type=Path)
        else:
            cmd.add_argument("--board-product",required=name=="prepare")
    inspect=sub.add_parser("inspect")
    inspect.add_argument("target_files",type=Path)
    inspect.add_argument("--ota",type=Path,help="Compare the accompanying full A/B update")
    args=parser.parse_args()
    if args.action=="inspect":
        result=review(args.target_files,args.ota)
    elif args.action=="check":
        result={"issues":inspect_source(args.tree.resolve(),args.board_product),"usb_ready":False}
    elif args.action=="prepare":
        prepare(args.tree.resolve(),args.board_product)
        result={"staged":True,"usb_ready":False}
    else:
        result=build(args.tree.resolve(),args.new_output.resolve())
    print(json.dumps(result,indent=2))
    return 2 if result.get("issues") else 0

if __name__=="__main__":
    try:
        sys.exit(main())
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(2)
