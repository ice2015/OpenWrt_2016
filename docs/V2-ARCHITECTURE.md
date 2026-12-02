# V2 多设备自编译工程架构

> 版本：2026-12-01。本文件描述 V2 的架构决策与事实边界。
> 已验证的状态写在 `TEST-REPORT.md`，未验证的内容在文中直接标注。

## 1. 目标与边界

V2 工程用一套公共机制管理多个设备的固件自编译：

| 目标 | 实现位置 |
| --- | --- |
| 统一固件主源码 | `sources/`（每个源码版本一个文件） |
| 公共软件包配置 | `configs/common/packages/`（Base / Lite / Full + 可选模块） |
| 独立设备配置 | `devices/<id>/device.yml` + 设备目录 |
| 独立 U-Boot 编译 | `devices/<id>/uboot/` + `devices/<id>/build/build-uboot.sh` |
| 统一 GitHub Actions | `.github/workflows/` |

不在本次范围内：114M 非 NMBM 分区移植、真机刷写、发布稳定版固件。

## 2. 三层事实源

V2 把构建事实拆成三份，每份只有一处权威副本：

```text
sources/<id>.yml              一个源码版本：仓库、分支、commit、内核、feeds
devices/<id>/device.yml       一个设备：硬件、profile、层、变体、分区合同、验证状态
manifests/sources.json        层接线：公共层与每个源码版本的层引用
```

`tools/manifest.py` 把三份合成一张可解析的目录；`tools/source_catalog.py`
与 `tools/device_catalog.py` 单独校验各自的部分。校验阶段只使用 Python
标准库，因此 `sources/*.yml` 由 `tools/yamlmin.py` 这一受限 YAML 子集读取器
解析：锚点、别名、标签、块标量、流式映射一律拒绝而不是被猜测解释。

### 2.1 源码版本

一个 `sources/<id>.yml` 记录：

| 字段 | 含义 |
| --- | --- |
| `repository` / `branch` / `revision` | 上游仓库、追踪分支、**实际 checkout 的 commit** |
| `kernel` | 内核系列，决定可用软件包 |
| `feeds` | 每个 feed 的仓库、分支与完整 commit |
| `lock` | 可选：事实由设备源码锁提供（`immortalwrt-mt798x`） |
| `feeds_lock` | 可选：事实由设备 feed 锁提供（`immortalwrt-mt798x-6.6-tr3000`） |
| `status` | `pinned` / `candidate` / `blocked` |

构建**只**按 `revision` 检出代码。分支名只用于追溯，任何构建流程都不得
用它解析代码。

`lock` 与 `feeds_lock` 的作用是避免同一事实写两遍：NX30 Pro 的 commit 与
feed 由 `devices/nx30pro/source-lock.json` 决定，TR3000 的 feed 由
`devices/tr3000/lite/feeds.lock` 决定，目录只做登记。

### 2.2 设备描述

一个 `devices/<id>/device.yml` 记录：

| 字段 | 含义 |
| --- | --- |
| `status` | `verified` / `candidate` / `planned`：**真机验证状态** |
| `build.ready` | 是否允许开始编译 |
| `target` / `subtarget` / `profile` | 原生目标，未核实保持 `UNRESOLVED` |
| `source` | 设备登记的源码版本 |
| `layers` | 设备层的配置、feed、补丁、overlay |
| `variants` | 变体：软件包集合、状态、附加层 |
| `uboot` | `mode: built`（本仓库编译）或 `external`（设备自带） |
| `partition_contract` | 分区表、地址空间、是否完整 |
| `image` | 镜像大小上限、产物角色与生成规则 |
| `build.driver` | `generic`（公共框架）或 `device-specific`（设备实现） |

### 2.3 两个状态轴

“能否编译”和“是否真机验证过”是两件事，V2 分开记录：

| 设备 | `status` | `build.ready` | 含义 |
| --- | --- | --- | --- |
| `tr3000` | verified | true | Lite 与 Full 已在真机验证 |
| `nx30pro` | candidate | true | 固件与启动链已编译，未真机验证 |
| `ax6s` | planned | true | 允许编译**候选**固件，未真机验证 |
| `wr30u` | planned | false | 启动链分区未核实，构建被门禁阻止 |

`build.ready: false` 的设备由 `tools/manifest.py resolve --require-build-ready`
以状态码 `3` 拒绝，并打印原因。`status: planned` 的设备需要
`--allow-planned` 才能编译，其产物在报告中带 `candidate: true`，并且
**永远不会被发布为稳定版**。

## 3. 配置分层

优先级不变：

```text
common → distribution → device → variant → local
```

V2 只做两处扩展：

1. **软件包集合是可选的公共层**。`configs/common/packages/{base,lite,full}.config`
   由设备变体显式引用，不会被公共层自动带入。5.4 底座（NX30 Pro）不具备
   sing-box、HomeProxy 等符号，因此它使用 `package_set: custom`，由设备自己的
   `config.config` 定义软件包表。
2. **变体层**。同一设备的多个变体（Lite / Full）各自引用自己的层，顺序在
   设备层之后。

### 3.1 合并语义

