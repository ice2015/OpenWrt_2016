# Redmi AX6S (`RB03`) 迁移、U-Boot 兼容性、升级与 TFTP 恢复指南

> [!WARNING]
> **实验版声明**：当前 `ax6s`（`immortalwrt-25.12` / `full`）在仓库中状态为 `planned`（`candidate: true`），**尚未在真机上完成刷写与启动验证**。操作前请先备份 `bdata` 与 `factory`（MAC / 无线校准数据），切勿在无串口/恢复预案的情况下操作。

## 1. 官方 114.5 MiB UBI-loader 分区与安全红线

本固件严格遵循 ImmortalWrt 25.12 上游 `mt7622-xiaomi-redmi-router-ax6s.dts` 的 10 分区 `physical` 布局（无 NMBM）：

- **只读保留分区（严禁修改）**：`Preloader`（`0x0`）、`ATF`（`0x80000`）、`u-boot`（`0xc0000`）、`bdata`（`0x180000`）、`factory`（`0x1c0000`）。
- **二级链式引导分区**：`ubi-loader`（`0x2c0000`，`512 KiB`），存放树内 `uboot-mediatek` 编译的 `ubi-loader.itb`。
- **系统 UBI 分区**：`ubi`（偏移 `0x340000`，大小 `0x7280000` = `114.5 MiB` / `117248 KiB`），内部仅包含 `fit` 卷（内核 + rootfs）。

## 2. 第三方 U-Boot 与官方 `ubi-loader` 兼容性分析

1. **原厂主 U-Boot（推荐路径）**：
   - 小米原厂第一阶段 `u-boot` 不具备直接解析 UBI 的能力，官方 2.0 布局通过原厂主 U-Boot 链式加载 `ubi-loader` 分区的 `ubi-loader.itb`，再由 `ubi-loader.itb` 挂载 `ubi` 分区中的 `fit` 卷启动系统。
   - **前提**：原厂 `Preloader`、`ATF` 与主 `u-boot` 保持原样，不得替换为其他机型或自制 112M 布局的主 U-Boot。
2. **第三方 / 魔改 U-Boot 或旧版 OpenWrt 1.0 布局**：
   - 早期 OpenWrt / ImmortalWrt 1.0 布局（固定 `kernel` + `ubi` 分区）以及第三方魔改 U-Boot（如非官方 112M 分区或不支持 `ubi-loader` 链式加载的引导程序）**无法直接通过 `sysupgrade` 升级到 2.0 UBI-loader 布局**。
   - 上游 `mt7622.mk` 已设置 `DEVICE_COMPAT_VERSION := 2.0`，系统会主动拦截跨布局直接升级；**严禁使用 `sysupgrade -F` 强制绕过兼容性检查**，否则会导致引导失败或数据损坏。
   - 若设备当前使用第三方 U-Boot，需先恢复原厂第一阶段 `u-boot`（或确认当前引导环境与官方 10 分区表及 `ubi-loader` 链式加载完全兼容），再按迁移流程安装 2.0 布局。

## 3. 旧布局迁移至官方 114.5 MiB UBI-loader 布局

从原厂固件或旧版 1.0 布局迁移到 2.0 布局时，必须使用完整的布局切换流程（不可直接刷 `squashfs-sysupgrade.itb`）：

1. **备份关键分区**：确认已通过 SSH 备份 `bdata` 与 `factory` 分区至本地安全位置。
2. **原厂系统首次刷入**：在解锁原厂 SSH 且确认分区表与环境变量处于官方兼容状态后，按上游官方说明使用 `factory.bin`（已前置 `512 KiB` `ubi-loader.itb` + UBI 容器）完成首次安装，切勿自行更改偏移量或跳过环境变量检查。
3. **旧版 OpenWrt 1.0 迁移**：按 ImmortalWrt / OpenWrt 官方 2.0 迁移指引，先写入 `ubi-loader.itb` 到旧 `kernel` 槽位，再通过 TFTP 引导 `initramfs-recovery.itb` 进入内存系统后刷入 `squashfs-sysupgrade.itb`（或使用原厂恢复/官方 `factory.bin` 流程）。

## 4. 常规升级（2.0 → 2.0）

仅当设备**已经运行官方 2.0 `ubi-loader` 布局**时，方可通过 LuCI（「系统 → 备份/升级」）或命令行执行常规升级：

- 使用产物：`*xiaomi_redmi-router-ax6s-squashfs-sysupgrade.itb`
- 若升级被 `DEVICE_COMPAT_VERSION` 拒绝，说明当前并非 2.0 布局，请停止升级并按第 3 节迁移。

## 5. TFTP 恢复（`initramfs-recovery.itb`）

当 `ubi` 分区内的系统损坏但原厂 `u-boot` 与 `ubi-loader` 仍正常时，可通过 TFTP 恢复：

1. 将电脑网线接入路由器 LAN 口，配置静态 IP 为与设备 TFTP 恢复客户端匹配的地址（参考上游 AX6S 文档与设备标签/串口输出确认 TFTP 服务器与客户端 IP）。
2. 将 `*xiaomi_redmi-router-ax6s-initramfs-recovery.itb` 放入 TFTP 根目录并按上游引导期待的文件名提供服务。
3. 触发恢复引导使路由器从内存启动 `initramfs-recovery.itb`。
4. 进入临时 OpenWrt 环境后，通过 LuCI 或 `sysupgrade` 刷入完整的 `*xiaomi_redmi-router-ax6s-squashfs-sysupgrade.itb`。
