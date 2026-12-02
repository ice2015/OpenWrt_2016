# 新旧目录结构对照表

> 2026-12-01。目标结构来自 V2 需求；实际落点按“**不制造第二份事实源、"
> "不做无意义迁移**”的原则调整。

## 1. 目标结构与落点

| 需求中的目标结构 | 实际落点 | 说明 |
| --- | --- | --- |
| `sources/immortalwrt-24.10.yml` | `sources/immortalwrt-24.10.yml` | 已按原样落地 |
| `sources/immortalwrt-25.12.yml` | `sources/immortalwrt-25.12.yml` | 已按原样落地 |
| `common/configs/` | `configs/common/` | **未迁移**：既有分层目录已在使用 |
| `common/feeds/` | `feeds/common.conf` | **未迁移** |
| `common/files/` | `overlays/common/files/` | **未迁移** |
| `common/scripts/` | `common/scripts/` | **新增**：V2 通用框架实现 |
| `devices/<id>/device.yml` | `devices/<id>/device.yml` | 已按原样落地，取代 JSON 设备清单 |
| `devices/<id>/config/` | `devices/<id>/config.config` + `devices/<id>/<variant>/config.seed` | 沿用既有命名 |
| `devices/<id>/patches/` | `devices/<id>/patches/` | 未变 |
| `devices/<id>/uboot/` | `devices/<id>/uboot/` | 未变，新增 TR3000 的启动链锁 |
| `devices/<id>/docs/` | `devices/<id>/docs/` | 未变 |
| `scripts/` | `scripts/` | 未变，新增 4 个稳定入口 |
| `docs/` | `docs/` | 未变，新增 V2 文档 |

## 2. 逐项对照

### 2.1 新增

| 路径 | 用途 |
| --- | --- |
| `sources/` | 源码版本目录：每个源码版本一个 YAML |
| `sources/README.md` | 源码版本目录的规则与核实记录 |
| `common/scripts/` | 与设备无关的构建与验证框架 |
| `common/scripts/lib/framework.sh` | 公共 shell 辅助函数 |
| `common/scripts/config_merge.py` | 配置分层合并 |
| `common/scripts/partition_contract.py` | 分区表解析与比对 |
| `common/scripts/build-firmware.sh` | 通用固件构建驱动 |
| `common/scripts/verify-packages.sh` | 软件包契约校验 |
| `common/scripts/verify-partitions.sh` | 分区合同校验 |
| `common/scripts/verify-images.sh` | 产物契约校验 |
| `configs/common/packages/` | Base / Lite / Full 软件包集合与可选模块 |
| `configs/common/packages/README.md` | 软件包集合的说明与已核实差异 |
| `devices/*/device.yml` | 设备描述文件（4 个设备） |
| `devices/tr3000/uboot/uboot-source-lock.json` | TR3000 启动链锁 |
| `scripts/build-firmware.sh`、`scripts/verify-*.sh` | 稳定命令入口 |
| `tools/yamlmin.py` | 受限 YAML 子集读取器 |
| `tools/source_catalog.py` | 源码版本目录的读取与校验 |
| `tools/device_catalog.py` | 设备描述的读取与校验 |
| `tests/catalog_tools/` | YAML 读取器的契约测试 |
| `docs/V2-ARCHITECTURE.md` | V2 架构设计 |
| `docs/DIRECTORY-MAPPING.md` | 本文件 |
| `docs/device-profile-spec.md` | 设备配置规范 |
| `BUILD.md`、`FLASH.md`、`RECOVERY.md`、`TEST-REPORT.md` | 根级交付文档 |

### 2.2 移除

| 路径 | 原因 |
| --- | --- |
| `manifests/devices/tr3000.json` | 由 `devices/tr3000/device.yml` 取代 |
| `manifests/devices/nx30pro.json` | 由 `devices/nx30pro/device.yml` 取代 |

两个文件的内容都进入了设备描述文件，没有丢失事实。`manifests/devices/` 仍
保留 `x86-64.json` 与 `raspberry-pi.json`：这两个设备还没有设备目录，继续
使用旧的清单格式。

### 2.3 保留（未迁移）

| 路径 | 为什么不动 |
| --- | --- |
| `configs/common/base.config`、`configs/common/packages.config` | 公共层的既有入口，迁移会触及 TR3000 已验证流程 |
| `configs/distributions/` | 发行版层既有入口 |
| `feeds/common.conf`、`feeds/immortalwrt.conf`、`feeds/openwrt.conf` | 既有 feed 分层 |
| `overlays/` | 既有 overlay 分层 |
| `patches/` | 既有补丁分层 |
| `devices/tr3000/{lite,full,shared,build,docs,uboot}/` | 已真机验证的设备实现 |
| `devices/nx30pro/{build,files,patches,uboot,docs}/` | 已编译通过的设备实现 |
| `manifests/sources.json` | 升级为 schema 2：只保留层接线，源码事实移到 `sources/` |

## 3. 旧 → 新 映射速查

| 旧路径 | 新路径 |
| --- | --- |
| `manifests/sources.json` → `sources[].revision` | `sources/<id>.yml` → `revision` |
| `manifests/sources.json` → `sources[].repository` | `sources/<id>.yml` → `repository` |
| `manifests/devices/<id>.json` → `target` | `devices/<id>/device.yml` → `target` |
| `manifests/devices/<id>.json` → `config_layers` | `devices/<id>/device.yml` → `layers.config_layers` |
| `manifests/devices/<id>.json` → `supported_distributions` | `devices/<id>/device.yml` → `source` |
| `manifests/devices/<id>.json` → `artifact_roles` | `devices/<id>/device.yml` → `image.roles` |
| `tools/manifest.py`（唯一入口） | `tools/manifest.py` + `tools/source_catalog.py` + `tools/device_catalog.py` |
| `scripts/build.sh`（通用入口，未实现） | `scripts/build-firmware.sh` → `common/scripts/build-firmware.sh` |

## 4. 目录树（当前）

```text
OpenWrt_2016/
├── .agents/skills/            # Agent 技能
├── .github/workflows/         # CI 编排
├── common/
│   └── scripts/               # V2 通用框架（新增）
├── configs/
│   ├── common/packages/       # Base / Lite / Full + 模块（新增）
│   ├── devices/
│   └── distributions/
├── devices/
│   ├── ax6s/                  # 新设备骨架 + device.yml
│   ├── nx30pro/               # 112M 固件与启动链 + device.yml
│   ├── tr3000/                # Lite / Full / U-Boot + device.yml
│   └── wr30u/                 # 新设备骨架 + device.yml
├── docs/                      # 架构、规范与运行手册
├── feeds/                     # feed 分层
├── manifests/                 # 层接线（schema 2）+ 旧设备清单
├── overlays/                  # overlay 分层
├── patches/                   # 补丁分层
├── scripts/                   # 稳定命令入口
├── sources/                   # 源码版本目录（新增）
├── tests/                     # 测试
└── tools/                     # 清单与目录工具
```
