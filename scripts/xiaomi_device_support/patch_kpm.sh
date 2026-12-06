#!/usr/bin/env bash
# Inject KernelPatch kpimg into compiled Image for out-of-the-box SukiSU KPM support.
set -euo pipefail

KERNEL_ROOT="${1:?Usage: patch_kpm.sh <KERNEL_ROOT> <IMAGE_PATH>}"
IMAGE="${2:?Usage: patch_kpm.sh <KERNEL_ROOT> <IMAGE_PATH>}"

[ -f "$IMAGE" ] || { echo "::error::Image not found: $IMAGE" >&2; exit 1; }

ARM_TC_VER="14.3.rel1"
ARM_TC_DIR="/opt/arm-gnu-toolchain-${ARM_TC_VER}-x86_64-aarch64-none-elf"
if [ ! -x "${ARM_TC_DIR}/bin/aarch64-none-elf-gcc" ]; then
  echo "Downloading ARM bare-metal toolchain ${ARM_TC_VER}..."
  curl -fsSL --retry 3 \
    "https://developer.arm.com/-/media/Files/downloads/gnu/${ARM_TC_VER}/binrel/arm-gnu-toolchain-${ARM_TC_VER}-x86_64-aarch64-none-elf.tar.xz" \
    -o /tmp/arm-gnu-toolchain.tar.xz
  sudo mkdir -p /opt
  sudo tar -xJf /tmp/arm-gnu-toolchain.tar.xz -C /opt
  rm -f /tmp/arm-gnu-toolchain.tar.xz
fi
export PATH="${ARM_TC_DIR}/bin:$PATH"

KP_DIR="${KERNEL_ROOT}/KernelPatch"
if [ ! -d "$KP_DIR/.git" ]; then
  git clone --depth 1 -b main https://github.com/SukiSU-Nova/SukiSU_KernelPatch_patch.git "$KP_DIR"
fi

make -C "$KP_DIR/tools" -j"$(nproc)"
make -C "$KP_DIR/kernel" TARGET_COMPILE=aarch64-none-elf- -j"$(nproc)"

KPT="$KP_DIR/tools/kptools"
KPIMG="$KP_DIR/kernel/kpimg"
OUT="${IMAGE}.kp"
SKEY=$(python3 -c "import secrets; print(secrets.token_hex(8))")

"$KPT" -p -i "$IMAGE" -k "$KPIMG" -o "$OUT" -s "$SKEY"
"$KPT" -l -i "$OUT" | tee "${IMAGE}.kp.list"
grep -q 'patched=true' "${IMAGE}.kp.list" || {
  echo "::error::kptools verification failed (patched!=true)" >&2
  exit 1
}

mv "$OUT" "$IMAGE"
rm -f "${IMAGE}.kp.list"
echo "KPM kpimg patched into $IMAGE"
