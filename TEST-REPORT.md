# TEST-REPORT — V2 多设备自编译工程

> 更新日期：2026-12-03。本文件只记录**实际发生**的验证。
> 计划中的步骤不写进结论；没有 run ID 与产物哈希的构建不写成一次成功的构建；
> **编译通过**与**真机验证通过**分别记录。

## 1. 状态总览

| 设备 | 变体 | 源码 | 编译 | 真机验证 | 证据 |
| --- | --- | --- | --- | --- | --- |
| TR3000 | Lite | `immortalwrt-mt798x-6.6-tr3000` | 通过 | **通过** | 见 `devices/tr3000/docs/TEST-PLAN.md` |
| TR3000 | Full | `immortalwrt-mt798x-6.6-tr3000` | 通过 | **通过** | 见 `devices/tr3000/docs/TEST-PLAN.md` |
| TR3000 | DHCP U-Boot | `weekdaycare/bl-mt798x-dhcpd` | 通过 | **通过** | 见 `devices/tr3000/uboot/flashing-record.md` |
| NX30 Pro | Full 112M | `immortalwrt-mt798x` @ `740103d6` | 通过 | 未授权 | run `46330694856`，见第 3 节 |
| NX30 Pro | U-Boot SP1 | `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7` | 通过 | 未授权 | run `46096386417` |
| AX6S | Full（历史，2026-12-02） | `immortalwrt-24.10` @ `2e13223a` | 通过 | 未授权 | 历史本地构建，见第 4 节 |
| AX6S | Full + ubi-loader | `immortalwrt-25.12` | 待 CI/本地实编 | 未授权 | `build.ready: true`，check-only 与 resolve 通过 |
| WR30U | Full 112M | `immortalwrt-25.12` | 待 CI/本地实编 | 未授权 | `build.ready: true`，check-only 通过 |
| WR30U | U-Boot (`immortalwrt-112m`) | `Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7` | 待 CI/本地实编 | 未授权 | 独立构建脚本与锁文件就绪 |

## 2. V2 框架自身的验证

| 命令 | 结果 |
| --- | --- |
| `bash scripts/validate.sh` | 退出 0：源码版本目录 5 个、设备目录 4 个、清单目录有效 |
| `python3 tools/source_catalog.py validate` | 退出 0（5 个源码版本） |
| `python3 tools/device_catalog.py validate` | 退出 0（4 个设备） |
| `python3 tools/manifest.py list` | 10 个来源/设备组合，其中 4 个 `ready`、6 个 `unresolved` |
| `python3 -m unittest discover -s tests -v` | 见第 6 节 |

### 2.1 目录门禁的实际行为

| 命令 | 期望 | 实测 |
| --- | --- | --- |
| `tools/manifest.py resolve --distribution immortalwrt-25.12 --device wr30u --require-build-ready` | 状态码 0 | 状态码 0 |
| `tools/manifest.py resolve --distribution immortalwrt-25.12 --device ax6s --require-build-ready` | 状态码 0 | 状态码 0 |
| `common/scripts/build-firmware.sh --source immortalwrt-25.12 --device ax6s --variant full --allow-planned --check-only` | 状态码 0 | 状态码 0 |
| `common/scripts/build-firmware.sh --source immortalwrt-25.12 --device wr30u --variant full --allow-planned --check-only` | 状态码 0 | 状态码 0 |
| `devices/wr30u/build/build-uboot.sh --lock devices/wr30u/uboot/uboot-source-lock.json --check-only` | 状态码 0 | 状态码 0 |
| `common/scripts/build-firmware.sh --device ax6s ... --check-only`（无 `--allow-planned`） | 状态码 3 | 状态码 3，输出 `--allow-planned` |

## 3. NX30 Pro 112M 候选固件（既有 CI 运行的复核）

本节是对既有 GitHub Actions 运行的**本地复核**，产物已下载到
`output/artifacts/run-46330694856/`（该目录被 Git 忽略）。

