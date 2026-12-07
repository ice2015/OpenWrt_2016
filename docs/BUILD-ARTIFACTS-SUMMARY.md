# 当前分支固件与 U-Boot 编译产物总览

> 统计基准：分支 `feature/multi-device-build-v2` / `master`（截至提交 `ed46d9a`，统计时间 2026-12-07）。
> **安全提示**：除 `tr3000` 外，`nx30pro`、`wr30u`、`ax6s` 均尚未在真机硬件上完成刷写与启动验证，仅作为候选（candidate）产物保留。

---

## 一、本次 GitHub Actions 已编译完成的产物（`build-matrix.yml`）

| 设备 | 型号 / SoC | 产物类型 | 源码版本 | Artifact 名称（压缩包） | 大小 | 对应 Run | 真机验证状态 |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| **WR30U** (`wr30u`) | Xiaomi Mi Router WR30U (`MT7981B`) | **系统固件**（`full`，`sysupgrade.itb` 等） | `immortalwrt-25.12` (Kernel 6.12) | `firmware-wr30u-immortalwrt-25.12-full` | 102.1 MiB | [47673847907](https://github.com/ice2015/OpenWrt_2016/actions/runs/47673847907)（`firmware` 成功） | `planned`（**未真机验证**） |
| **WR30U** (`wr30u`) | Xiaomi Mi Router WR30U (`MT7981B`) | **独立 U-Boot**（BL2 `SPINAND!` + 多布局 DHCP FIP，默认 `immortalwrt-112m`） | `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7` (`SP1`) | `uboot-wr30u-immortalwrt-25.12` | 577.6 KiB | [47729747462](https://github.com/ice2015/OpenWrt_2016/actions/runs/47729747462)（成功） | `planned`（**未真机验证**；与 `ubootmod` 原始 SPI-NAND 兼容性待测） |
| **AX6S** (`ax6s`) | Xiaomi Redmi AX6S (`MT7622` / RB03) | **系统固件 + 内置链式 U-Boot**（`sysupgrade.itb` + `factory.bin` + `ubi-loader.itb`） | `immortalwrt-25.12` (Kernel 6.12) | `firmware-ax6s-immortalwrt-25.12-full` | 110.4 MiB | [47673853704](https://github.com/ice2015/OpenWrt_2016/actions/runs/47673853704)（成功） | `planned`（**未真机验证**） |

> [!NOTE]
> `47673847907` 中的另一份小压缩包 `uboot-wr30u-immortalwrt-25.12`（21.2 KiB）仅是失败重试前的诊断日志；实际可用的 WR30U U-Boot 产物请下载 **`47729747462`** 中的 `uboot-wr30u-immortalwrt-25.12`（577.6 KiB）。

---

## 二、当前分支全部已登记设备总览（4 台）

| 设备 ID | 设备型号 | 固件变体与源码 | U-Boot 来源与形态 | 最近编译记录 | 真机验证 |
| --- | --- | --- | --- | --- | --- |
| `tr3000` | Cudy TR3000 v1 (`MT7981B`) | `lite` / `full`（`immortalwrt-mt798x-6.6-tr3000`，Kernel 6.6） | 独立构建 `weekdaycare/bl-mt798x-dhcpd`（BL2 + FIP） | GitHub Actions 既有工作流通过 | **verified**（已真机验证） |
| `nx30pro` | H3C Magic NX30 Pro 112M (`MT7981B`) | `full`（`immortalwrt-mt798x` @ `740103d6`，Kernel 5.4） | 独立构建 `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7`（限制版恢复 UI，`immortalwrt-112m`） | CI `46832800328` / `46096386417` 通过 | `candidate`（未真机验证） |
| `wr30u` | Xiaomi Mi Router WR30U (`MT7981B`) | `full`（`immortalwrt-25.12`，Kernel 6.12） | 独立构建 `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7`（默认 `immortalwrt-112m`） | CI `47673847907`（固件）/ `47729747462`（U-Boot）通过 | `planned`（未真机验证） |
| `ax6s` | Xiaomi Redmi AX6S (`MT7622`) | `full`（`immortalwrt-25.12`，Kernel 6.12） | 随固件内置 `uboot-mediatek` 编出二级链式 `ubi-loader.itb`（保留原厂 Preloader/ATF/主 U-Boot） | CI `47673853704`（25.12 三件套）通过 | `planned`（未真机验证） |
