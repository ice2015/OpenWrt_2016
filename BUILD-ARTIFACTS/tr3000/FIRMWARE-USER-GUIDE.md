# Cudy TR3000 v1 (`tr3000`) 固件常用设置与使用说明书

> 适用产物：`full/firmware/`（家庭全功能版）与 `lite/firmware/`（工业现场接入版）。

---

## 一、首次开机与网络接入

1. **有线接入**：用网线连接路由器 **LAN** 口与电脑，电脑通过 DHCP 自动获取 `192.168.10.x` 地址。
2. **登录管理页**：浏览器访问 **`https://192.168.10.1`**（自签名 HTTPS 证书，选择继续访问）。
3. **设置密码**：出厂 `root` 密码为空，首次登录后立即设置非空强密码（设置后 SSH 登录同步生效）。
4. **管理 Wi-Fi**：出厂不设硬编码公共密码；如需无线接入，先有线登录路由器后通过 `cat /etc/config/wireless`（权限 `0600`）查看设备生成的随机 SSID 与 WPA2 密钥。

---

## 二、Full 版内置常用功能（家庭路由）

Full 版基于 **ImmortalWrt 24.10（Kernel 6.6）**，已预装以下常用组件（非必需远控服务默认停止、隧道防火墙默认关闭，需按需启用）：

| 类别 | 内置软件 / LuCI 入口 | 用途说明 |
| --- | --- | --- |
| 界面与主题 | `luci-ssl-openssl`、中文语言包、`luci-theme-argon` | HTTPS Web 管理界面与 Argon 主题 |
| 透明代理 | `luci-app-homeproxy` + `sing-box` | 代理与分流管理（默认未运行） |
| 远程与内网穿透 | `wireguard-tools` + `luci-proto-wireguard`、`tailscale`、`frpc` | WireGuard 隧道、Tailscale 组网（CLI）、FRP 客户端 |
| 动态域名与监控 | `luci-app-ddns` + `ddns-scripts-cloudflare`、`nlbwmon` | Cloudflare DDNS 更新与流量统计 |
| 流控与运维 | `luci-app-sqm`、`luci-app-wol`、`luci-app-ttyd`、`openssh-sftp-server` | SQM 智能队列、网络唤醒、网页终端、SFTP 文件传输 |
| 网络诊断 | `iperf3`、`mtr-nojson`、`tcpdump-mini` | 带宽压测、路由追踪与抓包 |

---

## 三、Lite 版工业现场用法要点

1. **出厂模式（`lan` 接入段）**：唯一网口默认为 `lan`（`192.168.10.1/24`，带 DHCP），方便工程师插线初始化、配好 WireGuard / Tailscale 与上游网络。
2. **切换工业段（`plant`）**：在 LuCI「网络 → TR3000 Lite → 工业 LAN」填写现场未占用的工业静态 IP（默认模板 `192.168.20.254/24`）并应用。切换后 `eth1` 移交 `plant` 且永久关闭 DHCP/RA，管理入口改走无线管理 AP 或远端隧道。

---

## 四、常用维护命令（SSH / `ttyd`）

```sh
cat /etc/openwrt_release        # 查看固件版本
df -h && free -m                # 查看存储与内存使用
logread | tail -n 50            # 查看系统运行日志
tailscale up                    # 启用 Tailscale 节点（Full 版）
```