| 项 | 值 |
| --- | --- |
| run ID | `46330694856` |
| URL | https://github.com/ice2015/OpenWrt_2016/actions/runs/46330694856 |
| 分支 / commit | `codex/nx30pro-firmware-build` @ `e4f881d` |
| 结论 | `success`（2026-11-30 00:44 → 02:05 UTC） |
| 产物 | `nx30pro-firmware-candidate-112m`、`nx30pro-firmware-candidate-logs` |

### 3.1 产物与校验和（本地复核）

| 产物 | 大小 | SHA-256 | `sha256sum -c` |
| --- | --- | --- | --- |
| `immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-factory.bin` | 114032640 | `2303623f7f7dbd10f5589504e613ece716e1f5c1647dbd78a2f93809eda2c8de` | OK |
| `immortalwrt-mediatek-mt7981-h3c_nx30pro_112M-squashfs-sysupgrade.bin` | 109456169 | `ef30abd95adfbd4d222bdcc88de21896dbf4d1d7b4306a1b1a72321cf079e043` | OK |

### 3.2 V2 验证脚本对真实产物的复核

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 软件包契约 | `bash scripts/verify-packages.sh --config <final.config> --fragment devices/nx30pro/config.config` | 通过：请求 35 个符号，缺失 0，错误 0 |
| 分区合同 | `bash scripts/verify-partitions.sh --device nx30pro --device-tree <设备补丁中的 DTS>` | 通过：分区表与设备描述逐项相等 |
| 产物契约 | `bash scripts/verify-images.sh --device nx30pro --image-dir <images>` | 通过：factory 与 sysupgrade 两个角色齐全，均在 114688 KiB 上限内 |

**这不代表该固件可以在设备上运行。** 它只证明：产物存在、校验和自洽、
软件包表与分区合同与仓库中的记录一致。**真机验证未授权、未执行。**

### 3.3 启动链候选

| 项 | 值 |
| --- | --- |
| run ID | `46096386417`（2026-11-28） |
| 结论 | `success` |
| 产物 | `nx30pro-uboot-candidate-112m`（BL2 与 FIP） |

该运行在 `codex/nx30pro-firmware-build` @ `dc12477` 上完成，属于本次 V2 工作
之前的既有成果，本次只做记录，不重复构建。

## 4. AX6S 通用构建驱动的端到端验证（历史记录：2026-12-02，`immortalwrt-24.10`）

> [!NOTE]
> 以下第 4 节为 **2026-12-02 历史记录**（基于 `immortalwrt-24.10`）。当前 `devices/ax6s/device.yml` 已切换为 `immortalwrt-25.12`（含树内 `ubi-loader.itb` 角色），`immortalwrt-25.12` 实编尚待执行。

本次工作在 Linux 本地（16 核、928 GB 可用空间）用通用驱动
`common/scripts/build-firmware.sh` 构建了 AX6S 候选固件，用来验证 V2 框架
的公共部分确实能跑通，而不是只有静态检查。

| 项 | 值 |
| --- | --- |
| 设备 / 变体 | `ax6s` / `full` |
| 源码 | `immortalwrt-24.10` @ `2e13223aaa378a2cfcd01b9739aef6fa3cc645e1` |
| feeds | packages `e6b6f0a1`、luci `cc142cd1`、routing `6310a34d`、telephony `695f4f4a` |
| 命令 | `bash common/scripts/build-firmware.sh --device ax6s --source immortalwrt-24.10 --variant full --allow-planned --source-dir work/ax6s-source --feed-dir work/ax6s-feeds --artifact-dir output/ax6s-build --jobs 12` |
| 结果 | 见 4.2 |

### 4.1 过程中发现并修复的框架缺陷

