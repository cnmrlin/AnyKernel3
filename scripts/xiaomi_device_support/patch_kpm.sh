#!/usr/bin/env bash
# Inject official SukiSU KernelPatch kpimg into compiled Image for out-of-the-box KPM support.
set -euo pipefail

KERNEL_ROOT="${1:?Usage: patch_kpm.sh <KERNEL_ROOT> <IMAGE_PATH>}"
IMAGE="${2:?Usage: patch_kpm.sh <KERNEL_ROOT> <IMAGE_PATH>}"

[ -f "$IMAGE" ] || { echo "::error::Image not found: $IMAGE" >&2; exit 1; }

WORK_DIR="${KERNEL_ROOT}/kpm_patch_work"
mkdir -p "$WORK_DIR"

BASE_URL="https://github.com/SukiSU-Nova/SukiSU_KernelPatch_patch/releases/latest/download"
curl -fsSL --retry 5 --retry-delay 3 -o "$WORK_DIR/kptools-linux" "$BASE_URL/kptools-linux"
curl -fsSL --retry 5 --retry-delay 3 -o "$WORK_DIR/kpimg" "$BASE_URL/kpimg"
chmod +x "$WORK_DIR/kptools-linux"

OUT="${IMAGE}.kp"
rm -f "$OUT"
# Align with SukiSU-Nova Manager KpmPatchCommand (-p -s 123)
"$WORK_DIR/kptools-linux" -p -s 123 -i "$IMAGE" -k "$WORK_DIR/kpimg" -o "$OUT"
"$WORK_DIR/kptools-linux" -l -i "$OUT" | tee "$WORK_DIR/kp.list"
grep -q '^patched=true$' "$WORK_DIR/kp.list" || {
  echo "::error::KPM kpimg verification failed (patched!=true)" >&2
  exit 1
}

mv "$OUT" "$IMAGE"
rm -rf "$WORK_DIR"
echo "KPM kpimg injected and verified on $IMAGE"
