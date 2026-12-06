#!/usr/bin/env python3
"""Generate AnyKernel3 configuration for maintained Xiaomi SM8450-SM8850 devices."""

import argparse
from pathlib import Path

NAMED_GROUPS = {
    "sm8450": {
        "platform": "SM8450",
        "devices": ["zeus", "diting", "mondrian"],
        "models": "Xiaomi 12 Pro / Redmi K50 Ultra / Redmi K60",
        "nomte": False,
        "expected_release": "5.10.269-gki-9-00003-gd71fd424f497-ab14313284",
    },
    "sm8550-main": {
        "platform": "SM8550",
        "devices": ["fuxi", "nuwa", "socrates"],
        "models": "Xiaomi 13 / 13 Pro / Redmi K60 Pro",
        "nomte": False,
        "expected_release": "5.15.223-android13-8-00021-g0ac68f6e70d9-ab13729987",
    },
    "sm8550-vermeer": {
        "platform": "SM8550 (vermeer)",
        "devices": ["vermeer"],
        "models": "Redmi K70",
        "nomte": False,
        "expected_release": "5.15.223-android13-8-00021-g0ac68f6e70d9-ab13729987",
    },
    "sm8650-os4": {
        "platform": "SM8650 (OS4)",
        "devices": ["shennong", "houji", "aurora", "zorn"],
        "models": "Xiaomi 14 Pro / 14 / 14 Ultra / REDMI K80",
        "nomte": False,
        "expected_release": "",
    },
    "sm8650-os3": {
        "platform": "SM8650 (OS3)",
        "devices": ["manet"],
        "models": "Redmi K70 Pro",
        "nomte": False,
        "expected_release": "",
    },
    "sm8750": {
        "platform": "SM8750",
        "devices": ["dada", "haotian", "warsaw", "warsawy"],
        "models": "Xiaomi 15 / 15 Pro / REDMI K90 Ultra",
        "nomte": True,
        "expected_release": "",
    },
    "sm8850": {
        "platform": "SM8850",
        "devices": ["popsicle", "pandora", "pudding", "myron"],
        "models": "Xiaomi 17 Pro Max / 17 Pro / 17 / 17 Ultra",
        "nomte": False,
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
    do_check = "1" if args.device_check.lower() == "true" and group else "0"

    if group:
        platform = group["platform"]
        devices = group["devices"]
        models = group["models"]
        nomte = group["nomte"]
        expected_rel = args.expected_release or group.get("expected_release", "")
    else:
        platform = f"{args.android_version}-{args.kernel_version}"
        devices = []
        models = "Generic GKI"
        nomte = args.kernel_version == "6.6"
        expected_rel = args.expected_release

    full_kver = f"{args.kernel_version}.{args.sub_level}"
    dev_lines = "\n".join(f"device.name{i}={d}" for i, d in enumerate(devices, 1))
    if not dev_lines:
        dev_lines = "device.name1="

    nomte_block = ""
    if nomte:
        # Must run after split_boot so $SPLITIMG/header exists.
        nomte_block = """
# Disable MTE on 6.6 HyperOS/OS4 bootloaders (fixes warsaw/SM8750 boot-logo hang)
patch_cmdline arm64.nomte arm64.nomte
"""

    release_guard = ""
    if expected_rel and do_check == "1":
        release_guard = f"""
case "$boot_release" in
  {expected_rel}*) ;;
  *)
    abort "  ! Vermagic mismatch: boot has $boot_release, package requires {expected_rel}. Aborting."
    ;;
esac
"""

    script = f"""### AnyKernel3 Ramdisk Mod Script
## osm0sis @ xda-developers

properties() {{ '
kernel.string={args.ksu_variant} {full_kver} for Xiaomi {platform}
do.devicecheck={do_check}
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

init_boot_blk="/dev/block/by-name/init_boot$SLOT"
if [ -b "$init_boot_blk" ] && grep -aq "kernelsu.ko" "$init_boot_blk" 2>/dev/null; then
  ui_print "  ! Notice: LKM kernelsu.ko detected in init_boot$SLOT."
  ui_print "    Built-in KSU will block duplicate LKM load, restoring stock init_boot is recommended."
fi

split_boot

boot_release=""
if [ -f "$SPLITIMG/kernel" ]; then
  boot_release=$(grep -aoE 'Linux version [0-9]+\\.[0-9]+\\.[0-9]+[^ ]*' "$SPLITIMG/kernel" 2>/dev/null | head -n1 | awk '{{print $3}}')
fi
[ -n "$boot_release" ] || boot_release=$(awk '{{print $3}}' /proc/version)
boot_kver=$(echo "$boot_release" | cut -d- -f1)
ui_print "  Current Boot    : $boot_release"

case "$boot_kver" in
  {full_kver}) ;;
  {args.kernel_version}.*)
    abort "  ! Sublevel mismatch: boot has $boot_kver, package is {full_kver}. Aborting."
    ;;
  *)
    abort "  ! Kernel branch mismatch: boot has $boot_kver, package is {full_kver}. Aborting."
    ;;
esac
{release_guard}{nomte_block}if [ -f "$SPLITIMG/ramdisk.cpio" ]; then
  unpack_ramdisk
  write_boot
else
  flash_boot
fi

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
        f"{', '.join(devices) or 'generic'} (check={do_check}, nomte={nomte}, rel={expected_rel or 'any'})"
    )


if __name__ == "__main__":
    main()
