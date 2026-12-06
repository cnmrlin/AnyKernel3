#!/usr/bin/env bash
# Integrate ShirkNeko's official KernelPatchModule (CONFIG_KERNELPATCH_MODULE=y)
# in-tree into common/drivers/kpm for native KPM ABI v2 support across GKI 6.1/6.6/6.12+.
# Unlike legacy kpimg binary entry-point patching (which only supports <=6.1 and
# bootloops 6.6/6.12 under Gunyah/execmem), in-tree C integration keeps Image entry,
# BTI, KCFI, and Xiaomi KMI symbol exports untouched.
set -euo pipefail

KERNEL_ROOT="${1:?Usage: setup_kpm_builtin.sh <KERNEL_ROOT> <DEFCONFIG>}"
DEFCONFIG="${2:?Usage: setup_kpm_builtin.sh <KERNEL_ROOT> <DEFCONFIG>}"

COMMON_DIR="${KERNEL_ROOT}/common"
DRIVERS_DIR="${COMMON_DIR}/drivers"
DEST_DIR="${DRIVERS_DIR}/kpm"
KP_REPO="${KERNEL_ROOT}/SukiSU_KernelPatch_patch"
KP_URL="https://git.zako.shirkneko.top:20004/shirkneko/SukiSU_KernelPatch_patch.git"

[ -d "$DRIVERS_DIR" ] || { echo "::error::Missing kernel drivers directory: $DRIVERS_DIR" >&2; exit 1; }
[ -f "$DEFCONFIG" ] || { echo "::error::Missing defconfig: $DEFCONFIG" >&2; exit 1; }

if [ ! -d "$KP_REPO/.git" ]; then
  rm -rf "$KP_REPO"
  for attempt in 1 2 3 4 5; do
    if git clone --depth 1 -b main "$KP_URL" "$KP_REPO"; then
      break
    fi
    if [ "$attempt" -eq 5 ]; then
      echo "::error::Failed to clone $KP_URL after 5 attempts" >&2
      exit 1
    fi
    sleep $((attempt * 3))
    rm -rf "$KP_REPO"
  done
fi

SRC_MOD="${KP_REPO}/KernelPatchModule"
[ -f "${SRC_MOD}/Kbuild" ] || { echo "::error::KernelPatchModule/Kbuild missing in $KP_REPO" >&2; exit 1; }

python3 "${SRC_MOD}/scripts/gen-embedded.py"

rm -rf "$DEST_DIR"
mkdir -p "$DEST_DIR"
(
  cd "$SRC_MOD"
  tar \
    --exclude=./out \
    --exclude=./.git \
    --exclude=./scripts \
    --exclude=./test \
    --exclude=./tools \
    --exclude='*.o' \
    --exclude='*.ko' \
    --exclude='*.mod' \
    --exclude='*.mod.c' \
    --exclude='*.cmd' \
    --exclude=modules.order \
    --exclude=Module.symvers \
    --exclude=.tmp_versions \
    -cf - .
) | (
  cd "$DEST_DIR"
  tar -xf -
)

# Harden setjmp/longjmp for built-in GKI vmlinux:
# 1. Emit .note.gnu.property (BTI|PAC) and `hint #34` (bti c) so ld.lld keeps vmlinux BTI enabled.
# 2. Save only general-purpose callee-saved x19..x30 + sp (-mgeneral-regs-only kernel code never
#    uses FP/SIMD registers, avoiding EL1 FPSIMD/SVE traps or user SVE upper-lane clobbering).
cat > "${DEST_DIR}/kpm_setjmp_aarch64.S" <<'EOF'
/* SPDX-License-Identifier: GPL-2.0-or-later */
	.section	.note.gnu.property,"a",@note
	.p2align	3, 0x0
	.word	4
	.word	16
	.word	5
	.asciz	"GNU"
	.word	0xc0000000
	.word	4
	.word	3
	.word	0

	.text
	.balign 4

	.globl kpm_setjmp
	.type kpm_setjmp, %function
