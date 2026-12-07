# Personal OpenWrt Builder

面向个人使用的多设备 OpenWrt/ImmortalWrt 构建仓库。项目以 GitHub Actions 为主要构建环境，
当前登记 TR3000、NX30 Pro、AX6S 与 WR30U 四个设备，并为后续硬件保留稳定接口。

> **当前状态（2026-12-01）**：V2 架构已建立——源码版本目录（`sources/`）、设备描述
> （`devices/<id>/device.yml`）、公共软件包集（`configs/common/packages/`）、通用构建框架
> （`common/scripts/`）与统一矩阵工作流（`build-matrix.yml`）都已落地并通过校验。
> TR3000 的 Lite/Full 已真机验证；NX30 Pro 的 112M 固件与启动链已编译但**未真机验证**；
> AX6S 与 WR30U 已接入可编译候选定义（未真机验证）。**编译成功与真机验证成功分别记录**，见
> [`TEST-REPORT.md`](TEST-REPORT.md)。

## 快速开始

列出所有来源/设备组合：

```sh
bash scripts/list-targets.sh
```

校验源码版本目录、设备描述与清单：

```sh
bash scripts/validate.sh
```

运行全部本地测试：

```sh
python -m unittest discover -s tests -v
```

本地脚本需要 Bash 和 Python 3（仅标准库）。固件编译仅支持 Linux 或 WSL2；
原生 Windows 用于编辑、校验和 Git 操作。日常完整构建从 GitHub 仓库的
**Actions → Build firmware matrix → Run workflow** 手动选择设备、源码版本、变体与目标。

## 目录导航

| 目录 | 用途 |
| --- | --- |
| [`sources/`](sources/README.md) | 源码版本目录：每个版本一个 YAML，锁定 commit 与 feeds |
| [`devices/`](devices/README.md) | 按型号集中设备文件与 `device.yml` 设备描述 |
| [`configs/common/packages/`](configs/common/packages/README.md) | Base / Lite / Full 软件包集合与可选模块 |
| [`common/scripts/`](common/README.md) | 与设备无关的构建与验证框架 |
| [`BUILD-ARTIFACTS/`](BUILD-ARTIFACTS/) | 产物目录清单、各设备刷机/使用说明书与校验清单（不入库二进制镜像） |
| [`docs/`](docs/) | 架构文档、编译产物总表与规范/计划文档 |
| `manifests/` | 层接线（公共层与来源层引用）与旧格式设备清单 |
| `configs/` | 原生 OpenWrt `.config` 片段 |
| `feeds/` | 公共及发行版专属 feed 片段 |
| `overlays/` | 写入固件 rootfs 的文件层 |
| `patches/` | 公共、发行版及设备补丁 |
| `scripts/` | 本地与 CI 共用的稳定命令接口 |
| `.github/workflows/` | GitHub Actions 校验、矩阵构建与设备专用构建 |

## 设计原则

构建输入严格按以下顺序叠加，后层可以有意覆盖前层：

```text
common → distribution → device → variant → local
```

公共策略只放真正适用于全部设备的内容；OpenWrt/ImmortalWrt 差异放在发行版层；
硬件配置只放在对应设备层；密码、密钥和个人网络设置只能放入被 Git 忽略的本地层或 GitHub Secrets。

更多说明：

- [V2 架构与数据流](docs/V2-ARCHITECTURE.md)
- [新旧目录结构对照表](docs/DIRECTORY-MAPPING.md)
- [设备配置规范](docs/device-profile-spec.md)
- [配置分层规则](docs/configuration-layers.md)
- [公共软件包集](configs/common/packages/README.md)
- [详细使用说明书（固件/U-Boot/单包编译）](MANUAL.md)
- [构建说明](BUILD.md) / [刷写边界](FLASH.md) / [恢复流程](RECOVERY.md) / [测试报告](TEST-REPORT.md)
- [已编译固件与 U-Boot 产物总表](docs/BUILD-ARTIFACTS-SUMMARY.md) · [产物目录清单](BUILD-ARTIFACTS/README.md)
- [新增设备指南](docs/adding-a-device.md)
- [TR3000 Lite 接入段与工业模式](devices/tr3000/docs/TR3000-LITE-LAN-ACCESS.md)
- [TR3000 Full 家用路由说明](devices/tr3000/full/README.md)
- [NX30 Pro 构建与刷写边界](devices/nx30pro/docs/BUILD.md)
- [AX6S 说明](devices/ax6s/README.md) / [WR30U 说明](devices/wr30u/README.md)
- [本地私有配置说明](local/README.md)
- [AI 协作约定](AGENTS.md)

## 当前可选择目标

| 设备 | 来源 | 状态 |
| --- | --- | --- |
| TR3000（Lite / Full / U-Boot） | `immortalwrt-mt798x-6.6-tr3000` | verified（真机验证通过） |
| NX30 Pro（Full / U-Boot） | `immortalwrt-mt798x` | candidate（已编译，未真机验证） |
| AX6S（Full / ubi-loader） | `immortalwrt-25.12` | planned（可编译候选，未真机验证） |
| WR30U（Full / U-Boot） | `immortalwrt-25.12` | planned（可编译候选，未真机验证） |

x86_64 与 Raspberry Pi 仍保留旧清单入口，目标字段保持 `UNRESOLVED`，不进入构建。

## GitHub Actions

- `validate.yml`：Pull Request 和相关推送只读校验，不接触 Secrets，也不编译固件。
- `build-matrix.yml`：统一矩阵入口，设备 × 来源 × 变体 × 目标（固件 / 启动链 / 两者）。
- `reusable-build.yml`：单个发行版/设备组合的可复用 Linux 构建任务。
- `build-lite.yml` / `build-full.yml` / `build-uboot.yml`：TR3000 已验证流程。
- `build-nx30pro.yml` / `build-nx30pro-uboot.yml`：NX30 Pro 候选固件与候选启动链。

工作流仅负责编排；真实构建逻辑位于 `common/scripts/` 与 `devices/<id>/build/`。
所有产物只进入 artifact 与**草稿** Release；未经真机验证的设备不会发布为稳定版。

## AI 修改项目时

编码代理应先阅读 `AGENTS.md`、目标设备描述与配置分层文档。不要直接编辑 `work/` 中的上游源码，
也不要为了让工作流变绿而填入未经核实的硬件值。

涉及 OpenWrt/ImmortalWrt 固件配置、设备、软件包、feed、patch、overlay 或仓库已知配置故障时，
还应先阅读项目 Skill：[OpenWrt 固件配置 Skill](.agents/skills/openwrt-firmware-config/SKILL.md)。
