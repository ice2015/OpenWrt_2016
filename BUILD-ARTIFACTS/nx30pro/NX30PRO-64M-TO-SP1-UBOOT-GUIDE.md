# H3C Magic NX30 Pro (`nx30pro`) 从 64M 旧版 U-Boot 切换至项目 `SP1` U-Boot 操作指南

本文整理自针对设备已刷入 `BUILD-ARTIFACTS/nx30pro/uboot.bin`（64M 单布局旧版 U-Boot）的二进制核验结果，以及通过 **路径 A（64M OpenWrt SSH）** 切换至本项目编译的 `SP1` 多布局 DHCP U-Boot 并刷入 112M 固件的完整操作指令。

> **安全与状态提示**
> 1. 本项目 NX30 Pro 的 `SP1` U-Boot（Run `46096386417`）与 112M 固件（Run `46832800328`）在仓库中仍标记为 **`candidate`（未真机实测）**。
> 2. **切勿盲目套用 `mtd0`/`mtd4`**：不同 64M 底包的 `/proc/mtd` 编号、分区名大小写（如 `Factory`/`factory`）与只读锁状态可能不同，下文 `<mtd_...>` 占位符必须按阶段 1 真实输出替换。
> 3. 写入前必须先在 64M 系统中完成只读备份并传回电脑保存。

---

## 一、 现有 `uboot.bin` 的二进制核验与切换路径对比

### 1. `BUILD-ARTIFACTS/nx30pro/uboot.bin` 实测信息

| 检查项 | 实测值 | 说明 |
| :--- | :--- | :--- |
| **文件大小 / 修改日期** | `695273` 字节 / `2023-07-08` | 本地未追踪文件（非本项目 CI 产物） |
| **SHA-256** | `810bee2d560b4d0f7f10bdb2c162c771ae9e90a5307c61a6e0d4f3e8f06ca260` | 与本项目 `SHA256SUMS` 不匹配 |
| **内嵌 DTB 板型** | `mt7981-360-t7` | 360 T7 板型设备树，并非 NX30 Pro |
| **U-Boot / ATF 版本** | `U-Boot 2022.07-rc3 (May 29 2023)` / `v2.7(release):20221201-dirty` | 无 DHCP，仅静态 `192.168.1.1` / `192.168.1.2` |
| **内置分区表** | `nmbm0:1024k(bl2),512k(u-boot-env),2048k(factory),2048k(fip),64M(ubi)` | 仅支持 **64M `ubi`**，无法直接启动 112M 固件 |
| **内置网页页面** | `/index.html`、`/uboot.html`、`/bl2.html`、`/gpt.html` | **无网页备份功能**；更新 BL2/FIP 后会**自动重启** |

### 2. 两条切换路径对比

* **路径 A（推荐）：在 64M OpenWrt 的 SSH 中完成备份并一次性顺序写入 `bl2` → `fip`**
  * 可先读取 `/proc/mtd` 与 `dmesg`，完成全部分区备份并 `scp` 回电脑；
  * 可在同一次 SSH 会话中**连续写入 `bl2` 和 `fip` 后再重启**，避免重启时出现新旧 BL2/FIP 跨代混搭的风险。
* **路径 B（不推荐）：直接通过旧 U-Boot 网页 `/bl2.html` 与 `/uboot.html` 刷入**
  * 无法导出备份 `Factory` 与原始分区；
  * 每次上传完即自动重启，必定经历一次“新 BL2 + 旧 2023 `360-t7` FIP”或“旧 BL2 + 新 2025 `SP1` FIP”的跨代启动（无真机兼容证据，一旦不兼容将无法进 Web 恢复，需串口/编程器救砖）。

---

## 二、 路径 A 完整操作指令

### 阶段 0：在电脑端下载产物并校验（PowerShell）

在仓库根目录执行：

```powershell
# 1. 拉取项目编译的 NX30 Pro U-Boot（Run 46096386417）与 112M 固件（Run 46832800328）
gh run download 46096386417 -n nx30pro-uboot-candidate-112m -D BUILD-ARTIFACTS/nx30pro/uboot
gh run download 46832800328 -n nx30pro-firmware-candidate-112m -D BUILD-ARTIFACTS/nx30pro/firmware

# 2. 核对下载文件的 SHA-256
Get-FileHash -Algorithm SHA256 BUILD-ARTIFACTS\nx30pro\uboot\images\bl2-*.img, BUILD-ARTIFACTS\nx30pro\uboot\images\fip-*.bin
```

期望 SHA-256（与 `BUILD-ARTIFACTS/nx30pro/uboot/images/SHA256SUMS` 一致）：
* `bl2-mt7981_h3c_magic-nx30-pro_SP1_md5-d790ec64347cf25ace5ec867f0bbb113.img`：
  `6498A8E73FC331DD533D9466839453CC9EF66E2464B0A179C95D7950E4E7298E`
* `fip-mt7981_h3c_magic-nx30-pro_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-b89addb7e585fe8848948a3af85512b2.bin`：
  `C0EA269471D40A2431BA3DCF067123098B122DBE1000D8E1BC12F423D3B6BD43`

---

### 阶段 1：SSH 只读侦察（路由器端）

