# Cudy TR3000 v1 (`tr3000`) 刷机与产物文件详细说明

> **验证状态**：**已真机验证（`verified`）** —— Lite、Full 与 128M 多布局 DHCP U-Boot 均已在真机完成验证。
> **硬件警告**：本目录所有产物仅适用于 **128 MiB SPI-NAND** 版本的 Cudy TR3000 v1（`MT7981B`）。**严禁**将 256 MiB 版本的固件或 U-Boot 刷入 128 MiB 设备，也不要把 `uboot/` 下的 BL2/FIP 与 `full/` / `lite/` 下的系统固件混刷到错误分区。

---

## 一、目录文件清单与 SHA-256 核对

### 1. U-Boot 启动链（`uboot/images/`）

| 文件名 | 作用与刷写目标 | SHA-256 |
| --- | --- | --- |
| `bl2-mt7981_cudy_tr3000-v1_2025_md5-d5a06321f672909faa21e30abdef2381.bin` | MediaTek BL2 Preloader（`bl2` 分区） | `ae8e31fafe3c0b83d29ff422141d6485378c37e0bac4ccfb087b5f8e0dfe16cf` |
| `fip-mt7981_cudy_tr3000-v1_2025-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-cc0772c15caa7b754efffa76be5ba9df.bin` | 多布局 DHCP + Web Failsafe FIP（`fip` 分区，支持 112M 布局） | `b5e37206d483397e563b3ad01c33057443934b1244588b4f7a1f7f268b42b89a` |
| `SHA256SUMS` | 上述启动链文件校验和清单 | — |

### 2. Full 家庭路由版固件（`full/firmware/`）

| 文件名 | 作用与刷写目标 | SHA-256 |
| --- | --- | --- |
| `TR3000-128M-112M-Full-immortalwrt-mediatek-filogic-cudy_tr3000-v1-ubootmod-squashfs-sysupgrade.bin` | **Full 版系统固件**（`ubootmod` 112M 布局，供 U-Boot Web 恢复或 LuCI 升级使用） | `9471ccd4f3b1cb96e7298f2a421039d22f6c848ce5868750c6a22618a3a7a300` |
| `SHA256SUMS` | 校验和清单 | — |

### 3. Lite 工业现场版固件（`lite/firmware/`）

| 文件名 | 作用与刷写目标 | SHA-256 |
| --- | --- | --- |
| `immortalwrt-mediatek-filogic-cudy_tr3000-v1-ubootmod-squashfs-sysupgrade.bin` | **Lite 版系统固件**（`ubootmod` 112M 布局，含 Access 接入段与工业 `plant` 段） | `72bd803152021f33fc7aea288563c12f3d8b195aef64a2750c5989fbab7a2080` |
| `SHA256SUMS` | 校验和清单 | — |

---

## 二、刷写前必须完成

1. **校验文件完整性**：在目标子目录执行 `sha256sum -c SHA256SUMS`，确认全部显示 `OK`。
2. **整片闪存与 `Factory` 只读备份**：刷入新 U-Boot 或切换 112M 布局前，先备份原厂 `bl2`、`u-boot-env`、`Factory`（无线校准与 MAC）、`fip` 及整片闪存，并存放在离线本地目录。
3. **有线直连操作**：全程使用网线直连路由器 **LAN** 口，不要在 Wi-Fi 下刷写 U-Boot 或跨布局升级。

---

## 三、刷写步骤

### 阶段 1：刷入多布局 DHCP U-Boot（如设备尚未安装）

1. 若当前是旧版 U-Boot：路由器断电 → 按住 **Reset** 键不放再上电 → 保持 **5–8 秒**直到红灯常亮/闪烁后松手。
2. 电脑网卡配置静态 IP `192.168.1.2`（掩码 `255.255.255.0`，网关 `192.168.1.1`），浏览器访问 `http://192.168.1.1`。
3. 先在 Web 恢复页面（或专用 BL2/FIP 页面）确认设备型号为 TR3000 128M，按页面提示刷入 `bl2-...bin` 与 `fip-...bin`（如已具备同源多布局 U-Boot，可跳过本阶段）。
4. 重启并再次按住 Reset 键进入新 U-Boot：新 U-Boot 自带 DHCP，电脑无需设静态 IP 即可拿到 `192.168.1.x`，访问 `http://192.168.1.1` 可看到多布局选项（含 **112M / immortalwrt-112m**）。

### 阶段 2：刷入系统固件（Full 或 Lite 二选一）

1. 断电 → 按住 **Reset** 上电 5–8 秒进入新 U-Boot Web 恢复界面（`http://192.168.1.1`）。
2. 在分区布局（MTD Layout）下拉菜单中选择 **`immortalwrt-112m`（112M）**。
3. 上传对应固件：
   - 家庭全功能路由：选择 `full/firmware/TR3000-128M-112M-Full-...-squashfs-sysupgrade.bin`。
   - 工业现场访问网关：选择 `lite/firmware/immortalwrt-...-squashfs-sysupgrade.bin`。
4. 点击更新并等待 **2–3 分钟** 自动重启完成（期间切勿断电）。
5. 后续在同为 112M 布局的固件之间升级，可直接在 LuCI「系统 → 备份与升级」上传对应 `squashfs-sysupgrade.bin`。
