# Xiaomi Redmi AX6S (`ax6s` / RB03) 刷机与产物文件详细说明

> **验证状态**：`planned`（ImmortalWrt 25.12 产物已通过仓库镜像契约校验，**尚未在真机硬件验证**）。
> **架构特点**：AX6S（`MT7622`）**保留原厂 `Preloader`、`ATF` 与主 `u-boot` 分区不变**，由 ImmortalWrt 25.12 树内编出的 `ubi-loader.itb` 作为二级链式 U-Boot 写入 `ubi-loader` 分区（512 KiB 上限）来引导 UBI 系统。

---

## 一、目录文件清单与 SHA-256 核对（`firmware/images/`）

| 文件名 | 作用与刷写阶段 | SHA-256 |
| --- | --- | --- |
| `immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-ubi-loader.itb` | **二级链式 U-Boot**（写入 `ubi-loader` / 原 `kernel` 分区，上限 `512 KiB`） | `05732b6dae02de04ab4d1ec57a29226940057cbb9f4fa8691da9a3523626ed89` |
| `immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-factory.bin` | **首次出厂刷机包**（内置前置 `ubi-loader` + UBI rootfs，仅用于从原厂/过渡环境初次写入） | `322a6898604e269075698c014ca95338980474ef290d7e9923539c8c3b4c8a3f` |
| `immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-squashfs-sysupgrade.itb` | **标准系统升级包**（已启用 `ubi-loader` 后，在 LuCI 升级页或 `sysupgrade` 使用） | `8b17381282ff654ad33d2703b6ba41e98e0dcf2d054df943a0c8966914f0d` |
| `immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-initramfs-recovery.itb` | 内存临时恢复系统（供 TFTP 引导救砖使用，不写入闪存持久运行） | `380150b671b5dd3d029979310550876b82a35fec8c5c98572a7b7788bb9b3453` |
| `mt7622-ram-1ddr-bl2.bin` / `mt7622-ram-2ddr-bl2.bin` | 上游目标顺带生成的串口/RAM 救砖工具文件（非日常刷机文件） | 见 `SHA256SUMS` |

---

## 二、物理分区合同（10 分区，无 NMBM）

| 分区 | 偏移（字节） | 大小（字节） | 说明 |
| --- | ---: | ---: | --- |
| `Preloader` / `ATF` / `u-boot` | `0` ~ `1310720` | 共 `1.25 MiB` | **原厂保留，不要擦写** |
| `u-boot-env` / `bdata` | `1310720` ~ `1835008` | `512 KiB` | 环境与出厂参数 |
| `factory` | `1835008` | `524288` (512 KiB) | MAC 与无线校准（**必须备份**） |
| `crash` / `crash_log` | `2359296` ~ `2883584` | `512 KiB` | 崩溃记录 |
| `ubi-loader` | `2883584` | `524288` (512 KiB) | 二级链式 U-Boot（`ubi-loader.itb`） |
| `ubi` | `3407872` | `120061952` (114.5 MiB) | 系统 FIT 镜像分区（`117248 KiB`） |

---

## 三、刷写步骤

### 场景 A：已在 OpenWrt/ImmortalWrt（`ubi-loader` 布局）升级
1. 在 `firmware/images/` 执行 `sha256sum -c SHA256SUMS` 确认校验通过。
2. 浏览器登录路由器 LuCI → 「系统 → 备份与升级」→ 上传 `immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-squashfs-sysupgrade.itb`（大版本跨 24.10 → 25.12 建议**取消勾选保留配置**，避免旧配置冲突）。

### 场景 B：首次从小米原厂系统切换（需先解锁 Telnet/SSH 并备份 `factory`）
1. 只读备份原厂 `factory`、`bdata`、`u-boot-env` 及整片闪存。
2. 确认原厂支持或已解锁 MTD 写入后，按 OpenWrt/ImmortalWrt `mt7622` 官方指南将 `factory.bin` 写入对应 `kernel`/`ubi` 分区（或先写入 `ubi-loader.itb` 再通过 TFTP `192.168.1.254` 引导升级 `squashfs-sysupgrade.itb`）。
3. **切勿**写入 `Preloader`、`ATF`、`u-boot` 与 `factory` 分区。
