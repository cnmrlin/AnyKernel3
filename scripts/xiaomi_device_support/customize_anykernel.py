#!/usr/bin/env python3
"""Generate AnyKernel3 configuration for maintained Xiaomi SM8450-SM8850 devices.

- SM8650 (6.1), SM8750 (6.6), SM8850 (6.12) use official GKI kernels and support
  both PixelOS (AOSP) and Xiaomi HyperOS (where system/vendor report missi/mivendor
  and earlier HyperOS releases run older GKI sublevels on the same KMI branch).
- SM8450 (5.10) and SM8550 (5.15) use OSS custom kernels for PixelOS only and
  enforce exact sublevel + vermagic matching.
"""

import argparse
from pathlib import Path

NAMED_GROUPS = {
    "sm4450": {
        "platform": "SM4450 (PixelOS / HyperOS)",
        "devices": ["flame", "blaze", "breeze"],
        "models": "Redmi 14R 5G / 14C 5G / POCO M7 5G / Note 13R / Redmi 13 5G / POCO M6 Plus 5G",
        "board_platform": "parrot",
        "nomte": False,
        "kmi_tag": "android15-8",
        "expected_release": "",
    },
    "sm8450": {
        "platform": "SM8450 (PixelOS)",
        "devices": ["zeus", "diting", "mondrian"],
        "models": "Xiaomi 12 Pro / Redmi K50 Ultra / Redmi K60",
        "nomte": False,
        "kmi_tag": "",
        "expected_release": "5.10.269-gki-9-00003-gd71fd424f497-ab14313284",
    },
    "sm8550-main": {
        "platform": "SM8550 (PixelOS)",
        "devices": ["fuxi", "nuwa", "socrates"],
        "models": "Xiaomi 13 / 13 Pro / Redmi K60 Pro",
        "nomte": False,
        "kmi_tag": "",
        "expected_release": "5.15.223-android13-8-00021-g0ac68f6e70d9-ab13729987",
    },
    "sm8550-vermeer": {
        "platform": "SM8550 vermeer (PixelOS)",
        "devices": ["vermeer"],
        "models": "Redmi K70",
        "nomte": False,
        "kmi_tag": "",
        "expected_release": "5.15.223-android13-8-00021-g0ac68f6e70d9-ab13729987",
    },
    "sm8650-os4": {
        "platform": "SM8650 (PixelOS / HyperOS)",
        "devices": ["shennong", "houji", "aurora", "zorn", "manet"],
        "models": "Xiaomi 14 Pro / 14 / 14 Ultra / REDMI K80 / K70 Pro",
        "board_platform": "pineapple",
        "nomte": False,
        "kmi_tag": "android14-11",
        "expected_release": "",
    },
    "sm8650-os3": {
        "platform": "SM8650 6.1.138 (PixelOS / HyperOS 2-3)",
        "devices": ["manet", "shennong", "houji", "aurora", "zorn"],
        "models": "Redmi K70 Pro / SM8650 (<=6.1.138)",
        "board_platform": "pineapple",
        "nomte": False,
        "kmi_tag": "android14-11",
        "expected_release": "",
    },
    "sm8750": {
        "platform": "SM8750 (PixelOS / HyperOS)",
        "devices": ["dada", "haotian", "warsaw", "warsaw_y"],
        "models": "Xiaomi 15 / 15 Pro / REDMI K90 Ultra / K100",
        "board_platform": "sun",
        "nomte": True,
        "kmi_tag": "android15-8",
        "expected_release": "",
    },
    "sm8850": {
        "platform": "SM8850 (PixelOS / HyperOS)",
        "devices": ["popsicle", "pandora", "pudding", "nezha", "myron"],
        "models": "Xiaomi 17 Pro Max / 17 Pro / 17 / 17 Ultra / REDMI K90 Pro Max",
        "board_platform": "canoe",
        "nomte": False,
        "kmi_tag": "android16-6",
        "expected_release": "",
    },
}

