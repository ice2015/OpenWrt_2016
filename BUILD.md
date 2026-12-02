# BUILD — 多设备固件构建

本文件是 V2 工程的构建入口说明。设备专属细节在 `devices/<id>/docs/`，
架构说明在 [`docs/V2-ARCHITECTURE.md`](docs/V2-ARCHITECTURE.md)。

## 1. 前置条件

| 项 | 要求 |
| --- | --- |
| 固件编译 | Linux 或 WSL2。原生 Windows 只用于编辑、校验与 Git 操作 |
| 本地工具 | Bash、Python 3.11+（仅标准库）、git |
| CI | GitHub Actions 是主要构建环境 |
| 磁盘 | 一次完整构建峰值约 40 GB（源码 + 工具链 + 软件包 + ccache） |
| 网络 | 需要访问 GitHub、源码镜像站与 feed 仓库 |

## 2. 仓库校验

```sh
bash scripts/validate.sh
python3 -m unittest discover -s tests -v
```

`validate.sh` 依次校验源码版本目录、设备描述目录与清单目录。

## 3. 选择目标

```sh
bash scripts/list-targets.sh
```

输出格式为“来源 / 设备 / 状态 / 显示名”。状态：

| 状态 | 含义 |
| --- | --- |
| `ready` | 允许开始构建 |
| `unresolved` | 有必填事实未确认，状态码 `3` 阻止构建 |

查看一个目标的完整解析结果：

```sh
python3 tools/manifest.py resolve \
  --distribution immortalwrt-mt798x --device nx30pro \
  --require-build-ready
```

## 4. 源码版本

| 来源 ID | 内核 | 说明 |
| --- | --- | --- |
| `immortalwrt-24.10` | 6.6 | V2 主线来源 |
| `immortalwrt-25.12` | 6.12 | 长期支持来源 |
| `immortalwrt-mt798x` | 5.4 | NX30 Pro 112 MiB 设备 fork |
| `immortalwrt-mt798x-6.6-tr3000` | 6.6 | TR3000 基线 |
| `openwrt-24.10` | 6.6 | 上游对照来源 |

每个来源的 commit 与 feed commit 记录在 `sources/<id>.yml`，规则见
[`sources/README.md`](sources/README.md)。

## 5. 通用构建（通用驱动）

适用于 `build.driver: generic` 的设备：

```sh
bash scripts/build-firmware.sh \
  --device <device> --source <source> --variant <variant> \
  [--allow-planned] \
  --source-dir work/<device>-source \
  --feed-dir work/<device>-feeds \
  --artifact-dir output/<device> \
  --jobs 12
```

先做一次只解析、不下载的检查：

```sh
bash scripts/build-firmware.sh --device ax6s --source immortalwrt-24.10 \
  --variant full --allow-planned --check-only
```

阶段与产物见 [`docs/V2-ARCHITECTURE.md`](docs/V2-ARCHITECTURE.md) 第 4 节。
每个阶段把证据写进 `<artifact-dir>/logs/`。

## 6. 设备专属构建

| 设备 | 命令 | 说明 |
| --- | --- | --- |
| TR3000 Lite | `bash scripts/build-lite.sh --source-dir DIR --upstream-dir DIR --artifact-dir DIR` | 已真机验证的流程 |
| TR3000 Full | `bash scripts/build-full.sh ...` | 已真机验证的流程 |
| TR3000 U-Boot | `bash scripts/build-uboot.sh --source-dir DIR --artifact-dir DIR` | 独立于系统固件 |
| NX30 Pro 固件 | `bash devices/nx30pro/build/build.sh --lock ... --source-dir ... --feed-dir ... --artifact-dir ...` | 候选固件 |
| NX30 Pro U-Boot | `bash devices/nx30pro/build/build-uboot.sh ...` | 候选启动链 |

## 7. 构建后的校验

```sh
# 软件包契约：请求的符号是否存活、互斥变体是否同时启用
bash scripts/verify-packages.sh --config <final.config> --fragment <fragment.config>

# 分区合同：实际分区表是否与设备合同逐项相等
bash scripts/verify-partitions.sh --device <device> --device-tree <dts>
bash scripts/verify-partitions.sh --device <device> --table <mtdparts 文件>

# 产物契约：角色、大小上限与校验和
bash scripts/verify-images.sh --device <device> --image-dir <images 目录>
```

三个脚本都以状态码 `1` 表示校验失败、`2` 表示参数错误，并支持 `--report`
写出 JSON 证据。

## 8. GitHub Actions

| 工作流 | 触发 | 产物 |
| --- | --- | --- |
| `validate.yml` | 推送与 Pull Request | 只读校验报告 |
| `build-matrix.yml` | 手动（矩阵） | 固件、U-Boot、日志、报告 |
| `build-lite.yml` / `build-full.yml` / `build-uboot.yml` | 手动 | TR3000 固件与启动链 |
| `build-nx30pro.yml` / `build-nx30pro-uboot.yml` | 手动 | NX30 Pro 候选固件与候选启动链 |

矩阵工作流的缓存按“设备 + 来源 + 变体”隔离；产物只进入 artifact 与
**草稿** Release，未在真机验证的设备不会被发布为稳定版。

## 9. 已知问题

| 症状 | 原因 | 处理 |
| --- | --- | --- |
| 种子被基线覆盖 | `feeds update/install` 会重写 `.config` | 种子必须在 feed 步骤之后写入（框架已如此实现） |
| 带连字符的软件包被丢弃 | 合并器只接受字母数字下划线 | `config_merge.py` 已允许连字符 |
| `check-size` 静默删除工厂镜像 | 镜像超过 `IMAGE_SIZE` 时 `rm -f` 且 `.IGNORE` 吞掉错误 | 用 `verify-images.sh` 校验上限，构建日志保留 `image-install.log` |
| Runner 磁盘写满 | 默认镜像只有 20~25 GB | 深度清理 Runner 镜像，限制 ccache 为 5G |
| Actions 6 小时超时 | 基线残留 `ruby` 触发 Rust 工具链自举 | 在软件包集合中显式排除 `ruby` 与 `libruby` |

更多已核实的问题见
[`.agents/skills/openwrt-firmware-config/SKILL.md`](.agents/skills/openwrt-firmware-config/SKILL.md)。
