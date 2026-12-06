#!/usr/bin/env python3
"""Verify compiled Image IKCFG against Xiaomi vendor_ramdisk/dlkm module constraints."""

import argparse
import gzip
import re
import sys
from pathlib import Path


def extract_ikcfg(image_path: Path) -> dict[str, str]:
    data = image_path.read_bytes()
    start = data.find(b"IKCFG_ST")
    if start < 0:
        raise SystemExit(f"IKCFG_ST not found in {image_path}")
    end = data.find(b"IKCFG_ED", start + 8)
    if end < 0:
        raise SystemExit(f"IKCFG_ED not found in {image_path}")
    raw = gzip.decompress(data[start + 8 : end]).decode("utf-8", errors="replace")
    cfg: dict[str, str] = {}
    for line in raw.splitlines():
        if line.startswith("CONFIG_"):
            k, v = line.split("=", 1)
            cfg[k] = v
        elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
            cfg[line[2:-11]] = "n"
    return cfg


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("--expect-ksu", default="true")
    parser.add_argument("--expect-susfs", default="true")
    parser.add_argument("--expect-kpm", default="false")
    parser.add_argument("--expect-release", default="")
    parser.add_argument("--check-drm-clones", default="false")
    args = parser.parse_args()

    raw_bytes = args.image.read_bytes()
    cfg = extract_ikcfg(args.image)
    errors: list[str] = []

    m_ver = re.search(rb"Linux version ([0-9]+\.[0-9]+\.[0-9]+[^\s]*)\s", raw_bytes)
    actual_rel = m_ver.group(1).decode("utf-8", errors="replace") if m_ver else ""
    if args.expect_release and actual_rel != args.expect_release:
        errors.append(
            f"Expected UTS_RELEASE '{args.expect_release}', got '{actual_rel or 'missing'}'"
        )

    # Xiaomi vendor_ramdisk/modules.load loads zsmalloc.ko and zram.ko in first_stage_init;
    # built-in =y causes -ENOEXEC duplicate symbol errors and fatal init abort on user builds.
    for mod_sym in ("CONFIG_ZSMALLOC", "CONFIG_ZRAM", "CONFIG_NETFS_SUPPORT"):
        if cfg.get(mod_sym) == "y":
            errors.append(f"{mod_sym}=y collides with Xiaomi vendor_ramdisk/dlkm .ko modules (must stay m or unset)")

    if args.expect_ksu.lower() == "true" and cfg.get("CONFIG_KSU") != "y":
        errors.append(f"Expected CONFIG_KSU=y, got {cfg.get('CONFIG_KSU')}")
    if args.expect_susfs.lower() == "true" and cfg.get("CONFIG_KSU_SUSFS") != "y":
        errors.append(f"Expected CONFIG_KSU_SUSFS=y, got {cfg.get('CONFIG_KSU_SUSFS')}")
    if args.expect_kpm.lower() == "true":
        if cfg.get("CONFIG_KPM") != "y":
            errors.append(f"Expected CONFIG_KPM=y, got {cfg.get('CONFIG_KPM')}")
        if cfg.get("CONFIG_KERNELPATCH_MODULE") != "y":
            errors.append(
                f"Expected built-in KPM runtime CONFIG_KERNELPATCH_MODULE=y, got {cfg.get('CONFIG_KERNELPATCH_MODULE')}"
            )
        if cfg.get("CONFIG_KPM_DEBUG_MISC") == "y":
            errors.append("CONFIG_KPM_DEBUG_MISC=y must not be enabled in production builds")

    if args.check_drm_clones.lower() == "true" and b"failed valid clone check" in raw_bytes:
        errors.append("drm_atomic_check_valid_clones() is still active in 6.1 Image (breaks zorn CRTC 203 modeset)")

    print(
        f"IKCFG verified ({len(cfg)} entries): "
        f"KSU={cfg.get('CONFIG_KSU')} SUSFS={cfg.get('CONFIG_KSU_SUSFS')} "
        f"KPM={cfg.get('CONFIG_KPM')} KPM_HOST={cfg.get('CONFIG_KERNELPATCH_MODULE')} "
        f"ZRAM={cfg.get('CONFIG_ZRAM')} ZSMALLOC={cfg.get('CONFIG_ZSMALLOC')} "
        f"NETFS={cfg.get('CONFIG_NETFS_SUPPORT')}"
    )
    if errors:
        for err in errors:
            print(f"::error::{err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
