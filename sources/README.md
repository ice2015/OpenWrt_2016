# 源码版本目录（sources/）

本目录是 V2 工程的**源码版本事实源**。每个 `sources/<id>.yml` 描述一个可复现的
固件源码版本：

| 字段 | 含义 |
| --- | --- |
| `id` | 源码版本 ID，进入命令行与工作流输入 |
| `distribution` | 发行版族（`immortalwrt` / `openwrt` / 设备专用 fork） |
| `repository` | 上游仓库地址（只允许 https） |
| `branch` | 追踪的分支名，仅供追溯，**构建只使用 `revision`** |
| `revision` | 40 位完整 commit SHA |
| `kernel` | 内核系列（`6.6` / `6.12` / `5.4`） |
| `feeds` | 每个 feed 的仓库、分支与完整 commit SHA |
| `lock` | 可选：指向设备源码锁，由锁提供 repository/revision/kernel/feeds |
| `status` | `pinned` / `candidate` / `blocked` |
| `notes` | 事实说明与适用范围 |

## 两种来源写法

1. **内联**：仓库、分支、commit、feeds 都写在本文件里（`immortalwrt-24.10` 等）。
2. **锁引用**：`lock:` 指向设备源码锁（例如 `devices/nx30pro/source-lock.json`），
   由锁提供 repository / revision / kernel / feeds。设备锁是唯一事实源，
   目录只做登记，避免两份 revision 漂移。

## 规则

- 构建**只**按 `revision` 检出代码，任何分支名都不会在构建时被解析。
- `status: pinned` 的来源，其源码与全部 feed 都必须是 40 位 commit。
- `status: blocked` 的来源必须至少保留一个 `UNRESOLVED` 字段，作为未核实门禁。
- 校验命令：

  ```sh
  python3 tools/sources.py validate
  python3 tools/sources.py list
  python3 tools/sources.py show immortalwrt-24.10
  ```

## 当前登记的版本

| id | 内核 | 状态 | 适用范围 |
| --- | --- | --- | --- |
| `immortalwrt-24.10` | 6.6 | pinned | V2 主线来源；上游自带 NX30 Pro NMBM（UBI 64 MiB） |
| `immortalwrt-25.12` | 6.12 | pinned | 长期支持来源；尚无设备完成真机验证 |
| `immortalwrt-mt798x` | 5.4 | pinned | NX30 Pro 112 MiB 设备 fork（由设备源码锁提供事实） |
| `openwrt-24.10` | 6.6 | pinned | 上游对照来源 |

所有 commit 与 feed revision 于 **2026-12-01** 通过 `git ls-remote` 与 GitHub
commit API 核实。SHA 解析记录见 `docs/V2-ARCHITECTURE.md`。
