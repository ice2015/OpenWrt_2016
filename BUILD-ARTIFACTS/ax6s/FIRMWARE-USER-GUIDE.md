# Xiaomi Redmi AX6S (`ax6s` / RB03) 固件常用设置与使用说明书

> 适用产物：`firmware/images/immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-squashfs-sysupgrade.itb`（基于 **ImmortalWrt 25.12** / Kernel 6.12，`full` 变体）。

---

## 一、首次开机与初始化步骤

1. **有线接入**：电脑网线连接路由器 **LAN** 口，自动获取 `192.168.1.x` 地址。
2. **登录管理页**：浏览器访问 **`https://192.168.1.1`**（自签名 HTTPS 证书放行后进入 LuCI；若未开启跳转也可访问 `http://192.168.1.1`）。
3. **基础网络与无线设置**：
   - 在「系统 → 管理权」设置非空 `root` 密码。
   - 在「网络 → 接口 → WAN」配置宽带拨号（PPPoE）或动态 IP（DHCP）。
   - 在「网络 → 无线」启用 2.4G（MT7622）与 5G Wi-Fi 6（MT7915），设置国家代码 `CN` 与无线密码。

---

## 二、ImmortalWrt 25.12 `full` 内置常用功能

本固件包含完整 `full` 集合及 25.12 专属 **`luci-app-tailscale-community`**：

| 类别 | 内置软件 / LuCI 入口 | 说明 |
| --- | --- | --- |
| 界面与主题 | `luci-ssl-openssl`、简体中文、`luci-theme-argon` | HTTPS Web 控制台与 Argon 主题 |
| 异地组网 | `tailscale` + **`luci-app-tailscale-community`** | 支持在 LuCI 界面一键授权登录 Tailscale、配置出口节点与子网路由 |
| 代理与分流 | `luci-app-homeproxy` + `sing-box` | sing-box 内核的透明代理与分流 |
| 隧道与穿透 | `luci-proto-wireguard`、`wireguard-tools`、`frpc` | WireGuard 隧道与 FRP 内网穿透客户端 |
| 动态域名与流控 | `luci-app-ddns`（Cloudflare）、`luci-app-sqm`、`nlbwmon` | Cloudflare DDNS、SQM 智能流控、设备流量监控 |
| 运维诊断工具 | `luci-app-ttyd`、`luci-app-wol`、`openssh-sftp-server`、`iperf3`、`mtr-nojson`、`tcpdump-mini` | 网页终端、网络唤醒、SFTP、内网测速与诊断抓包 |

---

## 三、常用维护命令（SSH / `ttyd`）

```sh
uname -a                        # 查看 Kernel 6.12 内核信息
cat /proc/mtd                   # 核对 10 分区物理布局与 ubi-loader/ubi
df -h && free -m                # 查看 114.5 MiB UBI 可用空间与内存状态
iw dev                          # 查看 2.4G/5G 无线接口状态
```
