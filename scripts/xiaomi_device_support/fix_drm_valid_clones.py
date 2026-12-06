#!/usr/bin/env python3
"""Bypass upstream 6.1.141+ drm_atomic_check_valid_clones() for Xiaomi zorn.

Upstream commit 41b4b11da021 ("drm: Add valid clones check", backported in
6.1.141) rejects non-reciprocal encoder possible_clones masks in
drm_atomic_helper_check_modeset(). On REDMI K80 (zorn), prebuilt msm_drm.ko
attaches DSI + Virtual encoders (mask 0x6) to CRTC 203 without reciprocal
possible_clones, causing modeset commits to fail with -EINVAL (-22).
"""

import re
import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {sys.argv[0]} <drivers/gpu/drm/drm_atomic_helper.c>")

    target = Path(sys.argv[1])
    if not target.is_file():
        raise SystemExit(f"Missing {target}")

    src = target.read_text(encoding="utf-8")
    if "drm_atomic_check_valid_clones" not in src:
        print("drm_atomic_check_valid_clones not present (sublevel < 141), skipping.")
        return

    sig_re = re.compile(
        r"static\s+int\s+drm_atomic_check_valid_clones\s*\([^)]*\)\s*\{",
        re.MULTILINE,
    )
    m = sig_re.search(src)
    if not m:
        raise SystemExit("Found drm_atomic_check_valid_clones reference but failed to match definition")

    brace_start = src.index("{", m.start())
    depth = 0
    end_idx = -1
    for idx in range(brace_start, len(src)):
        ch = src[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end_idx = idx + 1
                break

    if end_idx < 0:
        raise SystemExit("Unbalanced braces in drm_atomic_check_valid_clones()")

    replacement = (
        src[m.start() : brace_start]
        + "{\n\t(void)state;\n\t(void)crtc;\n\treturn 0;\n}"
    )
    patched = src[: m.start()] + replacement + src[end_idx:]
    if "failed valid clone check" in patched:
        raise SystemExit("drm_atomic_check_valid_clones replacement left residual clone check")

    target.write_text(patched, encoding="utf-8", newline="\n")
    print(f"Patched drm_atomic_check_valid_clones() -> return 0 in {target}")


if __name__ == "__main__":
    main()
