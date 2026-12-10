# NX30 Pro 官方 24.10 Base / Full 软件包合同

状态：候选配置与审计器已实现，尚未执行真实 make defconfig 或编译。当前设备构建入口仍为旧版本；不能把这些新配置视为已进入镜像。

## 输入文件

- `profiles/base.config`：Base 的完整设备包片段，含两版共同排除项。
- `profiles/full.config`：在 Base 后应用的 Full 增量，显式覆盖 Base 中 Full 专属包的关闭项。
- `profiles/package-contract.json`：两版必需/排除符号及应用服务默认关闭清单。
- `build/firmware_contract.py config`：审计真实 make defconfig 后的最终 .config；候选 seed 的测试只验证合并/审计行为，不证明依赖解析成功。

这些文件均为 NX30 Pro device 层，不修改公共包集或其他设备。后续设备接线必须显式加载 Base，再加载 Full（如选择 Full），并将最终 .config 送入本审计器；目前尚未激活。

## 功能差异

| 功能 | Base | Full |
|---|---|---|
| LuCI / HTTPS / 简体中文 / Argon 配置 | 必需 | 继承 |
| dnsmasq-full / firewall4 / IPv6 | 必需 | 继承 |
| WireGuard 内核模块、工具、LuCI 协议 | 必需 | 必需，不得丢失 |
| DDNS / Cloudflare / WOL | 必需 | 继承 |
| SFTP / curl / 完整 tcpdump / iperf3 | 必需 | 继承 |
| HomeProxy / sing-box / TProxy 模块 | 排除 | 必需 |
| udp2raw | 排除 | 必需 |
| Tailscale / FRPC 及可用的 FRPC LuCI | 排除 | 必需 |
| SQM / NLBWMon / Watchcat / UPnP | 排除 | 必需 |
| TTYD | 排除 | 必需 |
| htop / nano / mtr-nojson / ethtool / jq / bind-dig | 不主动选择 | 必需 |
| Docker / OpenClash / PassWall / PassWall2 / AdGuard Home | 排除 | 排除 |

WireGuard 的三项必须为 `=y`：`CONFIG_PACKAGE_kmod-wireguard`、`CONFIG_PACKAGE_wireguard-tools`、`CONFIG_PACKAGE_luci-proto-wireguard`。不预置私钥、对端、公网地址或隧道。

Full 的 HomeProxy/sing-box、udp2raw 必需，不因 feeds 有 PassWall 就将其选入。UPnP 使用 miniupnpd-nftables，而非 iptables 变体；MTR 使用真实存在的 mtr-nojson；DNS 工具使用 bind-dig。tcpdump 与 tcpdump-mini、dnsmasq-full 与 dnsmasq 不能共存。

## 最终配置门禁

```sh
python3 devices/nx30pro/build/firmware_contract.py config \
  --config /path/to/actual/final.config \
  --lock devices/nx30pro/profiles/package-contract.json --variant full
```

- 退出 0：配置满足所声明必需/排除项；不是编译、镜像容量或真机证明。
- 退出 1：缺少必需 built-in、被降为模块、排除包被启用，或同一符号重复。
- 退出 3：输入文件或合同无效；不得继续编译。

缺必需翻译或核心包不会静默忽略。候选片段列出了目标中文包，但其真实生成/依赖存活仍需 feeds install 后 make defconfig 证明；Tailscale LuCI 在锁定 LuCI 目录中未发现，不凭空写入符号。

## 服务与资源限制

合同要求 HomeProxy、Tailscale、FRPC、DDNS、UPnP、TTYD、SQM、Watchcat 默认关闭；udp2raw 无预置实例、密钥或隧道。首启服务 overlay 已写入独立的 `profiles/files/`（尚未接入设备描述，不影响旧 5.4 的 files/）。它逐项调用对应 init 脚本 disable，仅缺失的 Full 专属服务允许跳过；已存在但不可执行或 disable 失败时返回失败，保留首次启动重试机会。重复执行安全，不改网络/DNS/防火墙/SSH 服务。离线 shell 测试已验证上述行为，服务默认值的实际镜像验证仍待实施。

HomeProxy/SQM 与硬件卸载存在相互作用，启用时需按实际规则验证，不强制开启硬件卸载绕过代理或队列。256MB RAM 下不能由“安装成功”推断各服务并发负载可承受；须测量内存、OOM、吞吐和稳定性。

## 本地验证范围

新审计器测试验证 WireGuard 缺一项或降为模块即失败，Full 缺 HomeProxy/sing-box/udp2raw 即失败，PassWall 被启用即失败。还使用旧 5.4 实际 final.config 验证它不能冒充新 Full 合同。均不是官方 24.10 make defconfig 的替代。