DEFAULT_BY_VERSION = {
    ("android12", "5.10", "269"): "sm8450",
    ("android13", "5.15", "223"): "sm8550-main",
    ("android14", "6.1", "157"): "sm8650-os4",
    ("android14", "6.1", "138"): "sm8650-os3",
    ("android15", "6.6", "118"): "sm8750",
    ("android16", "6.12", "69"): "sm8850",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--anykernel-dir", required=True)
    parser.add_argument("--android-version", required=True)
    parser.add_argument("--kernel-version", required=True)
    parser.add_argument("--sub-level", required=True)
    parser.add_argument("--ksu-variant", required=True)
    parser.add_argument("--ksu-mode", default="关闭")
    parser.add_argument("--device-check", default="true")
    parser.add_argument("--device-group", default="")
    parser.add_argument("--expected-release", default="")
    args = parser.parse_args()

    ak_dir = Path(args.anykernel_dir)
    ak_sh = ak_dir / "anykernel.sh"
    if not ak_sh.is_file():
        raise SystemExit(f"Missing {ak_sh}")

    group_id = args.device_group or DEFAULT_BY_VERSION.get(
        (args.android_version, args.kernel_version, args.sub_level), ""
    )
    group = NAMED_GROUPS.get(group_id)
    enable_check = args.device_check.lower() == "true" and bool(group)

    if group:
        platform = group["platform"]
        devices = group["devices"]
        models = group["models"]
        board_platform = group.get("board_platform", "")
        nomte = group["nomte"]
        kmi_tag = group.get("kmi_tag", "")
        expected_rel = args.expected_release or group.get("expected_release", "")
    else:
        platform = f"{args.android_version}-{args.kernel_version}"
        devices = []
        models = "Generic GKI"
        board_platform = ""
        nomte = args.kernel_version == "6.6"
        kmi_tag = ""
        expected_rel = args.expected_release

    full_kver = f"{args.kernel_version}.{args.sub_level}"
    dev_lines = "\n".join(f"device.name{i}={d}" for i, d in enumerate(devices, 1))
    if not dev_lines:
        dev_lines = "device.name1="

    device_guard = ""
    if enable_check and devices:
        dev_pattern = "|".join(devices)
        dev_csv = ", ".join(devices)
        # HyperOS sets system=missi and vendor=mivendor; real codename lives in
        # ro.product.odm.device / ro.boot.hwname / androidboot.hwname.
        device_guard = f"""
normalize_codename() {{
  case "$1" in
    zornin) echo "zorn" ;;
    houjiin) echo "houji" ;;
    aurorain) echo "aurora" ;;
    manetin) echo "manet" ;;
    warsaw_y|warsawy|warsawin) echo "warsaw" ;;
    dadain) echo "dada" ;;
    puddingin) echo "pudding" ;;
    nezhain) echo "nezha" ;;
    myronin) echo "myron" ;;
    zeusin) echo "zeus" ;;
    ditingin) echo "diting" ;;
    mondrianin) echo "mondrian" ;;
    fuxiin) echo "fuxi" ;;
    nuwain) echo "nuwa" ;;
    vermeerin) echo "vermeer" ;;
    flame_*|flamein) echo "flame" ;;
    blaze_*|blazein) echo "blaze" ;;
    breeze_*|breezein) echo "breeze" ;;
    *) echo "$1" ;;
  esac
}}

detected_raw=""
matched_dev=""
boot_hwname=""
if [ -r /proc/bootconfig ]; then
  boot_hwname=$(sed -n 's/.*androidboot\\.hwname[[:space:]]*=[[:space:]]*"\\([^"]*\\)".*/\\1/p' /proc/bootconfig 2>/dev/null | head -n1)
fi
if [ -z "$boot_hwname" ] && [ -r /proc/cmdline ]; then
  boot_hwname=$(sed -n 's/.*androidboot\\.hwname=\\([^[:space:]]*\\).*/\\1/p' /proc/cmdline 2>/dev/null | head -n1)
fi
odm_file_dev=""
if [ -r /odm/etc/build.prop ]; then
  odm_file_dev=$(sed -n 's/^ro\\.product\\.odm\\.device=//p' /odm/etc/build.prop 2>/dev/null | head -n1)
fi

for raw_cand in \\
  "$(getprop ro.product.odm.device 2>/dev/null)" \\
  "$(getprop ro.boot.hwname 2>/dev/null)" \\
  "$boot_hwname" \\
  "$odm_file_dev" \\
  "$(getprop ro.product.vendor_dlkm.device 2>/dev/null)" \\
  "$(getprop ro.product.system_dlkm.device 2>/dev/null)" \\
  "$(getprop ro.product.vendor.device 2>/dev/null)" \\
  "$(getprop ro.vendor.product.device 2>/dev/null)" \\
  "$(getprop ro.product.device 2>/dev/null)" \\
  "$(getprop ro.build.product 2>/dev/null)"; do
  cand=$(echo "$raw_cand" | tr '[:upper:]' '[:lower:]' | tr -d '\\r\\n ')
  case "$cand" in
    ""|missi|mivendor|qssi|qssi_64|mainline|generic*|pineapple|sun|canoe|kalama|taro|parrot|ravelin)
      continue
      ;;
  esac
  [ -n "$detected_raw" ] || detected_raw="$cand"
  norm=$(normalize_codename "$cand")
  case "$norm" in
    {dev_pattern})
      matched_dev="$norm"
      break
      ;;
  esac
done

if [ -z "$matched_dev" ] && [ -n "{board_platform}" ]; then
  soc_plat=$(getprop ro.board.platform 2>/dev/null | tr '[:upper:]' '[:lower:]' | tr -d '\\r\\n ')
  mfg=$(getprop ro.product.odm.manufacturer 2>/dev/null)
  [ -n "$mfg" ] || mfg=$(getprop ro.product.vendor.manufacturer 2>/dev/null)
  [ -n "$mfg" ] || mfg=$(getprop ro.product.manufacturer 2>/dev/null)
  mfg=$(echo "$mfg" | tr '[:upper:]' '[:lower:]' | tr -d '\\r\\n ')
  if [ "$soc_plat" = "{board_platform}" ] && [ "$mfg" = "xiaomi" ]; then
    matched_dev="${{detected_raw:-{board_platform}}}"
  fi
fi

if [ -z "$matched_dev" ]; then
  abort "  ! Unsupported device (${{detected_raw:-unknown}}); expected: {dev_csv}. Aborting."
fi
ui_print "  Detected Device : $matched_dev"
"""

    lkm_cleanup_block = ""
    if args.ksu_mode != "禁用KSU":
        lkm_cleanup_block = """
for cand_blk in "/dev/block/by-name/init_boot$SLOT" "/dev/block/bootdevice/by-name/init_boot$SLOT"; do
  if [ -b "$cand_blk" ]; then
    init_boot_blk="$cand_blk"
    break
  fi
done
if [ -n "$init_boot_blk" ] && grep -aq "kernelsu.ko" "$init_boot_blk" 2>/dev/null; then
  ui_print "  ! Legacy LKM kernelsu.ko found in init_boot$SLOT; cleaning..."
  ib_tmp="$AKHOME/init_boot_clean"
  rm -rf "$ib_tmp"
  mkdir -p "$ib_tmp"
  if dd if="$init_boot_blk" of="$ib_tmp/init_boot.img" bs=1048576 2>/dev/null \\
    && (cd "$ib_tmp" && magiskboot unpack init_boot.img >/dev/null 2>&1) \\
    && [ -f "$ib_tmp/ramdisk.cpio" ] \\
    && (cd "$ib_tmp" && magiskboot cpio ramdisk.cpio "exists kernelsu.ko" >/dev/null 2>&1) \\
    && (cd "$ib_tmp" && magiskboot cpio ramdisk.cpio "exists init.real" >/dev/null 2>&1); then
    (
      cd "$ib_tmp" || exit 1
      magiskboot cpio ramdisk.cpio "mv init.real init" "rm kernelsu.ko" >/dev/null 2>&1 || exit 1
      magiskboot cpio ramdisk.cpio "rm ksu_config" >/dev/null 2>&1 || true
      magiskboot cpio ramdisk.cpio "rm ksu_block_modules" >/dev/null 2>&1 || true
      magiskboot repack init_boot.img init_boot-new.img >/dev/null 2>&1 || exit 1
    )
    if [ -s "$ib_tmp/init_boot-new.img" ] \\
      && [ "$(wc -c < "$ib_tmp/init_boot-new.img")" -le "$(wc -c < "$ib_tmp/init_boot.img")" ]; then
      blockdev --setrw "$init_boot_blk" 2>/dev/null || true
      if dd if="$ib_tmp/init_boot-new.img" of="$init_boot_blk" bs=1048576 2>/dev/null; then
        ui_print "  + Cleaned legacy LKM kernelsu.ko from init_boot$SLOT."
      else
        ui_print "  ! Warning: could not write cleaned init_boot$SLOT; flash stock init_boot if boot hangs."
      fi
    fi
  else
    ui_print "  ! Notice: LKM marker detected in init_boot$SLOT; restoring stock init_boot is recommended."
  fi
  cd "$AKHOME"
  rm -rf "$ib_tmp"
fi
"""

    if expected_rel:
        # OSS custom kernel (SM8450 / SM8550): PixelOS only, enforce exact sublevel + vermagic.
        rel_check = ""
        if enable_check:
            rel_check = f"""
case "$boot_release" in
  {expected_rel}*) ;;
  *)
    abort "  ! Vermagic mismatch: boot has $boot_release, package requires {expected_rel} (PixelOS only). Aborting."
    ;;
esac"""
        version_guard = f"""case "$boot_kver" in
  {full_kver}) ;;
  {args.kernel_version}.*)
    abort "  ! Sublevel mismatch: boot has $boot_kver, package is {full_kver}. Aborting."
    ;;
  *)
    abort "  ! Kernel branch mismatch: boot has $boot_kver, package is {full_kver}. Aborting."
    ;;
esac{rel_check}
"""
    else:
        # Official GKI kernel (SM8650 6.1 / SM8750 6.6 / SM8850 6.12):
        # Support both PixelOS and HyperOS across <= target sublevel on the same KMI.
        kmi_check = ""
        if kmi_tag and enable_check:
            kmi_check = f"""
if echo "$boot_release" | grep -q -- "-android"; then
  case "$boot_release" in
    *-{kmi_tag}*) ;;
    *)
      abort "  ! KMI mismatch: boot has $boot_release, package requires -{kmi_tag}. Aborting."
      ;;
  esac
fi"""
        version_guard = f"""case "$boot_kver" in
  {args.kernel_version}.*)
    boot_sub=$(echo "$boot_kver" | cut -d. -f3)
    case "$boot_sub" in
      ''|*[!0-9]*)
        abort "  ! Invalid kernel sublevel in $boot_kver. Aborting."
        ;;
    esac
    if [ "$boot_sub" -gt {args.sub_level} ]; then
      abort "  ! Kernel downgrade blocked: boot has $boot_kver, package is {full_kver}. Aborting."
    elif [ "$boot_sub" -lt {args.sub_level} ]; then
      ui_print "  GKI Upgrade     : $boot_kver -> {full_kver}"
    fi
    ;;
  *)
    abort "  ! Kernel branch mismatch: boot has $boot_kver, package is {full_kver}. Aborting."
    ;;
esac{kmi_check}
"""

    # Modify $SPLITIMG/ramdisk.cpio in-place via `magiskboot cpio` and use `flash_boot`
    # instead of `unpack_ramdisk` + `write_boot`: upstream SukiSU-Nova (5.15+) ships
    # `magiskboot` misnamed as `assets/5_15+-mkbootfs` -> `$BIN/mkbootfs`, causing
    # `repack_ramdisk()` (`mkbootfs $RAMDISK`) to fail with exit 1 ("Repacking ramdisk
    # failed. Aborting..."), and `/data` (`nodev`) cannot extract char nodes (`dev/console`).
    boot_ramdisk_lkm_block = """if [ -f "$SPLITIMG/ramdisk.cpio" ]; then
  mv -f "$SPLITIMG/ramdisk.cpio" "$AKHOME/ramdisk-new.cpio"
fi
flash_boot"""
    if args.ksu_mode != "禁用KSU":
        boot_ramdisk_lkm_block = """if [ -f "$SPLITIMG/ramdisk.cpio" ]; then
  if (cd "$SPLITIMG" && magiskboot cpio ramdisk.cpio "exists kernelsu.ko" >/dev/null 2>&1); then
    if (cd "$SPLITIMG" && magiskboot cpio ramdisk.cpio "exists init.real" >/dev/null 2>&1); then
      ui_print "  ! Legacy LKM kernelsu.ko found in boot$SLOT ramdisk; restoring init.real..."
      (
        cd "$SPLITIMG" || exit 1
        magiskboot cpio ramdisk.cpio "mv init.real init" "rm kernelsu.ko" >/dev/null 2>&1 || exit 1
        magiskboot cpio ramdisk.cpio "rm ksu_config" >/dev/null 2>&1 || true
        magiskboot cpio ramdisk.cpio "rm kernelsu_boot.sha1" >/dev/null 2>&1 || true
        magiskboot cpio ramdisk.cpio "rm ksu_block_modules" >/dev/null 2>&1 || true
      ) || abort "  ! Failed to clean LKM from boot$SLOT ramdisk. Aborting."
      ui_print "  + Cleaned legacy LKM kernelsu.ko from boot$SLOT ramdisk."
    elif ! (cd "$SPLITIMG" && magiskboot cpio ramdisk.cpio "exists first_stage_ramdisk" >/dev/null 2>&1) \\
      && ! (cd "$SPLITIMG" && magiskboot cpio ramdisk.cpio "exists system" >/dev/null 2>&1); then
      rm -f "$SPLITIMG"/ramdisk.cpio* "$AKHOME"/ramdisk-new.cpio*
      ui_print "  + Cleaned synthetic LKM ramdisk from boot$SLOT (restored ramdisk_size=0)."
    fi
  fi
  if [ -f "$SPLITIMG/ramdisk.cpio" ]; then
    mv -f "$SPLITIMG/ramdisk.cpio" "$AKHOME/ramdisk-new.cpio"
  fi
fi
flash_boot"""

    nomte_block = ""
    if nomte:
        # Must run after split_boot so $SPLITIMG/header exists.
        nomte_block = """
# Disable MTE on 6.6 HyperOS/OS4 bootloaders (fixes warsaw/SM8750 boot-logo hang)
patch_cmdline arm64.nomte arm64.nomte
"""

    # Set do.devicecheck=0 in properties() so WildKernels update-binary does not
    # reject Xiaomi HyperOS where ro.product.{system,vendor}.device are missi/mivendor;
    # codename enforcement runs in anykernel.sh via device_guard above.
    script = f"""### AnyKernel3 Ramdisk Mod Script
## osm0sis @ xda-developers

properties() {{ '
kernel.string={args.ksu_variant} {full_kver} for Xiaomi {platform}
do.devicecheck=0
do.modules=0
do.systemless=0
do.cleanup=1
do.cleanuponabort=1
do.check_boot_version=0
{dev_lines}
supported.versions=
supported.patchlevels=
supported.vendorpatchlevels=
keycheck.timeout=10
'; }}

block=boot
is_slot_device=1
slot_select=active
ramdisk_compression=auto
patch_vbmeta_flag=auto
no_magisk_check=1

. tools/ak3-core.sh

ui_print " "
ui_print "  Target Platform : Xiaomi {platform} ({models})"
ui_print "  Target Kernel   : {full_kver}"
ui_print "  Active Slot     : $SLOT ($BLOCK)"
{device_guard}{lkm_cleanup_block}
split_boot

boot_release=""
if [ -f "$SPLITIMG/kernel" ]; then
  boot_release=$(grep -aoE 'Linux version [0-9]+\\.[0-9]+\\.[0-9]+[^ ]*' "$SPLITIMG/kernel" 2>/dev/null | head -n1 | awk '{{print $3}}')
  if [ -z "$boot_release" ] && magiskboot decompress "$SPLITIMG/kernel" "$SPLITIMG/kernel.raw" >/dev/null 2>&1; then
    boot_release=$(grep -aoE 'Linux version [0-9]+\\.[0-9]+\\.[0-9]+[^ ]*' "$SPLITIMG/kernel.raw" 2>/dev/null | head -n1 | awk '{{print $3}}')
    rm -f "$SPLITIMG/kernel.raw"
  fi
fi
[ -n "$boot_release" ] || boot_release=$(awk '{{print $3}}' /proc/version)
boot_kver=$(echo "$boot_release" | cut -d- -f1)
ui_print "  Current Boot    : $boot_release"

{version_guard}{nomte_block}{boot_ramdisk_lkm_block}

ui_print " "
ui_print "  Done! Flashed {args.ksu_variant} {full_kver} to boot$SLOT."
ui_print " "
"""
    ak_sh.write_text(script, encoding="utf-8", newline="\n")
    banner = ak_dir / "banner"
    banner.write_text(
        f"Xiaomi {platform} AnyKernel3 ({full_kver})\nModels: {models}\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"Configured AnyKernel3 for Xiaomi {platform}: "
        f"{', '.join(devices) or 'generic'} (check={enable_check}, nomte={nomte}, "
        f"kmi={kmi_tag or 'any'}, rel={expected_rel or 'gki-compat'})"
    )


if __name__ == "__main__":
    main()
