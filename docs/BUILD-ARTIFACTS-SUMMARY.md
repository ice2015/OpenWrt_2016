# 当前分支固件与 U-Boot 编译产物总览

> 统计基准：分支 `feature/multi-device-build-v2` / `master`（统计时间 2026-12-07）。
> **安全提示**：除 `tr3000` 外，`nx30pro`、`wr30u`、`ax6s` 均尚未在真机硬件上完成刷写与启动验证，仅作为候选（candidate）产物保留。

---

## 一、GitHub Actions 已编译完成的产物

| 设备 | 型号 / SoC | 产物类型 | 源码版本 | Artifact 名称（压缩包） | 大小 | 对应 Run | 真机验证状态 |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| **TR3000** (`tr3000`) | Cudy TR3000 v1 (`MT7981B`) | **系统固件（Full）** | `immortalwrt-mt798x-6.6-tr3000` (Kernel 6.6) | `TR3000-128M-112M-Full` | 40.2 MiB | [45350009078](https://github.com/ice2015/OpenWrt_2016/actions/runs/45350009078)（`TR3000 Full firmware` 成功） | **verified**（已真机验证） |
| **TR3000** (`tr3000`) | Cudy TR3000 v1 (`MT7981B`) | **系统固件（Lite）** | `immortalwrt-mt798x-6.6-tr3000` (Kernel 6.6) | `tr3000-lite-128m-ubootmod-112m` | 42.9 MiB | [45431586485](https://github.com/ice2015/OpenWrt_2016/actions/runs/45431586485)（`TR3000 Lite firmware` 成功） | **verified**（已真机验证） |
| **TR3000** (`tr3000`) | Cudy TR3000 v1 (`MT7981B`) | **独立 DHCP U-Boot**（128M 多布局） | `weekdaycare/bl-mt798x-dhcpd` | `tr3000-dhcp-uboot-128m-multilayout` | 536.9 KiB | [43368155899](https://github.com/ice2015/OpenWrt_2016/actions/runs/43368155899)（`TR3000 DHCP U-Boot` 成功） | **verified**（已真机验证） |
| **NX30 Pro** (`nx30pro`) | H3C Magic NX30 Pro 112M (`MT7981B`) | **系统固件（Full 112M）** | `immortalwrt-mt798x` @ `740103d6` (Kernel 5.4) | `nx30pro-firmware-candidate-112m` | 209.0 MiB | [46832800328](https://github.com/ice2015/OpenWrt_2016/actions/runs/46832800328)（`NX30 Pro firmware` 成功） | `candidate`（**未真机验证**） |
| **NX30 Pro** (`nx30pro`) | H3C Magic NX30 Pro 112M (`MT7981B`) | **独立 U-Boot（SP1 限制版恢复 UI）** | `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7` (`SP1`) | `nx30pro-uboot-candidate-112m` | 552.1 KiB | [46096386417](https://github.com/ice2015/OpenWrt_2016/actions/runs/46096386417)（`NX30 Pro U-Boot candidate` 成功） | `candidate`（**未真机验证**） |
| **WR30U** (`wr30u`) | Xiaomi Mi Router WR30U (`MT7981B`) | **系统固件**（`full`，`sysupgrade.itb` 等） | `immortalwrt-25.12` (Kernel 6.12) | `firmware-wr30u-immortalwrt-25.12-full` | 102.1 MiB | [47673847907](https://github.com/ice2015/OpenWrt_2016/actions/runs/47673847907)（`firmware` 成功） | `planned`（**未真机验证**） |
| **WR30U** (`wr30u`) | Xiaomi Mi Router WR30U (`MT7981B`) | **独立 U-Boot**（BL2 `SPINAND!` + 多布局 DHCP FIP，默认 `immortalwrt-112m`） | `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7` (`SP1`) | `uboot-wr30u-immortalwrt-25.12` | 577.6 KiB | [47729747462](https://github.com/ice2015/OpenWrt_2016/actions/runs/47729747462)（成功） | `planned`（**未真机验证**；与 `ubootmod` 原始 SPI-NAND 兼容性待测） |
| **AX6S** (`ax6s`) | Xiaomi Redmi AX6S (`MT7622` / RB03) | **系统固件 + 内置链式 U-Boot**（`sysupgrade.itb` + `factory.bin` + `ubi-loader.itb`） | `immortalwrt-25.12` (Kernel 6.12) | `firmware-ax6s-immortalwrt-25.12-full` | 110.4 MiB | [47673853704](https://github.com/ice2015/OpenWrt_2016/actions/runs/47673853704)（成功） | `planned`（**未真机验证**） |

> [!NOTE]
> `47673847907` 中的另一份小压缩包 `uboot-wr30u-immortalwrt-25.12`（21.2 KiB）仅是失败重试前的诊断日志；实际可用的 WR30U U-Boot 产物请下载 **`47729747462`** 中的 `uboot-wr30u-immortalwrt-25.12`（577.6 KiB）。

---

## 二、当前分支全部已登记设备总览（4 台）

| 设备 ID | 设备型号 | 固件变体与源码 | U-Boot 来源与形态 | 最近编译记录 | 真机验证 |
| --- | --- | --- | --- | --- | --- |
| `tr3000` | Cudy TR3000 v1 (`MT7981B`) | `lite` / `full`（`immortalwrt-mt798x-6.6-tr3000`，Kernel 6.6） | 独立构建 `weekdaycare/bl-mt798x-dhcpd`（BL2 + FIP） | CI Full [45350009078](https://github.com/ice2015/OpenWrt_2016/actions/runs/45350009078) / Lite [45431586485](https://github.com/ice2015/OpenWrt_2016/actions/runs/45431586485) / U-Boot [43368155899](https://github.com/ice2015/OpenWrt_2016/actions/runs/43368155899) | **verified**（已真机验证） |
| `nx30pro` | H3C Magic NX30 Pro 112M (`MT7981B`) | `full`（`immortalwrt-mt798x` @ `740103d6`，Kernel 5.4） | 独立构建 `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7`（限制版恢复 UI，`immortalwrt-112m`） | CI 固件 [46832800328](https://github.com/ice2015/OpenWrt_2016/actions/runs/46832800328) / U-Boot [46096386417](https://github.com/ice2015/OpenWrt_2016/actions/runs/46096386417) | `candidate`（未真机验证） |
| `wr30u` | Xiaomi Mi Router WR30U (`MT7981B`) | `full`（`immortalwrt-25.12`，Kernel 6.12） | 独立构建 `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7`（默认 `immortalwrt-112m`） | CI `47673847907`（固件）/ `47729747462`（U-Boot）通过 | `planned`（未真机验证） |
| `ax6s` | Xiaomi Redmi AX6S (`MT7622`) | `full`（`immortalwrt-25.12`，Kernel 6.12） | 随固件内置 `uboot-mediatek` 编出二级链式 `ubi-loader.itb`（保留原厂 Preloader/ATF/主 U-Boot） | CI `47673853704`（25.12 三件套）通过 | `planned`（未真机验证） |