kpm_setjmp:
	hint	#34
	stp	x19, x20, [x0, #0]
	stp	x21, x22, [x0, #16]
	stp	x23, x24, [x0, #32]
	stp	x25, x26, [x0, #48]
	stp	x27, x28, [x0, #64]
	stp	x29, x30, [x0, #80]
	mov	x2, sp
	str	x2, [x0, #96]
	mov	w0, #0
	ret
	.size kpm_setjmp, .-kpm_setjmp

	.globl kpm_longjmp
	.type kpm_longjmp, %function
kpm_longjmp:
	hint	#34
	ldp	x19, x20, [x0, #0]
	ldp	x21, x22, [x0, #16]
	ldp	x23, x24, [x0, #32]
	ldp	x25, x26, [x0, #48]
	ldp	x27, x28, [x0, #64]
	ldp	x29, x30, [x0, #80]
	ldr	x2, [x0, #96]
	mov	sp, x2
	cmp	w1, #0
	csinc	w0, w1, wzr, ne
	ret
	.size kpm_longjmp, .-kpm_longjmp
EOF

sed -i 's/^#define KPM_PUFF_JMP_USED .*/#define KPM_PUFF_JMP_USED 13/' "${DEST_DIR}/puff/puff_port.h"
grep -q '^#define KPM_PUFF_JMP_USED 13$' "${DEST_DIR}/puff/puff_port.h" || {
  echo "::error::Failed to update KPM_PUFF_JMP_USED in puff_port.h" >&2
  exit 1
}

# Prevent newer Clang -Werror flags from aborting built-in Kbuild compilation.
if ! grep -qF 'ccflags-y += -Wno-error' "${DEST_DIR}/Kbuild"; then
  echo 'ccflags-y += -Wno-error' >> "${DEST_DIR}/Kbuild"
fi

# Enforce noinline on all __nocfi helpers in KPM and SukiSU so Full LTO on
# 5.10/5.15 CONFIG_CFI_CLANG=y cannot inline unchecked indirect calls into
# CFI-instrumented callers.
python3 - "$DEST_DIR" "${KERNEL_ROOT}/KernelSU/kernel" <<'PY'
import pathlib, re, sys

pat = re.compile(r"\b__nocfi\b(?!\s*(?:noinline|inline|__always_inline)\b)")

for root_str in sys.argv[1:]:
    root = pathlib.Path(root_str)
    if not root.is_dir():
        continue
    for p in sorted(root.rglob("*")):
        if p.suffix not in (".c", ".h") or not p.is_file():
            continue
        lines = p.read_text(encoding="utf-8", errors="surrogateescape").splitlines(True)
        changed = False
        out = []
        for ln in lines:
            s = ln.lstrip()
            if s.startswith(("#", "*", "/*", "//")) or re.search(
                r"\b(?:inline|__always_inline)\s+__nocfi\b", ln
            ):
                out.append(ln)
                continue
            new_ln, n = pat.subn("__nocfi noinline", ln)
            if n:
                changed = True
            out.append(new_ln)
        if changed:
            p.write_text("".join(out), encoding="utf-8", errors="surrogateescape")
PY

if [ -f "${KERNEL_ROOT}/KernelSU/kernel/extension/kpm/kpm.c" ] \
  && ! grep -q 'long __nocfi noinline sukisu_kpm_bridge' "${KERNEL_ROOT}/KernelSU/kernel/extension/kpm/kpm.c"; then
  echo "::error::Failed to mark sukisu_kpm_bridge as __nocfi noinline" >&2
  exit 1
fi

if ! grep -qF 'source "drivers/kpm/Kconfig"' "${DRIVERS_DIR}/Kconfig"; then
  if grep -q '^endmenu$' "${DRIVERS_DIR}/Kconfig"; then
    sed -i '/^endmenu$/i source "drivers/kpm/Kconfig"' "${DRIVERS_DIR}/Kconfig"
  else
    printf '\nsource "drivers/kpm/Kconfig"\n' >> "${DRIVERS_DIR}/Kconfig"
  fi
fi

if ! grep -qF 'obj-$(CONFIG_KERNELPATCH_MODULE) += kpm/' "${DRIVERS_DIR}/Makefile"; then
  printf '\nobj-$(CONFIG_KERNELPATCH_MODULE) += kpm/\n' >> "${DRIVERS_DIR}/Makefile"
fi

grep -q '^CONFIG_KERNELPATCH_MODULE=y$' "$DEFCONFIG" || echo 'CONFIG_KERNELPATCH_MODULE=y' >> "$DEFCONFIG"

echo "Integrated in-tree KernelPatchModule (commit $(git -C "$KP_REPO" rev-parse --short HEAD)) into $DEST_DIR"
