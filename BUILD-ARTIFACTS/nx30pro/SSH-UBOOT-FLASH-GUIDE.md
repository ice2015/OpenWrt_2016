# H3C Magic NX30 Pro (`nx30pro`) SSH 刷新 U-Boot 详细操作指南

> **状态提示**：本机型尚未做过真机实测（`candidate`）。
> **安全红线**：不同底包（原厂固件 / 21.02 / 24.10 / 是否开启 NMBM）下 `/proc/mtd` 的 `mtd` 编号、分区名大小写及读写锁状态均可能不同。**切勿在未核对真机 `cat /proc/mtd` 输出前盲目套用 `mtd0`/`mtd4` 写入命令。**

---

## 一、阶段 1：SSH 只读侦察（确认分区与工具）

通过有线连接路由器 LAN 口并登录 SSH 后，先执行以下只读命令收集环境信息：

```sh
cat /etc/openwrt_release 2>/dev/null || cat /etc/os-release
cat /proc/mtd
dmesg | grep -i -E "nand|spi|mt7981|nmbm|boot"
which mtd nanddump nandwrite
```

需要重点核对：
1. `/proc/mtd` 中是否能看到 `nmbm0`（NMBM 逻辑分区）以及 `bl2`、`fip`、`Factory`、`u-boot-env` 各自的 **mtd 设备名** 与 **容量**（`bl2` 需 ≥ 1 MiB，`fip` 需 ≥ 2 MiB）。
2. 如果设备**已经刷过第三方多布局 U-Boot**，建议优先重启进入 U-Boot 网页恢复界面（`http://192.168.1.1/`）升级 `bl2`/`fip`（网页端会自动校验 `SPINAND!` 头并回读校验），比 SSH 直接写闪存更安全。

---

## 二、阶段 2：只读备份关键分区并下载到电脑（必须先做）

在执行任何写入操作前，先把关键分区备份到路由器内存 `/tmp/backup/` 并用 `scp` 传回电脑本地保存：

```sh
# 注意：下方 mtd0/mtdX/mtdY/mtdZ 请严格按第 1 步 cat /proc/mtd 的实际名称替换
mkdir -p /tmp/backup
cat /dev/mtd0 > /tmp/backup/bl2.bin          # 对应 bl2
cat /dev/mtdX > /tmp/backup/u-boot-env.bin   # 对应 u-boot-env
cat /dev/mtdY > /tmp/backup/Factory.bin      # 对应 Factory（含无线校准与 MAC，极其重要）
cat /dev/mtdZ > /tmp/backup/fip.bin          # 对应 fip
# 若存在 pdt_data / pdt_data_1 / exp / plugin，也应一并备份（112M 布局会合并这片空间）

cd /tmp/backup && sha256sum *.bin > SHA256SUMS
```

在电脑端将备份拉回本地保存后，再清理 `/tmp/backup` 释放路由器内存：

```sh
# 在电脑端执行
scp -O root@<路由器IP>:/tmp/backup/* ./nx30pro-backup/
```

---

## 三、阶段 3：上传 U-Boot 文件到 `/tmp` 并校验 SHA-256

将 `BUILD-ARTIFACTS/nx30pro/uboot/images/` 下的两个镜像上传至路由器 `/tmp/`：
- BL2：`bl2-mt7981_h3c_magic-nx30-pro_SP1_md5-d790ec64347cf25ace5ec867f0bbb113.img`
- FIP：`fip-mt7981_h3c_magic-nx30-pro_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-b89addb7e585fe8848948a3af85512b2.bin`

在路由器 SSH 中计算并核对 SHA-256，必须与下表完全一致：

| 文件 | 目标分区 | 期望 SHA-256 |
| --- | --- | --- |
| `bl2-...img` | `bl2`（1 MiB） | `6498a8e73fc331dd533d9466839453cc9ef66e2464b0a179c95d7950e4e7298e` |
| `fip-...bin` | `fip`（2 MiB） | `c0ea269471d40a2431ba3dcf067123098b122dbe1000d8e1bc12f423d3b6bd43` |

---

## 四、阶段 4：核对分区后按顺序写入

1. **先确认再写入**：根据阶段 1 的 `cat /proc/mtd` 与 `dmesg` 结果，确认 `bl2` 与 `fip` 分区存在、大小足够、地址空间与 NMBM 匹配且未被内核锁定为只读。
2. **固定写入顺序**：**先写 `bl2` 分区 → 确认无 I/O 报错 → 再写 `fip` 分区**。
3. **进入 Web 恢复验证**：
   - 重启设备并按住 **Reset** 键进入 U-Boot Web 恢复界面（`http://192.168.1.1/`，支持 DHCP 自动获取 `192.168.1.x` 或静态 `192.168.1.2`）。
   - 确认页面显示 **`immortalwrt-112m`** 默认布局后，再上传 `firmware/images/immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-sysupgrade.bin` 完成系统刷写。
