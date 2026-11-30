# NX30 Pro 112M 固件构建与 factory.bin 修复 Agent 交接

> 更新日期：2026-11-30  
> 当前阶段：验证（远程 GitHub Actions CI 构建运行中）  
> 总体状态：进行中  

## 目标

完成 H3C Magic NX30 Pro（112M UBI 布局）固件构建修复，解决前期 GitHub Actions 构建中 `sysupgrade.bin` 正常生成但 `*h3c_nx30pro_112M-*factory.bin` 缺失（被 OpenWrt `check-size` 静默删除）的问题，确保 GitHub Actions 构建产生完整工件并通过产物与哈希校验。

## 先读文件

1. `AGENTS.md` — 仓库基本规范与必需校验命令（`bash scripts/validate.sh` 与 `python -m unittest discover -s tests -v`）。
2. `.agents/skills/openwrt-firmware-config/SKILL.md` — 固件配置分层与已知合并/排错指引。
3. `.agents/skills/agent-handoff/SKILL.md` — Agent 交接事实优先、状态分离与授权边界规范。
4. `devices/nx30pro/docs/BUILD.md` 与 `devices/nx30pro/docs/FLASH.md` — NX30 Pro 构建、刷写与产物契约说明。
5. `devices/nx30pro/patches/0001-mediatek-add-nx30pro-112m-profile.patch` — 设备树与 Profile 容量定义补丁（`IMAGE_SIZE := 114688k`）。
6. `devices/nx30pro/source-lock.json` 与 `manifests/devices/nx30pro.json` — 固件来源锁与容量上限约束元数据。

## 确认决策

- **容量限制对齐硬件 DTS**：`Device/h3c_nx30pro_112M` 规范容量上限从保守的 108 MiB（`110592k`）提升为与 DTS `ubi` 分区（`0x7000000` = 112 MiB）完全一致的 `114688k`（112 MiB），同架构设备如 `xiaomi_mi-router-wr30u-112m` 均采用该标准。
- **镜像诊断可见性增强**：在 `devices/nx30pro/build/build.sh` Stage 6 中追加捕获 `make target/linux/install V=s` 写入 `logs/image-install.log`，打破 `QUIET=1` 与 `.IGNORE` 掩盖 `check-size` / `ubinize` 警告的隐患；Stage 7 保留完整文件大小（`ls -la`）并在工件校验失败时直接高亮致命告警。
- **配置与设备隔离**：严格保持 `common → distribution → device → local` 分层，所有 NX30 Pro 专属逻辑保留在 `devices/nx30pro/` 目录下，不影响 TR3000、A6S 等其他设备。
- **构建分支与工作流**：当前工作位于分支 `codex/nx30pro-firmware-build`，对应工作流 `.github/workflows/build-nx30pro.yml`。

## 当前状态

### 已完成

- [已完成] **根本原因查明与定位**：确认上一 CI 运行（Run `46146552901`）中，全套件生成的 UBI 原始镜像略微超过 `110592k`，触发 `include/image-commands.mk` 中的 `check-size` 静默执行 `rm -f $@`，且 `include/image.mk` 中的 `.IGNORE` 规则使 `make` 最终以 0 成功退出，导致 `factory.bin` 缺失而构建未报编译错误。
- [已完成] **诊断机制增强**：修改 `devices/nx30pro/build/build.sh`，在编译后捕获详细镜像安装日志、全量归档产物元数据并在工件缺失时输出关键诊断。
- [已完成] **容量规范调整**：更新 `devices/nx30pro/patches/0001-mediatek-add-nx30pro-112m-profile.patch`、`devices/nx30pro/source-lock.json` 与 `manifests/devices/nx30pro.json`，容量统一为 `114688k`。
- [已完成] **契约与回归测试对齐**：更新 `tests/scripts/test_nx30pro_firmware_build.py` 与 `tests/structure/test_nx30pro_firmware_contract.py`，全部测试通过。
- [已完成] **本地代码提交与推送**：
  - Commit ID：`e4f881d83222de23891dfb6a8f5ce36b85740233`
  - 分支：`origin/codex/nx30pro-firmware-build`
- [已完成] **触发远程构建**：通过 `gh workflow run build-nx30pro.yml --ref codex/nx30pro-firmware-build` 触发远程验证。

### 已设计未实施

- 无（本阶段所需的两项关键修复已全部实施落地）。

### 待验证、失败或受阻

- [待验证] **GitHub Actions 构建 Run `46330694856` 最终结果**：
  - 任务链接：https://github.com/ice2015/OpenWrt_2016/actions/runs/46330694856
  - 运行状态：`in_progress`（截至 2026-11-30 08:46 仍在运行）
  - 预期耗时：通常约为 1 小时 15 分钟至 1 小时 30 分钟。
  - 解除条件：等待 GitHub Actions 执行完毕，验证产物工件是否成功包含 `*h3c_nx30pro_112M-*factory.bin`。
- [待验证] **真机固件刷写与物理硬件验证**：
  - 需待远程 CI 产物生成后，由拥有物理硬件并获得授权的人员进行实际测试（本会话无物理硬件，禁止直接刷机）。

## 验证证据

