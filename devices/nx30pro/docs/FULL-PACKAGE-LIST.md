# NX30 Pro Full 预装软件清单

来源：官方 ImmortalWrt 24.10 Full 候选固件的构建产物，并与已刷入设备实测的 `opkg list-installed` 交叉核对，两者均为 **293 个包**。

## 固件与来源

| 项 | 值 |
|---|---|
| 设备 | H3C Magic NX30 Pro 112M（NMBM），board-id `h3c,magic-nx30-pro-112m-nmbm` |
| 发行版 | ImmortalWrt 24.10-SNAPSHOT，版本号 `r0-2e13223` |
| Target / Subtarget | mediatek / filogic |
| 内核 | 6.6.159（`6.6.159~3ff0f9725c63c033471064162f20240c-r1`） |
| 官方源码 | `immortalwrt/immortalwrt` @ `2e13223aaa378a2cfcd01b9739aef6fa3cc645e1` |
| 配置层 | `devices/nx30pro/profiles/base.config` + `profiles/full.config` + `profiles/device.config` |
| 构建 | Actions run 48234024828（`official_24_10=true`），artifact `nx30pro-24.10-full-candidate-and-logs` |
| 镜像 | factory.bin、sysupgrade.bin、initramfs-kernel.bin（均带本设备 profile 名） |

包清单的原始证据是产物中的 `immortalwrt-mediatek-filogic-h3c_magic-nx30-pro-112m-nmbm.manifest`；设备实测用于确认实际落盘的包集合一致。

## 分类统计

| 分类 | 数量 |
|---|---:|
| 内核模块 kmod-\* | 90 |
| 库与 Lua 绑定 | 50 |
| 基础程序与其他 | 126 |
| LuCI 应用 | 12 |
| LuCI 中文包 | 13 |
| LuCI 主题 | 2 |
| **合计** | **293** |

## Web 界面与中文

| 包 | 版本 |
|---|---|
| luci | 26.315.10333~cc142cd |
| luci-ssl-openssl | 26.315.10333~cc142cd |
| luci-theme-argon | 2.4.3-r20250722 |
| luci-app-argon-config | 26.315.10333~cc142cd |

已安装中文包：base-zh-cn、firewall-zh-cn、package-manager-zh-cn、argon-config-zh-cn、ddns-zh-cn、frpc-zh-cn、homeproxy-zh-cn、nlbwmon-zh-cn、sqm-zh-cn、ttyd-zh-cn、upnp-zh-cn、watchcat-zh-cn、wol-zh-cn。

**注意：**安装 `luci-ssl-openssl` 只提供 HTTPS 能力，不会自动启用 443 监听；实测设备当前 `uhttpd.main.listen_https` 未配置，443 未监听。该项仍为待处理问题。

## 代理与隧道

| 包 | 版本 | 说明 |
|---|---|---|
| luci-app-homeproxy | 26.315.10333~cc142cd | 唯一透明代理管理器 |
| sing-box | 1.12.25-r1 | HomeProxy 后端 |
| kmod-tun / kmod-nft-tproxy / kmod-nft-socket | 6.6.159-r1 | TProxy 与套接字透明代理模块 |
| udp2raw | 20230206.0-r1 | UDP 转伪 TCP/ICMP 隧道工具 |
| tailscale | 1.80.3-r1 | 覆盖网络客户端，含 `tailscaled` |
| frpc / luci-app-frpc | 0.51.3-r1 / 26.315.10333~cc142cd | 内网穿透客户端 |

不安装 PassWall、PassWall2、OpenClash、AdGuard Home、Docker（实测设备已逐个确认不存在）。

## WireGuard

| 包 | 版本 |
|---|---|
| kmod-wireguard | 6.6.159-r1 |
| wireguard-tools | 1.0.20260223-r1 |
| luci-proto-wireguard | 26.315.10333~cc142cd |

内核模块、命令行工具、LuCI 协议三件齐全；镜像不预置私钥、对端或隧道。

## 网络与系统管理

| 包 | 版本 |
|---|---|
| dnsmasq-full | 2.93-r1 |
| firewall4 | 2024.12.18~18fc0ead-r1 |
| ddns-scripts / ddns-scripts-cloudflare / luci-app-ddns | 2.8.2-r68 |
| sqm-scripts / luci-app-sqm | 1.6.0-r1 / 26.315.10333~cc142cd |
| nlbwmon / luci-app-nlbwmon | 2024.02.21~c7616bcf-r1 |
| watchcat / luci-app-watchcat | 1-r17 |
| miniupnpd-nftables / luci-app-upnp | 2.3.9-r1 |
| etherwake / luci-app-wol | 1.09-r5 |
| ttyd / luci-app-ttyd | 1.7.3-r1 |

## 诊断与工具

| 包 | 版本 |
|---|---|
| tcpdump | 4.99.5-r1（完整版，非 tcpdump-mini） |
| openssh-sftp-server | 9.9_p2-r2 |
| curl | 8.23.0-r1 |
| iperf3 | 3.22-r1 |
| mtr-nojson | 0.95-r3 |
| htop | 3.5.3-r1 |
| nano | 9.3-r1 |
| ethtool | 6.11-r1 |
| jq | 1.8.1-r1 |
| bind-dig | 9.20.30-r1 |

## 无线与固件

kmod-mt7915e 6.6.159.2025.11.06~eb567bc7-r2（开源 mt76 双频）、kmod-mt7981-firmware 同版、mt7981-wo-firmware 20241110-r2（MT7981 无线固件）；另有 kmod-nft-offload 6.6.159-r1 等流量卸载相关模块。

## 默认关闭的服务

HomeProxy、Tailscale、FRPC、DDNS、UPnP、TTYD、SQM、Watchcat 在首次启动时均被禁用，实测设备上 init enabled 检查返回 1 且无 procd 运行实例。首次启动脚本 `90-nx30pro-defaults` 执行后已从 uci-defaults 目录移除。

## 未包含与已知缺口

| 项 | 状态 |
|---|---|
| luci-app-tailscale | 锁定的 24.10 LuCI feed 中不存在，Tailscale 只能用命令行客户端管理 |
| LuCI HTTPS 监听 | 依赖已装但未启用，设备当前无 443 |
| UBI 坏块预留 | 内核提示预留 17 个 PEB、需要 19 个；当前 0 坏块、UBI 可写，需继续分析 |
| ZRAM / Adblock | 按设计未纳入 |
| Base 版本对照 | Base 为同一内核与源码的精简集合，包数更少；本次未在设备上单独验证 Base |

本清单描述镜像内容与实测安装状态，不代表各服务的运行行为、吞吐或长期稳定性已验证。
