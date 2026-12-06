# Xiaomi SM8650 / SM8750 / SM8850 GKI AnyKernel3 Builder

针对所维护的全部 **12 台小米 SM8650 / SM8750 / SM8850 机型**定制的 GKI 2.0 AnyKernel3 自动构建仓库，默认集成 **SukiSU-Nova + SUSFS + KPM + BBG + BBRv3**。

## 支持机型与内核基线

| 平台工作流 | 机型代号 | 机型名称 | 内核版本 | KMI / 安全补丁基线 | 专属适配项 |
|---|---|---|---|---|---|
| **SM8650 (OS4)** | `shennong`, `houji`, `aurora`, `zorn` | 小米 14 Pro / 14 / 14 Ultra / REDMI K80 | `6.1.157` | `android14-6.1-2025-12` | 保持 `ZSMALLOC`/`ZRAM=m` 兼容 `vendor_ramdisk` 模块；强校验机型与子版本 |
| **SM8650 (OS3)** | `manet` | Redmi K70 Pro | `6.1.138` | `android14-6.1-2025-06` | 独立 `6.1.138` 目标与 `anykernel.sh` 防混刷校验 |
| **SM8750** | `dada`, `haotian`, `warsaw` | 小米 15 / 15 Pro / REDMI K90 Ultra | `6.6.118` | `android15-6.6-2026-01` | 导出小米 `device_find_any_child` 符号；自动注入 `arm64.nomte` 修复 K90U/OS4 卡第一屏；保持 `NETFS_SUPPORT=m` |
| **SM8850** | `popsicle`, `pandora`, `pudding`, `myron` | 小米 17 Pro Max / 17 Pro / 17 / 17 Ultra | `6.12.69` | `android16-6.12-2026-03` | `lsm_count.h` 预留 `BBG_ENABLED` 静态槽位防止 6.12 LSM 越界 Panic；保持 `NETFS_SUPPORT=m` |

## 刷入注意事项

1. 如果之前在 `init_boot` 分区打过 LKM 模式的 KernelSU / SukiSU 补丁，切换刷入本仓库 AK3（写入 `boot` 分区）前建议先还原原厂纯净 `init_boot.img`。
2. 请使用 Kernel Flasher、SukiSU 管理器或 TWRP 直接刷入内层 `*-AnyKernel3.zip`，切勿解压出裸 `Image` 通过 Fastboot 直刷。
3. KPM 接口已默认编入内核（`CONFIG_KPM=y`）：可在管理器内一键修补嵌入 KPM，或在触发工作流时勾选 `patch_kpm=true` 由 CI 直接通过 `kptools + kpimg` 注入镜像。
