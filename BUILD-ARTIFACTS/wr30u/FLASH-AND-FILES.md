# Xiaomi Mi Router WR30U (`wr30u`) 刷机与产物文件详细说明

> **验证状态**：`planned`（**尚未在真机硬件验证**）。
> **重要兼容性提示（`UNRESOLVED`）**：
> `uboot/` 目录的 U-Boot（`bl-mt798x-dhcpd`, `VARIANT=default`）启用了 `CONFIG_ENABLE_NAND_NMBM=y`（`nmbm0` 与 `Nvram` 环境分区），而 `firmware/` 目录下 ImmortalWrt 25.12 `xiaomi_mi-router-wr30u-ubootmod` 固件的内核设备树采用无 `mediatek,nmbm` 的原始 `spi-nand0` 固定分区与 `UBOOTENV_IN_UBI=1`。两者在真机坏块下的运行时兼容性尚未验证，**刷写前必须完成整片闪存与 `factory`/`Bdata`/`Nvram` 备份，并确保有 UART/TFTP 救砖能力。**

---

## 一、目录文件清单与 SHA-256 核对

### 1. U-Boot 启动链（`uboot/images/`）

| 文件名 | 作用与刷写目标 | SHA-256 |
| --- | --- | --- |
| `bl2-mt7981_xiaomi_wr30u_SP1_md5-a78c4a83f6b0751824502263c8ae9394.img` | MediaTek `SPINAND!` BL2 Preloader（`bl2` 分区） | `8a674c5398db3d75b597ee2d30b168e0ae3f22768255962241b278be164d3ce2` |
| `fip-mt7981_xiaomi_wr30u_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-7e13379e81a5ca43f1f3cd5047eac5b4.bin` | 多布局 DHCP + Web Failsafe FIP（`fip` 分区，通过补丁将默认布局锁定为 **`immortalwrt-112m`**，禁用 `TELNETD`/`CONSOLE`/`ENV`） | `8c0400085dc76cc55bc8d647d1f68bed88b146c34285bf5b3b7542111b8d48f2` |
| `SHA256SUMS` | 启动链校验和清单 | — |

### 2. 系统固件（`firmware/images/`）

| 文件名 | 作用与刷写目标 | SHA-256 |
| --- | --- | --- |
| `immortalwrt-mediatek-filogic-xiaomi_mi-router-wr30u-ubootmod-squashfs-sysupgrade.itb` | **主系统升级包**（Full 112M FIT 镜像，刷写此文件） | `2e9336b401f195480f2d7c49450ba64151971fad21cf36c5a66bebd9a84e932e` |
| `immortalwrt-mediatek-filogic-xiaomi_mi-router-wr30u-ubootmod-initramfs-recovery.itb` | 内存临时恢复系统（仅用于 U-Boot 内存启动救砖，**非**日常系统包） | `2c600c920a6663bcb1a8916181739214f7aeaaa380961e7a3b6573d7b1f4f88b` |
| `immortalwrt-mediatek-filogic-xiaomi_mi-router-wr30u-ubootmod-initramfs-factory.ubi` | ImmortalWrt 上游生成的 factory UBI 镜像（**注意**与 NMBM 布局差异） | `fe449067eacff5e5cde014b2d1af3f0fae0bf2b482f3003592232b7e8ddf99da` |
| `immortalwrt-mediatek-filogic-xiaomi_mi-router-wr30u-ubootmod-preloader.bin` | ImmortalWrt 树内编出的 preloader（使用独立 `uboot/` BL2 时**勿混刷**） | `218062cf6ebc9c2c03ca4bb5c8a2d33e73142e0a0549e6c2ae30bbecf99a7776` |
| `mt798*-ram-*-bl2.bin` | 上游目标顺带产出的 UART 内存救砖用 BL2（非日常刷机文件） | 见 `SHA256SUMS` |

---

## 二、刷写步骤（仅供持机人确认风险后操作）

1. **校验与备份**：分别在 `uboot/images/` 与 `firmware/images/` 执行 `sha256sum -c SHA256SUMS`；只读备份路由器原厂 `bl2`、`Nvram`、`Bdata`、`factory`、`fip` 与整片闪存。
2. **刷入 U-Boot**：在已取得 Shell 权限的原厂/OpenWrt 环境或既有恢复模式下，写入 `uboot/images/` 中的 BL2（`bl2-...img`）与 FIP（`fip-...bin`）。
3. **进入 Web 恢复**：断电 → 按住 **Reset** 上电 5–8 秒 → 网线直连 LAN 口（DHCP 自动拿 IP，或静态 `192.168.1.2`）→ 浏览器打开 `http://192.168.1.1`。
4. **确认布局与刷入固件**：确认页面当前布局为 **`immortalwrt-112m`**，选择 `immortalwrt-mediatek-filogic-xiaomi_mi-router-wr30u-ubootmod-squashfs-sysupgrade.itb` 上传刷写，等待自动重启。
5. **首次启动观察**：如通过串口观察到 NMBM vs FDT 告警或挂载异常，请立即停止进一步写入并用原厂备份恢复。
