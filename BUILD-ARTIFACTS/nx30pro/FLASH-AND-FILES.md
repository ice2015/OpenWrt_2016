# H3C Magic NX30 Pro 112M (`nx30pro`) 刷机与产物文件详细说明

> **验证状态**：**候选产物（`candidate`，尚未在真机硬件验证）**。
> **风险提示**：切换到 `immortalwrt-112m` 会合并原厂 `pdt_data`、`pdt_data_1`、`exp`、`plugin` 分区。**在刷写前必须完成整片闪存、`Factory`、`Nvram` 与原厂固件备份，并确认你拥有独立的 UART/TFTP 恢复手段。**

---

## 一、目录文件清单与 SHA-256 核对

### 1. U-Boot 启动链（`uboot/images/`）

| 文件名 | 作用与刷写目标 | SHA-256 |
| --- | --- | --- |
| `bl2-mt7981_h3c_magic-nx30-pro_SP1_md5-d790ec64347cf25ace5ec867f0bbb113.img` | MediaTek `SPINAND!` BL2 Preloader（`bl2` 分区） | `6498a8e73fc331dd533d9466839453cc9ef66e2464b0a179c95d7950e4e7298e` |
| `fip-mt7981_h3c_magic-nx30-pro_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-b89addb7e585fe8848948a3af85512b2.bin` | `SP1` 限制版恢复 UI 多布局 DHCP FIP（`fip` 分区，默认布局锁定 `immortalwrt-112m`，禁用了 `TELNETD`/高危恢复选项） | `c0ea269471d40a2431ba3dcf067123098b122dbe1000d8e1bc12f423d3b6bd43` |
| `SHA256SUMS` | 启动链校验和清单 | — |

### 2. 系统固件（`firmware/images/`）

| 文件名 | 作用与刷写目标 | SHA-256 |
| --- | --- | --- |
| `immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-factory.bin` | 工厂镜像（供初次切换布局或 U-Boot 恢复写入） | `eb08e0b9bb99d8a4d941cc6530b0b5e418eb89de1c54770002b214da1e0ddbb9` |
| `immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-sysupgrade.bin` | 系统升级包（供已有 112M 布局下的 U-Boot Web 恢复或 LuCI 升级使用） | `835eb156f7916b35d467aee0d94bb39bd0d869905cb9c9cb56a3811cb02c4e4c` |
| `SHA256SUMS` | 固件校验和清单 | — |

---

## 二、112 MiB NMBM 分区合同摘要

| 分区 | 偏移（字节） | 大小（字节） | 说明 |
| --- | ---: | ---: | --- |
| `bl2` | `0` | `1048576` (1 MiB) | BL2 Preloader |
| `u-boot-env` | `1048576` | `524288` (512 KiB) | U-Boot 环境变量 |
| `Factory` | `1572864` | `2097152` (2 MiB) | 无线校准与 MAC |
| `fip` | `3670016` | `2097152` (2 MiB) | FIP（BL31 + U-Boot） |
| `ubi` | `5767168` | `117440512` (112 MiB) | ImmortalWrt 112M UBI 分区 |

---

## 三、刷写步骤（需人工确认授权后执行）

### 前置检查
1. 进入各自 `images/` 目录执行 `sha256sum -c SHA256SUMS` 确认校验通过。
2. 提前做好整片闪存与 `Factory` 只读备份；若已部署 WAN MAC 保留方案，准备好 `/etc/nx30pro/wan-mac`。

### 阶段 1：部署 `SP1` 多布局 DHCP U-Boot
1. 通过有线直连路由器 LAN 口，在已解锁的 OpenWrt/SSH 或现有 U-Boot 恢复界面按 `bl2` → `fip` 顺序刷入 `uboot/images/` 下的 BL2 与 FIP（写入前核对 `/proc/mtd` 与分区大小，SSH 详细步骤见 [SSH-UBOOT-FLASH-GUIDE.md](SSH-UBOOT-FLASH-GUIDE.md)）。
2. 断电后按住 **Reset** 键上电进入 U-Boot Web 恢复界面（DHCP 自动分配或静态 `192.168.1.2` 访问 `http://192.168.1.1`），确认界面显示 `immortalwrt-112m` 默认布局。

### 阶段 2：刷入 112M 候选固件
1. 在 U-Boot Web 恢复界面确认布局为 **`immortalwrt-112m`**。
2. 上传 `firmware/images/immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-sysupgrade.bin`（或按需使用 `-factory.bin`）。
3. 等待 2–3 分钟重启完成，通过网线连接 LAN 口检查能否获取 IP 并登录管理界面。
