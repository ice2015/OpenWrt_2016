# 多设备自编译工程 V2 实施计划

> 状态：实施中。分支 `feature/multi-device-build-v2`，工作树 `.worktrees/multi-device-build-v2`。
> 本文件记录**本次**实施范围、复用决策与阶段边界；它不是新的配置层。

## 0. 现状审查结论（Phase 1）

仓库在 `feature/multi-device-build-v2` @ `ed1e858` 的状态：

| 已有能力 | 位置 | 结论 |
| --- | --- | --- |
| 清单/分层模型（common → distribution → device → local） | `manifests/`、`tools/manifest.py`、`docs/configuration-layers.md` | 保留，不另建第二套目录体系 |
| TR3000 Lite/Full/U-Boot 构建实现 | `devices/tr3000/build/` | 已真机验证，作为回归基线 |
| 通用构建入口（发行版/设备/源码版本选择） | `.github/workflows/build.yml`、`reusable-build.yml` | 扩展为矩阵 |
| NX30 Pro 固件 + 启动链实现 | `codex/nx30pro-firmware-build` 分支 | **复用**，不重写 |

关键发现：`codex/nx30pro-firmware-build` @ `e248d56` 是本分支 `ed1e858` 的**直系后代**，
已经交付了 NX30 Pro 112M 的源码锁、设备补丁、配置层、契约测试、工作流与文档，
并且：

- 固件候选构建：run `46330694856` → `success`，产出 `factory.bin`（114032640 B）与
  `sysupgrade.bin`（109456169 B）；
- 启动链候选构建：run `46096386417` → `success`，产出 BL2 与 FIP。

因此本次 V2 工作的重点**不是**重写 NX30 Pro，而是：

1. 把这条既有实现并入 V2 分支（fast-forward，不重写历史）；
2. 补齐 V2 架构缺失的部分：源码版本目录（`sources/`）、公共软件包集（Base/Lite/Full）、
   通用构建框架（`common/scripts/`）、设备描述文件（`devices/<id>/device.yml`）、
   统一矩阵工作流、根级 BUILD/FLASH/RECOVERY/TEST-REPORT 文档、WR30U 与 AX6S 接入规范。

## 1. 复用与取舍

| 决策 | 取舍 | 理由 |
| --- | --- | --- |
| fast-forward 合并 `codex/nx30pro-firmware-build` | 复用 | 直系后代，无冲突；避免重复实现已被 CI 验证的构建链 |
| 保留 `manifests/*.json` 作为清单事实源 | 复用 | `tools/manifest.py` 只依赖标准库，测试已覆盖 |
| 新增 `sources/*.yml` 作为**源码版本目录** | 新增（不替换） | 现有清单一个发行版只能有一个 revision，无法表达 24.10 / 25.12 多版本 |
| 不把 `configs/common/`、`feeds/common.conf`、`overlays/common/` 搬到 `common/` | 不迁移 | 迁移会触及 TR3000 已验证流程，违反“无意义迁移”与设备隔离 |
| `common/` 只放**通用框架代码**与规格说明 | 新增 | 避免与既有分层目录产生第二份事实源 |
| YAML 使用受限子集 + 自研标准库解析器 | 新增 | 保持“校验阶段零第三方依赖”约束 |

## 2. 阶段与提交

| 阶段 | 内容 | 提交粒度 |
| --- | --- | --- |
| P0 | 并入既有 NX30 Pro 实现（fast-forward） | 复用提交，不重写 |
| P1 | V2 架构设计文档、新旧目录对照表、设备配置规范 | `docs(v2)` |
| P2 | 源码版本目录 `sources/` + 校验器、公共软件包集、通用框架 `common/scripts/`、`devices/<id>/device.yml` | `feat(v2)` |
| P3 | TR3000 迁移核对（回归基线不破坏） | `chore(v2)` |
| P4/P5 | NX30 Pro 112M：固件与启动链产物核验、CI 复跑、证据入档 | `docs(nx30pro)` |
| P6 | 统一 GitHub Actions 矩阵工作流 | `ci(v2)` |
| P7 | 根级 BUILD/FLASH/RECOVERY/TEST-REPORT 文档 | `docs(v2)` |
| P8 | WR30U / AX6S 接入规范与骨架 | `docs(v2)` |

## 3. 不做（本次明确排除）

- 不实施 114M 非 NMBM 分区移植。
- 不刷写任何设备，不执行 NAND 擦除，不改动本机路由器。
- 不合并 `master`/`main`，不 push --force，不 reset --hard。
- 不修改 `work/`、`output/`、`cache/` 中的生成内容作为人工编辑对象。
- 不把未经真机验证的产物描述为稳定版发布。

## 4. 交付物对照

| 用户要求 | 本次落点 |
| --- | --- |
| V2 工程架构设计文档 | `docs/V2-ARCHITECTURE.md` |
| 新旧目录结构对照表 | `docs/DIRECTORY-MAPPING.md` |
| 公共编译框架 | `common/scripts/` |
| 设备配置规范 | `docs/device-profile-spec.md` |
| NX30 Pro 112M U-Boot | `devices/nx30pro/build/build-uboot.sh` + 候选产物 |
| NX30 Pro 112M Full 固件 | `devices/nx30pro/build/build.sh` + 候选产物 |
| GitHub Actions 工作流 | `.github/workflows/build.yml`（矩阵）+ 设备专用工作流 |
| 自动化验证脚本 | `scripts/validate.sh`、`tools/sources.py`、`common/scripts/verify-*.sh` |
| 新设备接入指南 | `docs/adding-a-device.md`（更新）+ `docs/device-profile-spec.md` |
| BUILD/FLASH/RECOVERY/TEST-REPORT | 根目录同名文档 + 设备级文档 |
| Git Commit 与测试报告 | 按阶段提交 + `TEST-REPORT.md` |
