# H3C Magic NX30 Pro 112M (`nx30pro`) 固件常用设置与使用说明书

> 适用产物：`firmware/images/immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-*.bin`（基于 `hanwckf/immortalwrt-mt798x` Kernel 5.4，`full` 变体）。

---

## 一、首次开机与初始化步骤

1. **连接网线**：将电脑连接至路由器 **LAN** 口（勿接 WAN 口）。
2. **访问管理后台**：通过 DHCP 获取 `192.168.1.x`（或以固件首次开机实际分配网段为准）后，浏览器打开 **`https://192.168.1.1`**（或 `http://192.168.1.1`）。
3. **设置管理员密码与无线**：
   - 在「系统 → 管理权」立即设置 `root` 密码并保存。
   - 在「网络 → 无线」设置 2.4G / 5G Wi-Fi SSID、国家代码（`CN`）与 WPA2/WPA3 密码并启用射频。
4. **WAN 口 MAC 校验**：本机型使用 `/etc/nx30pro/wan-mac` 配合启动脚本锁定 WAN MAC，首次联网前可在「网络 → 接口」确认 WAN 口 MAC 地址与机身标签一致。

---

## 二、内置常用软件与功能（`full` 集合）

| 类别 | 内置软件 / 功能 | 说明 |
| --- | --- | --- |
| 基础管理 | `luci-ssl-openssl`、中文包、`luci-theme-argon` | HTTPS 管理与 Argon 主题 |
| 代理与分流 | `luci-app-homeproxy` + `sing-box` | 透明代理与规则分流（默认未启用） |
| 组网与穿透 | `wireguard`（内核/工具/LuCI）、`tailscale`（CLI）、`frpc` | WireGuard、Tailscale 命令行组网、FRP 客户端 |
| 动态域名与流控 | `luci-app-ddns`（Cloudflare）、`luci-app-sqm`、`nlbwmon` | 动态域名、SQM 降延迟、流量统计 |
| 运维与诊断 | `luci-app-ttyd`、`luci-app-wol`、`openssh-sftp-server`、`iperf3`、`mtr-nojson`、`tcpdump-mini` | 网页终端、远程唤醒、SFTP、测速与抓包 |

---

## 三、常用排障与检查命令

```sh
cat /proc/mtd                   # 核对当前是否为 112M 分区布局
ubinfo -a                       # 检查 UBI 卷与剩余可用空间
ip link show                    # 检查 eth0/eth1 与 WAN MAC 是否正常
dmesg | grep -Ei 'nand|nmbm'    # 查看 SPI-NAND / NMBM 初始化日志
```
