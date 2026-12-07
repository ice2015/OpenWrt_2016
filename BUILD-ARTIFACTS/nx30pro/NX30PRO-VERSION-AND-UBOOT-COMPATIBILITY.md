# H3C Magic NX30 Pro 内核版本、25.12 与当前 `112M` U-Boot 兼容性说明

本文整理自关于 **NX30 Pro 内核版本**、**ImmortalWrt 25.12 内核与分区定义**，以及 **本项目当前 `SP1` 多布局（`112M` / `default`）U-Boot 能否刷入新版 ImmortalWrt** 的核对记录。

---

## 一、核心结论

1. **本项目当前 NX30 Pro 固件内核**：使用 `hanwckf/immortalwrt-mt798x`（`openwrt-21.02`），内核为 **Linux `5.4`**（见 `devices/nx30pro/source-lock.json`）。
2. **ImmortalWrt `25.12` 内核**：使用 **Linux `6.12`**（见 `sources/immortalwrt-25.12.yml`、本仓库 `wr30u` 与 `ax6s` 的 `build-report.json`，以及上游 `immortalwrt/immortalwrt` `openwrt-25.12` 的 `target/linux/mediatek/Makefile`）。
3. **当前 U-Boot 能否刷官方 ImmortalWrt `25.12`（64 MiB）**：**不能直接刷。** 即使当前 U-Boot 里自带 `default`（64 MiB）布局，也与上游 `25.12` 的底层布局和引导方式不兼容。
4. **当前 `112M` U-Boot 能否直接刷官方原版的新版 ImmortalWrt**：**不能直接刷官方原版发布的 `25.12` 或 `24.10`（且官方没有 `112M` 版）。**

---

## 二、版本与底层机制对比

| 方案 / 来源 | 内核版本 | 分区方式（NMBM） | UBI 容量上限 | 镜像格式与关键特征 | 启动链要求 |
| --- | --- | --- | --- | --- | --- |
| **本项目当前 `nx30pro` 方案** (`hanwckf/immortalwrt-mt798x`, `openwrt-21.02`) | **Linux 5.4** | **使用 NMBM (`nmbm0`)** | **112 MiB** (`114688k`) | `squashfs-factory.bin` / `squashfs-sysupgrade.bin`；环境变量在 `u-boot-env` 分区 | 本项目 `bl-mt798x-dhcpd` `SP1` (`VARIANT=default`, `MULTI_LAYOUT=1`) |
| **上游 `ImmortalWrt 24.10`** (`h3c_magic-nx30-pro-nmbm`) | Linux 6.6 | **使用 NMBM** | **64 MiB** (`65536k`) | `(NMBM layout)`；`factory.bin` / `sysupgrade.bin` | NMBM 64 MiB 布局（注：`SP1` 对 6.6 未在本项目验证） |
| **上游 `ImmortalWrt 24.10`** (`h3c_magic-nx30-pro`) | Linux 6.6 | **无 NMBM（裸 `spi_nand@0`）** | **64 MiB** (`65536k`) | `(OpenWrt U-Boot layout)`；`sysupgrade.itb` / `-recovery.itb`；`UBOOTENV_IN_UBI := 1` | 上游 `preloader.bin` + `bl31-uboot.fip`（或 `ubootmod` / `openwrt` 变体） |
| **上游 `ImmortalWrt 25.12`** (`h3c_magic-nx30-pro`) | **Linux 6.12** | **无 NMBM（裸 `spi_nand@0`）** | **64 MiB** (`65536k`) | `(OpenWrt U-Boot layout)`；仅此一个 profile（已移除 `-nmbm`）；`sysupgrade.itb` / `-recovery.itb`；`UBOOTENV_IN_UBI := 1`；`root=/dev/fit0` | 上游 `preloader.bin` + `bl31-uboot.fip`（或 `ubootmod` / `openwrt` 变体） |

> **文档核对补充**：`devices/nx30pro/device.yml` 备注中曾将 24.10 与 25.12 并列提及为 64 MiB NMBM profile；实际核对上游 `immortalwrt/immortalwrt` 源码可知：**`openwrt-24.10`** 确实还保留 `h3c_magic-nx30-pro-nmbm`（64 MiB），而 **`openwrt-25.12`** 已移除 `-nmbm`，仅保留 `(OpenWrt U-Boot layout)` 的非 NMBM 64 MiB FIT 方案。

---

## 三、为什么当前 U-Boot 有 `default`（64 MiB）也不能刷官方 25.12？

