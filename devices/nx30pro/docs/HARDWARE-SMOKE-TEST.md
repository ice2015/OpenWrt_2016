# NX30 Pro Full 首次只读真机检查

证据来源：用户反馈已刷入 Full sysupgrade，并授权连接 `192.168.1.1`；Agent 随后实际 SSH 登录，执行只读检查。未修改配置、安装软件、启停服务、重启或刷写。

这不是完整真机验收，也不代表 Base 已测试。截图不能证明设备上的完整镜像 SHA；设备身份与源码版本已读出，但确切刷入产物哈希仍未从设备独立确认。

## 实际读取结果

| 项目 | 观察结果 |
|---|---|
| 板型 | H3C Magic NX30 Pro 112M (NMBM layout) |
| board_name | h3c,magic-nx30-pro-112m-nmbm |
| 系统 | ImmortalWrt 24.10-SNAPSHOT r0-2e13223 |
| Target / 内核 | mediatek/filogic，6.6.159 |
| 启动时间 | 首次读取时已运行约 11 分钟 |
| NAND | Winbond SPI NAND，128 MiB，eraseblock 128 KiB，page 2048，OOB 64 |
| NMBM | 成功 attached；管理区从 block 960 / 0x07800000 开始 |
| UBI | mtd4，112 MiB，896 good PEBs，0 bad，0 corrupted |
| UBI 几何 | PEB 131072，LEB 126976，VID offset 2048，data offset 4096 |
| 分区 | BL2 1MiB、u-boot-env 512KiB、Factory 2MiB、FIP 2MiB、ubi 112MiB，与目标合同一致 |
| Overlay | UBIFS，可写；约 60.8MiB，总可用约 57.6MiB |
| 内存快照 | 总计 239504KiB，available 74052KiB，无 swap；不是压力测试结果 |
| WireGuard | kmod-wireguard、wireguard-tools、luci-proto-wireguard 已安装；未配置隧道或测试流量 |
| Full 代理/隧道包 | HomeProxy、sing-box 1.12.25-r1、udp2raw 20230206.0-r1、Tailscale、FRPC 已安装 |
| 无线接口 | 两个 AP 接口：2.4GHz channel 1 / 20MHz，5GHz channel 36 / 80MHz；尚未证明客户端连接和吞吐 |
| WAN | up=true，DHCP；不记录现场地址或凭据 |
| 出网 | 路由器上 curl --noproxy '*' 访问 https://www.baidu.com/ 和 https://example.com/ 均 HTTP 200、证书校验结果 0、退出 0 |
| 管理 | SSH 22 和 HTTP 80 可见；443 未监听 |

## 服务默认关闭的实际检查

HomeProxy、Tailscale、FRPC、DDNS、miniupnpd、TTYD、SQM、Watchcat 的 init enabled 检查均返回 1，procd 查询均未见运行实例。只读检查未启动任何服务。

DDNS init status 单独返回 0，不能直接解释成 daemon 正在运行；进一步查询 procd 后无实例，因此分别记录 init 返回码与实际实例，不作错误告警。

首次启动 `90-nx30pro-defaults` 脚本当前已不在 uci-defaults 目录；结合服务状态符合执行后移除的预期，但单纯文件缺失本身不构成执行成功的唯一证据。

## 发现的两项问题

### 1. LuCI HTTPS 未配置

luci-ssl-openssl、openssl-util 和 uhttpd 已安装，但 `uhttpd.main.listen_https` 不存在，实际没有 443 监听。安装 HTTPS 依赖不等于已启用 HTTPS；此项不满足设计的管理 HTTPS 要求。

本次未修改 uhttpd、证书或服务。需要单独确认修复方式，既要补设备层持久默认配置，也要考虑当前设备是否授权即时修改/重载。不能因为路由器 curl HTTPS 出网成功就声称 LuCI HTTPS 正常。

### 2. UBI 坏块预留不足警告

启动日志实际包含：

```text
ubi_eba_init: cannot reserve enough PEBs for bad PEB handling, reserved 17, need 19
```

sysfs 读取 reserved_for_bad=17、bad_peb_count=0、ro_mode=0。当前 UBI 正常挂载且可写，未观察到坏 PEB/损坏 PEB，但不能标记为“无 UBI 异常”。需要继续分析 UBI 坏块预留策略及卷布局，不能关闭告警或自动擦除/缩放卷。

avail_eraseblocks=0 与 overlay 仍有约 57.6MiB 可用不矛盾：前者是未分配的 UBI PEB，后者是已分配 UBIFS 中的文件空间。

## 仍未执行

- Base 单独真机测试、Base/Full 升级往返。
- 用户原厂 MAC/Factory 校准数据的备份和逐项比对。
- WireGuard 握手/吞吐、HomeProxy/udp2raw/其他 Full 服务实际运行。
- Wi-Fi 客户端连接、WAN/LAN 逐口和客户端端到端流量。
- 恢复入口、断电/多次重启、72 小时与长期稳定性。
- OOM/高负载/多服务并发及硬件卸载兼容性。

本记录不授权任何 NAND 操作、重启、刷写或开启服务，不将上述缺失项目记为通过。现场 MAC、Wi-Fi/VPN 凭据、订阅与完整配置没有读取或归档。
