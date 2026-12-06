#!/usr/bin/env python3
"""Generate AnyKernel3 configuration for maintained Xiaomi SM8650/SM8750/SM8850 devices."""

import argparse
from pathlib import Path

DEVICE_GROUPS = {
    ("android14", "6.1", "157"): {
        "platform": "SM8650 (OS4)",
        "devices": ["shennong", "houji", "aurora", "zorn"],
        "models": "Xiaomi 14 Pro / 14 / 14 Ultra / REDMI K80",
        "nomte": False,
    },
    ("android14", "6.1", "138"): {
        "platform": "SM8650 (OS3)",
        "devices": ["manet"],
        "models": "Redmi K70 Pro",
        "nomte": False,
    },
    ("android15", "6.6", "118"): {
        "platform": "SM8750",
        "devices": ["dada", "haotian", "warsaw", "warsawy"],
        "models": "Xiaomi 15 / 15 Pro / REDMI K90 Ultra",
        "nomte": True,
    },
    ("android16", "6.12", "69"): {
        "platform": "SM8850",
        "devices": ["popsicle", "pandora", "pudding", "myron"],
        "models": "Xiaomi 17 Pro Max / 17 Pro / 17 / 17 Ultra",
        "nomte": False,
    },
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--anykernel-dir", required=True)
    parser.add_argument("--android-version", required=True)
    parser.add_argument("--kernel-version", required=True)
    parser.add_argument("--sub-level", required=True)
    parser.add_argument("--ksu-variant", required=True)
    parser.add_argument("--device-check", default="true")
    args = parser.parse_args()

    ak_dir = Path(args.anykernel_dir)
    ak_sh = ak_dir / "anykernel.sh"
    if not ak_sh.is_file():
        raise SystemExit(f"Missing {ak_sh}")

    key = (args.android_version, args.kernel_version, args.sub_level)
    group = DEVICE_GROUPS.get(key)
    do_check = "1" if args.device_check.lower() == "true" and group else "0"

    if group:
        platform = group["platform"]
        devices = group["devices"]
        models = group["models"]
        nomte = group["nomte"]
    else:
        platform = f"{args.android_version}-{args.kernel_version}"
        devices = []
        models = "Generic GKI"
        nomte = args.kernel_version == "6.6"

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

    script = f"""### AnyKernel3 Ramdisk Mod Script
## osm0sis @ xda-developers

properties() {{ '
kernel.string={args.ksu_variant} GKI {full_kver} for Xiaomi {platform}
do.devicecheck={do_check}
do.modules=0
do.systemless=0
do.cleanup=1
do.cleanuponabort=0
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

running_kver=$(awk '{{print $3}}' /proc/version | cut -d- -f1)
ui_print " "
ui_print "  Target Platform : Xiaomi {platform} ({models})"
ui_print "  Target Kernel   : {full_kver}"
ui_print "  Running Kernel  : $running_kver"
ui_print "  Active Slot     : $SLOT ($BLOCK)"

case "$running_kver" in
  {full_kver}) ;;
  {args.kernel_version}.*)
    abort "  ! Sublevel mismatch: running $running_kver, package is {full_kver}. Aborting."
    ;;
  *)
    abort "  ! Kernel branch mismatch: running $running_kver, package is {full_kver}. Aborting."
    ;;
esac

init_boot_blk="/dev/block/by-name/init_boot$SLOT"
if [ -b "$init_boot_blk" ] && grep -aq "kernelsu.ko" "$init_boot_blk" 2>/dev/null; then
  ui_print "  ! Notice: LKM kernelsu.ko detected in init_boot$SLOT."
  ui_print "    Built-in KSU will block duplicate LKM load, restoring stock init_boot is recommended."
fi

split_boot
{nomte_block}if [ -f "$SPLITIMG/ramdisk.cpio" ]; then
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
    print(f"Configured AnyKernel3 for Xiaomi {platform}: {', '.join(devices) or 'generic'} (check={do_check}, nomte={nomte})")


if __name__ == "__main__":
    main()
