#!/usr/bin/env python3
"""Reserve a static-call LSM slot for Baseband-guard on Linux 6.12+."""

import re
import sys
from pathlib import Path

SLOT_BLOCK = """#if IS_ENABLED(CONFIG_BBG)
#define BBG_ENABLED 1,
#else
#define BBG_ENABLED
#endif

"""


def max_lsm_definition(text: str) -> tuple[int, int, str]:
    m = re.search(r"^#define[ \t]+MAX_LSM_COUNT\b", text, re.M)
    if not m:
        raise ValueError("MAX_LSM_COUNT definition not found")
    lines = iter(text[m.start() :].splitlines(keepends=True))
    defn = next(lines)
    while defn.rstrip().endswith("\\"):
        defn += next(lines)
    return m.start(), m.start() + len(defn), defn


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: reserve_lsm_slot.py <include/linux/lsm_count.h>")
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"lsm_count.h not present ({path}), skip BBG slot reservation")
        return

    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    if "BBG_ENABLED" in text:
        print("BBG_ENABLED already present in lsm_count.h, skip")
        return

    try:
        start, end, defn = max_lsm_definition(text)
    except (ValueError, StopIteration) as exc:
        sys.exit(f"{path}: {exc}")

    if "COUNT_LSMS" not in defn:
        sys.exit(f"{path}: MAX_LSM_COUNT does not use COUNT_LSMS")

    idx = defn.index("COUNT_LSMS")
    paren = defn.index("(", idx)
    nl = defn.find("\n", paren)
    insert_at = nl + 1 if nl != -1 else paren + 1
    new_defn = defn[:insert_at] + "\t\tBBG_ENABLED\t\t\\\n" + defn[insert_at:]

    updated = text[:start] + SLOT_BLOCK + new_defn + text[end:]
    path.write_text(updated, encoding="utf-8", errors="surrogateescape")
    print(f"Reserved BBG_ENABLED slot in {path}")


if __name__ == "__main__":
    main()
