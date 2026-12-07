# Xiaomi Mi Router WR30U (`wr30u`) 固件常用设置与使用说明书

> 适用产物：`firmware/images/immortalwrt-mediatek-filogic-xiaomi_mi-router-wr30u-ubootmod-squashfs-sysupgrade.itb`（基于 **ImmortalWrt 25.12** / Kernel 6.12，`full` 变体）。

---

## 一、首次开机与初始化步骤

1. **有线接入**：电脑网线接入路由器 **LAN** 口，自动获取 `192.168.1.x` IP。
2. **登录管理页**：浏览器访问 **`https://192.168.1.1`**（HTTPS 自签名证书，放行即可；如未强制跳转也可尝试 `http://192.168.1.1`）。
3. **完成基础配置**：
   - 立即设置 `root` 登录密码（「系统 → 管理权」）。
   - 配置 WAN 口拨号（PPPoE 或 DHCP 上网，「网络 → 接口 → WAN」）。
   - 开启并加密 2.4G / 5G Wi-Fi 6 无线网络（「网络 → 无线」，国家代码选择 `CN`）。

---

## 二、ImmortalWrt 25.12 `full` 内置常用插件

相比 24.10，ImmortalWrt 25.12 额外集成了 **Tailscale Web 界面（`luci-app-tailscale-community`）**：

| 类别 | 内置软件 / LuCI 入口 | 说明 |
| --- | --- | --- |
| 界面与主题 | `luci-ssl-openssl`、简体中文、`luci-theme-argon` | HTTPS 管理后台与 Argon 主题自定义 |
| Tailscale 组网 | `tailscale` + **`luci-app-tailscale-community`** | 直接在 LuCI 网页登录/管理 Tailscale 异地组网与子网路由 |
| 代理与分流 | `luci-app-homeproxy` + `sing-box` | 现代化的 sing-box 透明代理界面 |
| 隧道与穿透 | `luci-proto-wireguard`、`wireguard-tools`、`frpc` | WireGuard 点对点/服务端隧道、FRP 内网穿透 |
| 域名与流控 | `luci-app-ddns`（Cloudflare）、`luci-app-sqm`、`nlbwmon` | Cloudflare DDNS、SQM 抗缓冲膨胀、终端流量统计 |
| 运维诊断工具 | `luci-app-ttyd`、`luci-app-wol`、`openssh-sftp-server`、`iperf3`、`mtr-nojson`、`tcpdump-mini` | 网页终端、局域网唤醒、SFTP、带宽/丢包测试与抓包 |

---

## 三、常用维护命令（SSH / `ttyd`）

```sh
uname -a                        # 确认 Kernel 6.12 与系统架构
cat /proc/mtd                   # 检查闪存分区表是否符合预期
df -h                           # 查看 112 MiB UBI overlay 剩余空间
/etc/init.d/tailscale status    # 查看 Tailscale 服务状态
```