| 现象 | 根因 | 修复 |
| --- | --- | --- |
| `not a native config line: CONFIG_PACKAGE_luci-ssl-openssl=y` | 合并器的符号正则只接受字母数字下划线，**丢掉了带连字符的包符号** | `config_merge.py` 的正则改为 `[A-Za-z0-9_-]+`（与已记录的 TR3000 教训一致） |
| 最终配置选中 `x86` | 种子中没有目标选择符号，设备描述里的 target/subtarget/profile 没有进入配置 | 驱动根据设备描述生成目标片段，写入合并输入 |
| `the final configuration does not select CONFIG_TARGET_mediatek_mt7622_DEVICE_xiaomi_redmi-router-ax6s` | 同上 | 同上 |
| `Checking 'swig'... failed` | 本机缺少 swig（无免密 sudo） | 用 PyPI 的 swig 二进制补齐本地环境；CI 使用系统包，不受影响 |
| 校验报告 `CONFIG_WIREGUARD was requested but the final configuration does not know it` | **我最初的判断错了**：6.6 树里 WireGuard 的包符号是 `CONFIG_PACKAGE_kmod-wireguard`，定义在 `package/kernel/linux/modules/netsupport.mk`（`KernelPackage/wireguard`），内核符号 `CONFIG_WIREGUARD` 由它自己设置 | 软件包集合改用 `CONFIG_PACKAGE_kmod-wireguard=y`；文档与测试同步更正 |

最后一条是本次最有价值的发现：**软件包审计把一个“我以为对”的事实纠正成了事实**。
若没有 `verify-packages.sh` 的“请求了却不存在”报告，这个缺口会一直留到真机
上才发现。

### 4.2 构建结果

| 检查 | 结果 |
| --- | --- |
| 目录门禁 | 通过 |
| 配置合并 | 通过（30 个请求符号，缺失 0，错误 0） |
| `make defconfig` | 通过，唯一 profile `xiaomi_redmi-router-ax6s` |
| `make download` / `make` | 通过（过程中另修复 WSL2 `PATH` 含 `(x86)` 导致 `uboot-mediatek` 失败及相对 `--artifact-dir` 路径问题） |
| 分区合同校验 | 通过（`verify-partitions.sh --device ax6s --device-tree ...`，修复 `partition_contract.py` 嵌套子节点解析与 `ax6s` UBI 大小 `0x7280000` = `120061952` B） |
| 产物契约校验 | 通过（`verify-images.sh --device ax6s`，角色 `sysupgrade` 与 `factory` 齐全，均在上限内，无报错） |
| **真机验证** | **未授权、未执行** |

#### 4.2.1 产物与校验和（`output/ax6s-build/images/`）

| 角色 / 文件 | 大小（字节） | SHA-256 |
| --- | --- | --- |
| `factory`：`immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-factory.bin` | 41811968 | `df355743b5c5106b6b9b4278bc126a7647bd180331ad8b9c4c8d5486ae703cf5` |
| `sysupgrade`：`immortalwrt-mediatek-mt7622-xiaomi_redmi-router-ax6s-squashfs-sysupgrade.itb` | 39068803 | `28a9bc904548d732273babf70de7d237b5aa2df76dd0cc48e617db1acfd9c821` |

`build-report.json` 已标记 `"candidate": true`，**未在真机验证，不代表可在设备上运行**。

## 5. 尚未验证 / 未授权

| 项 | 状态 |
| --- | --- |
| NX30 Pro 112M 固件真机启动、MAC、Factory 校准、服务行为 | 未授权 |
| NX30 Pro 启动链真机刷写与 112M 分区切换 | 未授权 |
| 112 MiB 布局的 YAFFS/NMBM 坏块风险 | 未评估 |
| TR3000 之外的任何设备的真机验证 | 未执行 |
| 25.12 内核系列上的任何构建 | 未执行 |
| WR30U 的 112M NMBM 与 `ubootmod` 原始 SPI-NAND 兼容性 | `UNRESOLVED`（`build.ready: true`，尚未真机验证） |
| 114M 非 NMBM 分区移植 | 本次不实施 |

## 6. 变更记录

| 日期 | 变更 |
| --- | --- |
| 2026-12-01 | 建立本文件；记录 V2 目录的静态验证、既有 NX30 Pro CI 产物的本地复核、AX6S 通用驱动的端到端构建 |
| 2026-12-02 | 补记 AX6S 本地端到端构建完成产物、校验和与分区/镜像契约验证结果 |
| 2026-12-03 | AX6S 切换至 `immortalwrt-25.12`（含 `ubi-loader.itb`），保留 24.10 本地构建为历史记录并补记 25.12 `resolve` 与 `check-only` 门禁验证 |