`common/scripts/config_merge.py` 按层顺序合并原生 Kconfig 片段：同一符号
以后面的层为准，注释不进入合并结果。合并结果只是 `make defconfig` 的输入，
最终 `.config` 才是事实。

**已验证的陷阱**：`./scripts/feeds update/install` 会重写 `.config`。种子
必须在 feed 步骤**之后**、`make defconfig` **之前**写入，否则设备软件包请求
会被基线默认值静默替换（NX30 Pro 探针 run `46108752994` 的实测：3287 行、
552 个 `=y` 覆盖了 133 行的种子）。

## 4. 公共编译框架

`common/scripts/` 是与设备无关的框架实现；`scripts/` 保留稳定命令入口。

```text
common/scripts/
├── build-firmware.sh       通用固件构建驱动（8 个阶段）
├── verify-packages.sh      最终 .config 与软件包片段的比对
├── verify-partitions.sh    分区表与设备合同的比对
├── verify-images.sh        产物角色、大小与校验和的比对
├── config_merge.py         配置分层合并
├── partition_contract.py   设备树 / mtdparts 解析与比对
└── lib/framework.sh        公共 shell 辅助函数
```

### 4.1 构建阶段

```text
1 catalog gate   解析设备、源码版本、变体；缺事实即停止
2 source         按 commit 检出源码与 feeds
3 patch          按文件名顺序应用设备补丁
4 configure      合并层 → feeds → 写种子 → make defconfig → 审计最终配置
5 download       make download
6 compile        make -j
7 images         收集产物、校验角色与大小、生成 SHA256SUMS
8 publish        build-report.json
```

每个阶段把证据写进 `<artifact>/logs/`，因此失败的构建可以只凭日志定位。
驱动**不写任何闪存设备**，也不修改源码、feed 与产物目录之外的文件。

### 4.2 验证脚本

| 脚本 | 检查 | 失败含义 |
| --- | --- | --- |
| `verify-packages.sh` | 请求的符号是否存活、被排除的符号是否复活、互斥变体是否同时启用 | 构建输入与需求不一致 |
| `verify-partitions.sh` | 分区表是否与设备合同逐项相等 | 设备合同与实际布局不是同一份 |
| `verify-images.sh` | 产物角色是否齐全、大小是否越界、校验和是否覆盖全部产物 | 产物不可用或被混淆 |

三个脚本都接受 `--report` 写出 JSON 证据，并以状态码 `1` 表示校验失败、
`2` 表示参数错误。

## 5. 源码与 feeds 的锁定

- 源码：`sources/<id>.yml` 的 `revision`，40 位 commit。
- feeds：同一文件的 `feeds`，或设备 feed 锁。
- 设备专用源码：设备源码锁（NX30 Pro）或设备 feed 锁（TR3000）。
- 分支名只用于追溯，不参与构建解析。

所有 commit 于 **2026-12-01** 通过 `git ls-remote` 与 GitHub commit API 核实，
核实结果记录在 `sources/README.md` 与各源文件的注释里。

## 6. GitHub Actions

| 工作流 | 作用 |
| --- | --- |
| `validate.yml` | Pull Request 与推送的只读校验，不接触 Secrets |
| `build-matrix.yml` | 统一矩阵入口：设备 × 源码版本 × 变体 × 目标（固件/启动链） |
| `reusable-build.yml` | 通用构建任务，供矩阵调用 |
| `build-lite.yml` / `build-full.yml` / `build-uboot.yml` | TR3000 已验证流程，保留 |
| `build-nx30pro.yml` / `build-nx30pro-uboot.yml` | NX30 Pro 已验证流程，保留 |

矩阵工作流的约束：

- 只使用 `workflow_dispatch`，不监听 fork 的 Pull Request，不使用 Secrets。
- 缓存按“设备 + 源码版本 + 变体”隔离，避免不同目标互相污染。
- 产物只进入 artifact 与**草稿** Release；未在真机验证的设备不会发布为稳定版。
- 源码锁定、缓存键与产物名都包含 commit 或 profile 段，不会出现漂移。

## 7. 已知取舍

| 取舍 | 原因 |
| --- | --- |
| 不把 `configs/common/`、`feeds/common.conf`、`overlays/common/` 搬进 `common/` | 迁移会触及 TR3000 已验证流程；`common/` 只放新增的框架代码，映射见 `DIRECTORY-MAPPING.md` |
| YAML 而不是 JSON 存源码与设备 | 用户要求 `.yml`；标准库无 YAML，实现受限子集读取器并对未支持语法报错 |
| 通用驱动与设备驱动并存 | TR3000 与 NX30 Pro 的已验证实现更严格，通用驱动服务新设备 |
| 一个设备一个描述文件 | 避免目录与 JSON 清单描述同一设备 |

## 8. 未验证项

- AX6S 与 WR30U 均未在真机验证；WR30U 甚至没有完成启动链分区核实。
- 通用构建驱动只在 AX6S 上端到端跑通一次（见 `TEST-REPORT.md`），
  TR3000 与 NX30 Pro 继续使用各自的设备驱动。
- 25.12 内核上的任何设备组合都还没有构建过。
- 真机刷写、112M 分区切换与坏块风险评估全部未授权、未执行。