当前项目刷入的 U-Boot 配置锁死在 `devices/nx30pro/uboot/uboot-source-lock.json` 中，与上游 `25.12` 存在三处硬性不兼容：

1. **NMBM 与裸闪存（raw SPI-NAND）冲突**
   - 当前项目 U-Boot 使用 `VARIANT=default` 与 `MULTI_LAYOUT=1`，开启了 `CONFIG_ENABLE_NAND_NMBM=y`。它内置的两个白名单布局：
     - `immortalwrt-112m`（默认）：`nmbm0:1024k(bl2),512k(u-boot-env),2048k(Factory),2048k(fip),112M(ubi)`
     - `default`（原厂 64 MiB）：`nmbm0:1024k(bl2),512k(u-boot-env),2048k(Factory),2048k(fip),65536k(ubi),6144k(pdt_data),6144k(pdt_data_1),1024k(exp),38400k(plugin)`
     两者全都运行在 **`nmbm0` 逻辑设备**上。
   - 上游 `ImmortalWrt 25.12` 的 `mt7981b-h3c-magic-nx30-pro.dts` 直接把分区建在裸 `spi_nand@0` 上，**没有 NMBM**。

2. **镜像格式与环境分区位置不同**
   - 上游 `ImmortalWrt 25.12` 的 `h3c_magic-nx30-pro` 使用 FIT 镜像（`sysupgrade.itb` / `-recovery.itb`）、`KERNEL_IN_UBI := 1`、`UBOOTENV_IN_UBI := 1`（U-Boot 环境变量存放在 UBI 卷内，系统从 `ubi-volume-fit` 引导）。
   - 当前项目 U-Boot 使用 `CONFIG_ENV_IS_IN_MTD=y`（环境变量在 `u-boot-env` MTD 分区），并非 `bl-mt798x-dhcpd` 中的 `ubootmod` / `openwrt` 变体。

3. **ATF 选型定位不同**
   - 当前项目 U-Boot 选用 **`SP1`**（`atf-20240117-bacca82a8`），是为了匹配 **Linux 5.4** 内核固件并规避 `hwrng wrong` 问题。
   - 在 `Yuzhii0718/bl-mt798x-dhcpd` 上游说明中，`SP2`（`atf-20260123`）才针对更新平台与最新内核做过兼容性调整。

---

## 四、不同升级诉求的对应结论

- **想刷官方原版 `ImmortalWrt 25.12`（6.12 内核）**：
  - **不能**直接用当前的 NMBM `SP1` U-Boot 刷入。
  - 需先完成全盘备份，并把启动链（BL2 + FIP）更换为配对 **非 NMBM / `OpenWrt U-Boot layout`** 的版本（上游 `25.12` 的 `preloader.bin` + `bl31-uboot.fip`，或 `bl-mt798x-dhcpd` 的 `openwrt` / `ubootmod` 变体），再按官方 `-recovery.itb` / `sysupgrade.itb` 流程安装。
- **想刷官方原版 `ImmortalWrt 24.10` 的 `h3c_magic-nx30-pro-nmbm`（64 MiB）**：
  - **不能**在 `immortalwrt-112m` 布局下刷（官方也从未提供 112 MiB 版本）。
  - 必须将当前 U-Boot 布局切回 `default`（64 MiB NMBM）；且由于当前 U-Boot 的 `SP1` ATF 主要是按 5.4 内核选型，配合 6.6 内核未经本项目真机验证。
- **想刷第三方编译的 `112M NMBM` 新版固件**：
  - 只有在目标固件**明确基于 `nmbm0` 与 `112M(ubi)` 布局**编译时，分区表才与当前 `immortalwrt-112m` U-Boot 一致；若内核为 6.x，同样建议留意 ATF（`SP1` vs `SP2`）的兼容反馈。
- **本项目当前路线（参考 `devices/nx30pro/docs/Command_fix.md`）**：
  - 第一版固定走 **`21.02 / Linux 5.4 + 112 MiB NMBM`**，优先保证 112 MiB 大空间、原厂 MT7981 闭源无线驱动及指定软件栈；第一版在真机验证通过后，再另开分支研究较新 ImmortalWrt 底座及其配套 U-Boot（如 24.10 / 25.12 或非 NMBM 方案）。
  - 目前本仓库中的 `immortalwrt-25.12`（`wr30u`、`ax6s` 等，见 `sources/immortalwrt-25.12.yml`）均仍处于未完成真机验证的候选阶段。
