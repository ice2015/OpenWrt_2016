# 公共软件包集（configs/common/packages/）

本目录是 V2 工程的**公共软件包策略**。每个文件都是原生 OpenWrt Kconfig 片段，
用 `CONFIG_...=y` 与 `# CONFIG_... is not set` 表达，不引入第二套配置语言。

| 文件 | 集合 | 适用范围 |
| --- | --- | --- |
| `base.config` | Base | 最小可用：LuCI + HTTPS + 简体中文 + dnsmasq-full + SSH |
| `lite.config` | Lite | Base + Argon + WOL + TTYD + tcpdump-mini/iPerf3/MTR |
| `full.config` | Full | 用户需求全集（见下） |
| `modules/container.config` | 可选模块 | Docker（默认不启用） |
| `modules/cloudflared.config` | 可选模块 | Cloudflare Tunnel（默认不启用） |
| `modules/zram.config` | 可选模块 | ZRAM 压缩内存交换（默认不启用） |
| `modules/legacy-proxy.config` | 可选模块 | OpenClash / PassWall2（默认不启用） |
| `sources/immortalwrt-24.10.config` | 版本差异 | 24.10 无 Tailscale LuCI 应用 |
| `sources/immortalwrt-25.12.config` | 版本差异 | 25.12 提供 `luci-app-tailscale-community` |

## Full 集合内容

| 需求 | 符号 |
| --- | --- |
| LuCI / HTTPS / 简体中文 | `luci`、`luci-ssl-openssl`、`luci-i18n-base-zh-cn` |
| Argon | `luci-theme-argon`、`luci-app-argon-config`、`luci-i18n-argon-config-zh-cn` |
| HomeProxy、Sing-box | `luci-app-homeproxy`、`luci-i18n-homeproxy-zh-cn`、`sing-box` |
| WireGuard | `kmod-wireguard`、`wireguard-tools`、`luci-proto-wireguard` |
| Tailscale | `tailscale`（Web 界面见版本差异层） |
| FRPC | `frpc` |
| DDNS、Cloudflare DDNS | `ddns-scripts`、`ddns-scripts-cloudflare`、`luci-app-ddns` |
| dnsmasq-full | `dnsmasq-full`（并排除 `dnsmasq`） |
| SQM、NLBWMon | `sqm-scripts`、`luci-app-sqm`、`nlbwmon` |
| WOL、TTYD | `luci-app-wol`、`etherwake`、`ttyd`、`luci-app-ttyd` |
| SFTP | `openssh-sftp-server` |
| TCPDump、iPerf3、MTR | `tcpdump-mini`（排除 `tcpdump`）、`iperf3`、`mtr-nojson` |

## 默认不集成

Docker、OpenClash、PassWall2、AdGuard Home **不在** Base/Lite/Full 中。
它们位于 `modules/`，只有设备变体显式引用时才会进入最终 `.config`。

## 分层规则

- 这些片段是 **common 层**，但**不会**被公共层自动带入。设备变体在
  `devices/<id>/device.yml` 中显式引用需要的集合。
- 设备层可以覆盖集合中的任何符号；设备层的优先级更高。
- 5.4 底座（NX30 Pro 使用的 `immortalwrt-mt798x`）不具备本集合的部分符号
  （无 sing-box、无 HomeProxy、无 `luci-app-tailscale`），因此该设备使用
  `package_set: custom`，由设备自己的 `config.config` 定义软件包表。

## 已核实的版本差异（2026-12-01）

| 事实 | 证据 |
| --- | --- |
| 6.6 树里 WireGuard 的包符号是 `kmod-wireguard` | `package/kernel/linux/modules/netsupport.mk` 定义 `KernelPackage/wireguard`，它自己设置内核符号 `CONFIG_WIREGUARD`；只写 `CONFIG_WIREGUARD=y` 不会选中这个包 |
| 24.10 luci feed 没有 Tailscale 应用 | `immortalwrt/luci@cc142cd1` 树中无 `tailscale` 路径 |
| 25.12 luci feed 有 `luci-app-tailscale-community` | `immortalwrt/luci@289da3f6` 树 `applications/luci-app-tailscale-community` |
| `mtr` 的子包是 `mtr-nojson` / `mtr-json` | `immortalwrt/packages@e6b6f0a1` `net/mtr/Makefile` |
| `ddns-scripts-cloudflare` 存在 | `immortalwrt/packages@e6b6f0a1` `net/ddns-scripts/Makefile` |
| `luci-app-passwall2` 不存在 | 24.10 luci feed 只有 `luci-app-passwall` |
| `luci-app-adguardhome` 不存在 | 24.10 luci feed 中无 `adguard` 路径 |
| `tcpdump-mini` 与 `tcpdump` 冲突 | 二者安装同名 `/usr/bin/tcpdump` |
| `dnsmasq-full` 与 `dnsmasq` 冲突 | 二者安装同名 `/usr/sbin/dnsmasq` |

## 校验

```sh
bash common/scripts/verify-packages.sh --config <final.config> --fragment <fragment.config>
```

该脚本比对片段与最终 `.config`：请求了却缺失的符号会被报告，
互斥的两个变体同时出现会让校验失败。