若设备尚未安装可进 SSH 的 64M 系统，先通过当前 U-Boot 刷入一个适配 NX30 Pro 的 64M OpenWrt 固件并连接 LAN 口登录 SSH（`ssh root@<路由器IP>`），执行只读检查：

```sh
cat /etc/openwrt_release 2>/dev/null || cat /etc/os-release
cat /proc/mtd
dmesg | grep -i -E "nand|spi|mt7981|nmbm|boot"
which mtd nanddump nandwrite
ls /lib/modules/*/mtd-rw* 2>/dev/null
```

根据 `cat /proc/mtd` 核对并记录以下对应设备名与大小：
* `<mtd_bl2>`（`bl2`）：大小须 ≥ `00100000`（1 MiB）
* `<mtd_env>`（`u-boot-env`）：大小通常为 `00080000`（512 KiB）
* `<mtd_factory>`（`Factory` 或 `factory`）：大小须 ≥ `00200000`（2 MiB）
* `<mtd_fip>`（`fip`）：大小须 ≥ `00200000`（2 MiB）
* 如有 `pdt_data`、`pdt_data_1`、`exp`、`plugin` 或物理整片设备（master 行），一并记录。

---

### 阶段 2：全量只读备份并传回电脑（路由器端 + 电脑端）

**1. 在路由器 SSH 中备份分区**（将 `<mtd_...>` 替换为阶段 1 确认的真实编号，如 `mtd0`）：

```sh
mkdir -p /tmp/backup
cat /dev/<mtd_bl2>     > /tmp/backup/bl2.bin
cat /dev/<mtd_env>     > /tmp/backup/u-boot-env.bin
cat /dev/<mtd_factory> > /tmp/backup/Factory.bin
cat /dev/<mtd_fip>     > /tmp/backup/fip.bin

# 若存在 pdt_data / pdt_data_1 / exp / plugin，按实际 mtd 编号一并导出（112M 布局会合并回收这些空间）
# 若装有 nanddump 且确认了物理整片 mtd 设备，建议额外导出整片闪存备份

cd /tmp/backup && sha256sum *.bin > SHA256SUMS
ls -lh /tmp/backup
```

**2. 在电脑 PowerShell 中拉回本地保存**：

```powershell
mkdir -Force .\nx30pro-backup
scp -O root@<路由器IP>:/tmp/backup/* .\nx30pro-backup\
```

确认本地 `.\nx30pro-backup\` 文件完整后，回到路由器 SSH 清理内存：

```sh
rm -rf /tmp/backup
```

---

### 阶段 3：上传 `bl2` 与 `fip` 到 `/tmp/` 并校验（电脑端 + 路由器端）

**1. 在电脑 PowerShell 中上传**：

```powershell
scp -O BUILD-ARTIFACTS\nx30pro\uboot\images\bl2-mt7981_h3c_magic-nx30-pro_SP1_md5-d790ec64347cf25ace5ec867f0bbb113.img root@<路由器IP>:/tmp/bl2.img
scp -O BUILD-ARTIFACTS\nx30pro\uboot\images\fip-mt7981_h3c_magic-nx30-pro_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-b89addb7e585fe8848948a3af85512b2.bin root@<路由器IP>:/tmp/fip.bin
```

**2. 在路由器 SSH 中校验哈希**（必须与期望值逐字一致）：

```sh
sha256sum /tmp/bl2.img /tmp/fip.bin
```

期望输出：
* `6498a8e73fc331dd533d9466839453cc9ef66e2464b0a179c95d7950e4e7298e  /tmp/bl2.img`
* `c0ea269471d40a2431ba3dcf067123098b122dbe1000d8e1bc12f423d3b6bd43  /tmp/fip.bin`

---

### 阶段 4：按顺序写入 `bl2` → `fip`（路由器端）

> **注意**
> * 必须在同一次 SSH 会话里**先写 `bl2`，确认无报错后紧接着写 `fip`，中间不要重启**。
> * 若 `mtd write` 提示只读（read-only）退出，**立即停止**，不要强行重启或继续写入，需先检查是否需要加载 `mtd-rw` 模块。

将 `<mtd_bl2>` 与 `<mtd_fip>` 替换为阶段 1 确认的真实编号：

```sh
# 1. 先写入 BL2，确认无报错再执行下一步
mtd write /tmp/bl2.img /dev/<mtd_bl2>

# 2. 紧接着写入 FIP
mtd write /tmp/fip.bin /dev/<mtd_fip>

# 3. 确认两步均成功无 I/O 报错后，同步并重启
sync
reboot
```

---

### 阶段 5：验证新 U-Boot 并刷入 112M 固件

1. 重启时按住 **Reset** 键上电进入新版 U-Boot Web 恢复界面（`http://192.168.1.1/`，支持 DHCP 自动获取 IP，或静态 IP `192.168.1.2`）。
2. 确认界面已切换为 `SP1` 多布局 DHCP U-Boot，且当前布局显示 **`immortalwrt-112m`**。
3. 在首页上传 `BUILD-ARTIFACTS\nx30pro\firmware\images\immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-factory.bin`（SHA-256：`eb08e0b9bb99d8a4d941cc6530b0b5e418eb89de1c54770002b214da1e0ddbb9`），等待 2~3 分钟重启完成。