| 命令或检查 | 结果 | 说明 |
|---|---|---|
| `bash scripts/validate.sh` | 通过 | Manifest catalog 校验完全正常。 |
| `python3 -m unittest discover -s tests/manifest` | 通过 | 8 个测试全部通过（0.026s）。 |
| `python3 -m unittest discover -s tests/structure` | 通过 | 184 个测试全部通过（3.349s）。 |
| `python3 -m unittest discover -s tests/skills` | 通过 | 15 个测试全部通过（0.012s）。 |
| `python3 -m unittest discover -s tests/workflows` | 通过 | 37 个测试全部通过（0.017s）。 |
| `python3 -m unittest discover -s tests/device` | 通过 (12 skipped) | 设备硬件抽象测试用例正常跳过。 |
| `python3 -m unittest discover -s tests/scripts -p "test_nx30pro*.py"` | 通过 | 199 个 NX30 Pro 脚本与固件编排测试全部通过（5.2s）。 |
| `python3 -m unittest tests/scripts/test_scripts.py` | 通过 | 35 个脚本基础测试全部通过（6.005s）。 |
| `python3 -m unittest tests/scripts/test_full_build_evidence.py ...` | 通过 | 10 个构建证据测试全部通过（2.233s）。 |
| `git push origin codex/nx30pro-firmware-build --dry-run` | 通过 | 远端写入权限与分支引用无冲突。 |
| `git push origin codex/nx30pro-firmware-build` | 通过 | 本地 Commit `e4f881d` 已成功同步至 GitHub。 |
| `gh workflow run build-nx30pro.yml` | 通过 | 成功创建 Run `46330694856`。 |
| `python3 -m unittest discover -s tests/scripts` (整体无过滤) | 中断（超时） | TR3000 网络容灾与 WiFi 状态轮询测试耗时较长累积超时（单测 `test_tr3000_full_uplink.py` 单独运行 41.9s 通过，非报错故障）。 |
| 远程构建工件包含 `*factory.bin` 检查 | 未运行（待结束） | 远程构建任务 `46330694856` 处于执行中。 |

## 下一步

1. **检查 GitHub Actions Run `46330694856` 结果**
   - 输入：Run ID `46330694856`（分支 `codex/nx30pro-firmware-build`）。
   - 修改范围：无（纯只读检查）。
   - 验证：执行 `gh run view 46330694856` 与 `gh run view 46330694856 --log-failed`（若有异常）。
   - 停止条件：若构建成功，进入第 2 步；若构建失败，根据 `logs/image-install.log` 与 failure 日志定位新原因。

2. **验证构建工件清单与哈希**
   - 输入：下载的 CI Artifacts。
   - 修改范围：检查工件目录。
   - 验证：确认是否生成以下产物并具有合法的 SHA256：
     - `openwrt-mediatek-filogic-h3c_nx30pro_112m-initramfs-kernel.bin`
     - `openwrt-mediatek-filogic-h3c_nx30pro_112m-squashfs-sysupgrade.bin`
     - `openwrt-mediatek-filogic-h3c_nx30pro_112m-squashfs-factory.bin`
   - 停止条件：若 `factory.bin` 依然缺失，检查 `image-install.log` 中的 UBI 配方与体积输出。

3. **同步测试报告文档**
   - 输入：成功构建的 Run ID、Commit 哈希与工件校验结果。
   - 修改范围：`devices/nx30pro/docs/TEST-REPORT.md` 与 `.superpowers/sdd/2026-11-27-nx30pro-firmware-redesign/progress.md`。
   - 验证：更新测试记录与状态账本，执行 `bash scripts/validate.sh` 确保文档合规。

## 权限边界

允许：
- 查询与检视 GitHub Actions 构建日志（`gh run view` / `gh run download` 等只读操作）。
- 检视本地工作区文件与运行本地单元测试。
- 修改文档或继续调整 NX30 Pro 专属配置/补丁。

未授权或禁止：
- 禁止直接执行硬件刷机（`flash_erase`、`nandwrite` 等危险操作）。
- 禁止修改无关设备目录（如 `devices/tr3000/` 等）。
- 禁止擅自向 `local/` 写入或提交明文凭据、密码或私钥。

## 工作区与文件归属

- 本任务新增或修改：
  - `devices/nx30pro/build/build.sh`
  - `devices/nx30pro/patches/0001-mediatek-add-nx30pro-112m-profile.patch`
  - `devices/nx30pro/source-lock.json`
  - `manifests/devices/nx30pro.json`
  - `tests/scripts/test_nx30pro_firmware_build.py`
  - `tests/structure/test_nx30pro_firmware_contract.py`
  - `devices/nx30pro/docs/` 下的配套文档说明
  - `docs/handoffs/2026-11-30-nx30pro-firmware-factory-image-handoff.md`（本交接文件）
- 用户原有或本地工作区未跟踪文件（必须保留，不得误删或未经允许提交）：
  - `.agents/skills/agent-handoff/README.md`
  - `skills/`
- 生成目录（不得手动修改）：
  - `work/`、`output/`、`cache/`

## 下一 Agent 启动提示

> 先读取 `AGENTS.md`、本交接文件（`docs/handoffs/2026-11-30-nx30pro-firmware-factory-image-handoff.md`）及“先读文件”列表。当前已完成根本原因排查、诊断捕获增强、容量门禁调整（`114688k`）以及代码提交推送；远程 GitHub Actions 构建（Run ID `46330694856`）已在后台运行中。请从“下一步”第 1 项开始检查该 Run 的完成状态，验证工件是否包含 `*factory.bin`。严格遵守“权限边界”，不得执行未授权的硬件刷写操作。

## 变更摘要

- 2026-11-30：排查定位 Run `46146552901` 缺失 `factory.bin` 的根本原因为 OpenWrt `check-size` 触发 `rm -f` 及 `.IGNORE` 静默吞掉错误；实施诊断日志捕获增强，调整补丁 `IMAGE_SIZE` 为 `114688k`；通过单元测试，提交并推送 commit `e4f881d`，触发 CI Run `46330694856`；创建本交接文件。
