# OpenWrt / ImmortalWrt 多设备自编译工程详细说明书

> 本文档面向日常维护与使用本仓库的操作者，说明项目的目录分层、源码版本选择、各型号设备（TR3000、NX30 Pro、AX6S、WR30U）的固件与 U-Boot 编译流程、单独插件的编译与导入方法，以及校验与安全边界。
>
> - 构建速查：[`BUILD.md`](BUILD.md)
> - 刷写边界：[`FLASH.md`](FLASH.md)
> - 恢复流程：[`RECOVERY.md`](RECOVERY.md)
> - 验证记录：[`TEST-REPORT.md`](TEST-REPORT.md)

---

## 1. 工程架构与核心原则

本仓库以 **GitHub Actions（Ubuntu）** 为主要构建环境，本地仅支持在 **Linux / WSL2** 下编译固件（原生 Windows 仅用于编辑、校验与 Git 操作）。

### 1.1 配置分层优先级

所有配置严格按以下顺序逐层叠加，后层可有意覆盖前层：

```text
common → distribution → device → variant → local
```

- `configs/common/`、`feeds/common.conf`、`overlays/common/`：仅放适用于全部设备的公共策略。
- `configs/common/packages/`：V2 公共软件包集合（`base` / `lite` / `full` 及可选模块），由设备变体显式引用，不会自动注入未引用的设备。
- `configs/distributions/`、`feeds/<dist>.conf`：OpenWrt 与 ImmortalWrt 的发行版差异。
- `devices/<id>/`：单个设备的全部描述（`device.yml`）、配置片段、补丁、overlay、U-Boot 源码锁与专属构建脚本。
- `local/`：个人密码、Wi-Fi 凭据、SSH 公钥与私有配置（已被 `.gitignore` 忽略，除 `local/README.md` 外严禁提交）。

### 1.2 两个独立的状态轴

V2 目录把 **“能否编译”** 与 **“是否真机验证”** 明确分开：

| 设备 ID | 型号 | 验证状态（`status`） | 允许编译（`build.ready`） | 构建驱动（`build.driver`） |
| --- | --- | --- | --- | --- |
| `tr3000` | Cudy TR3000 v1 | `verified`（已真机验证） | `true` | `device-specific` |
| `nx30pro` | H3C Magic NX30 Pro (112M) | `candidate`（已编译，未真机验证） | `true` | `device-specific` |
| `ax6s` | Xiaomi Redmi AX6S (RB03) | `planned`（未真机验证） | `true`（需 `--allow-planned`） | `generic` |
| `wr30u` | Xiaomi Mi Router WR30U | `planned` | `true`（需 `--allow-planned`） | `generic` |

> [!IMPORTANT]
> **编译成功 ≠ 真机可用。** 未在真机验证的设备产物仅作为候选（`candidate`）或草稿（prerelease draft），不会发布为稳定版。

---

## 2. 固件源码版本选择（`sources/`）

所有可用的固件源码版本登记在 [`sources/`](sources/README.md) 目录中，每个版本一个 YAML 文件。**所有构建只按 40 位完整 `revision`（Commit SHA）检出代码**，分支名仅用于追溯，不参与构建解析。

### 2.1 当前已登记的源码版本

| 来源 ID | 仓库 | 内核 | 状态 | 适用设备与说明 |
| --- | --- | --- | --- | --- |
| `immortalwrt-mt798x-6.6-tr3000` | `padavanonly/immortalwrt-mt798x-6.6` | `6.6` | `pinned` | **TR3000 基线**（Lite/Full 已真机验证）；feeds 来自 `devices/tr3000/lite/feeds.lock` |
| `immortalwrt-mt798x` | `hanwckf/immortalwrt-mt798x` | `5.4` | `pinned` | **NX30 Pro 112 MiB Fork**；revision 与 feeds 事实源为 `devices/nx30pro/source-lock.json` |
| `immortalwrt-24.10` | `immortalwrt/immortalwrt` | `6.6` | `pinned` | **V2 历史基线来源**；24.10 luci 源不含 Tailscale Web 应用 |
| `immortalwrt-25.12` | `immortalwrt/immortalwrt` | `6.12` | `pinned` | **长期支持来源**（AX6S、WR30U）；提供 `luci-app-tailscale-community`（尚无设备完成真机验证） |
| `openwrt-24.10` | `openwrt/openwrt` | `6.6` | `pinned` | 上游对照来源 |

查看与校验源码目录：

```sh
python3 tools/source_catalog.py list
python3 tools/source_catalog.py show immortalwrt-24.10
python3 tools/source_catalog.py validate
```

### 2.2 版本差异与如何选型

1. **常规新设备**：可按需选择 `immortalwrt-24.10`（6.6 内核）或 `immortalwrt-25.12`（6.12 内核，当前用于 AX6S、WR30U，提供 `luci-app-tailscale-community`）。
2. **专用闭源/硬件适配 Fork（如 TR3000、NX30 Pro 112M）**：设备描述 `devices/<id>/device.yml` 中的 `source` 字段已绑定专用来源，通用驱动会拒绝跨源混用，防止分区与驱动失配。
3. **版本差异包层**：通用驱动会自动加载 `configs/common/packages/sources/<source_id>.config`（例如 `immortalwrt-24.10.config` 会显式屏蔽不存在的 `luci-app-tailscale` 符号，`immortalwrt-25.12.config` 则启用 `luci-app-tailscale-community`）。

---

## 3. 公共软件包集合与可选模块

公共软件包策略位于 [`configs/common/packages/`](configs/common/packages/README.md)，均使用原生 OpenWrt `CONFIG_...` 语法：

| 文件 | 集合/模块 | 内容摘要 |
| --- | --- | --- |
| `base.config` | Base | LuCI + HTTPS (`luci-ssl-openssl`) + 简体中文 + `dnsmasq-full` + `openssh-sftp-server` |
| `lite.config` | Lite | Base + Argon 主题 + WOL (`luci-app-wol` / `etherwake`) + TTYD + `tcpdump-mini` / `iperf3` / `mtr-nojson` |
| `full.config` | Full | Lite + HomeProxy + `sing-box` + WireGuard (`kmod-wireguard` / `wireguard-tools` / `luci-proto-wireguard`) + `tailscale` + `frpc` + Cloudflare DDNS + SQM + `nlbwmon` |
| `modules/container.config` | 可选模块 | Docker 容器支持（默认关闭） |
| `modules/cloudflared.config` | 可选模块 | Cloudflare Tunnel 客户端（默认关闭，Token 部署时注入） |
| `modules/zram.config` | 可选模块 | ZRAM 压缩内存交换（默认关闭） |
| `modules/legacy-proxy.config` | 可选模块 | OpenClash / PassWall 互斥参考（不推荐与 HomeProxy 并存） |

> [!NOTE]
> - 6.6 内核中启用 WireGuard 必须选择 `CONFIG_PACKAGE_kmod-wireguard=y`，仅写 `CONFIG_WIREGUARD=y` 不会选中驱动包。
> - `base` / `lite` / `full` 均显式排除 `ruby` 与 `libruby`，避免触发数小时的 Rust 工具链自举导致 GitHub Actions 超时。
> - 5.4 内核底座（如 NX30 Pro）缺少 `sing-box`、`luci-app-homeproxy` 等符号，因此使用 `package_set: custom`，由设备层自带 `devices/nx30pro/config.config` 管理软件表。

---

## 4. 各设备固件与 U-Boot 编译流程

### 4.1 方式一：GitHub Actions 云端编译（推荐）

仓库提供两类工作流：

1. **统一矩阵入口**：[`.github/workflows/build-matrix.yml`](.github/workflows/build-matrix.yml)（Workflow 名称：**Build firmware matrix**）
   - 在 GitHub 仓库进入 **Actions → Build firmware matrix → Run workflow**，依次选择：
     - `device`：`tr3000` / `nx30pro` / `ax6s` / `wr30u`
     - `source`：与设备匹配的源码 ID（如 `ax6s` / `wr30u` 选 `immortalwrt-25.12`）
     - `variant`：如 `lite` 或 `full`
     - `target`：`firmware`（仅固件）、`uboot`（仅启动链）或 `firmware-and-uboot`（两者分别起 Job 编译）
     - `allow_planned`：编译 `ax6s` 等 `planned` 设备时必须勾选 `true`
     - `draft_release`：是否生成草稿 Release（未真机验证设备会自动标记为 `prerelease` 草稿）
2. **设备专用工作流**（已长期运行并保留）：
   - TR3000 Lite：[`.github/workflows/build-lite.yml`](.github/workflows/build-lite.yml)
   - TR3000 Full：[`.github/workflows/build-full.yml`](.github/workflows/build-full.yml)（支持开关 `include_tailscale` / `include_singbox` / `include_cloudflared`）
   - TR3000 DHCP U-Boot：[`.github/workflows/build-uboot.yml`](.github/workflows/build-uboot.yml)
   - NX30 Pro 112M 固件：[`.github/workflows/build-nx30pro.yml`](.github/workflows/build-nx30pro.yml)（支持 `probe_defconfig` 仅跑配置探针）
   - NX30 Pro 112M U-Boot：[`.github/workflows/build-nx30pro-uboot.yml`](.github/workflows/build-nx30pro-uboot.yml)

---

### 4.2 Cudy TR3000 v1（`tr3000`，已真机验证）

- **设备描述**：[`devices/tr3000/device.yml`](devices/tr3000/device.yml)
- **目标架构**：`mediatek/filogic`，profile `cudy_tr3000-v1-ubootmod`，UBI 分区 `112 MiB`（`114688 KiB`）

#### (1) 编译 TR3000 固件（Lite / Full）

需预先准备两份已检出到锁定 commit 的目录（参考 `build-lite.yml` / `build-full.yml`）：
- `--source-dir`：`https://github.com/padavanonly/immortalwrt-mt798x-6.6.git` @ `ec9ef10efc65da1e6d1de4e2c043c0e13d08eed8`
- `--upstream-dir`：`https://github.com/weekdaycare/immortalwrt-mt7981-cudy-tr3000.git` @ `cc777dfa3c1964518ddb2c310e8570830b11e954`

```sh
# 编译 Lite 固件（工业/接入段）
bash scripts/build-lite.sh \
  --source-dir work/tr3000-source \
  --upstream-dir work/tr3000-upstream \
  --artifact-dir output/tr3000-lite \
  --jobs 8

# 编译 Full 固件（家用路由，可按需开关模块）
bash scripts/build-full.sh \
  --source-dir work/tr3000-source \
  --upstream-dir work/tr3000-upstream \
  --artifact-dir output/tr3000-full \
  --jobs 8 \
  --include-tailscale false \
  --include-singbox true \
  --include-cloudflared true
```

产物输出在 `output/tr3000-*/firmware/`，包含 `*-cudy_tr3000-v1-ubootmod-squashfs-sysupgrade.bin` 及 `SHA256SUMS`。

#### (2) 编译 TR3000 DHCP U-Boot

U-Boot 与系统固件完全独立编译：
- 源码锁：[`devices/tr3000/uboot/uboot-source-lock.json`](devices/tr3000/uboot/uboot-source-lock.json)
- 锁定仓库：`https://github.com/weekdaycare/bl-mt798x-dhcpd.git` @ `f6b361ed80012244b1ed33be1b5080b4d65e83fb`

```sh
# 安装依赖（Ubuntu）：build-essential bison device-tree-compiler flex gcc-aarch64-linux-gnu libssl-dev qemu-user-static
git clone --filter=blob:none --no-checkout https://github.com/weekdaycare/bl-mt798x-dhcpd.git work/tr3000-uboot
git -C work/tr3000-uboot checkout --detach f6b361ed80012244b1ed33be1b5080b4d65e83fb

bash scripts/build-uboot.sh \
  --source-dir work/tr3000-uboot \
  --artifact-dir output/tr3000-uboot
```

脚本固定传入 `SOC=mt7981 BOARD=cudy_tr3000-v1 VERSION=2025 MULTI_LAYOUT=1`，产出 128 MiB 多布局 BL2 与 FIP 镜像。**严禁将 128 MiB 镜像刷入 256 MiB 硬件。**

---

### 4.3 H3C Magic NX30 Pro 112M（`nx30pro`，候选态）

- **设备描述**：[`devices/nx30pro/device.yml`](devices/nx30pro/device.yml)
- **源码锁**：[`devices/nx30pro/source-lock.json`](devices/nx30pro/source-lock.json)（`hanwckf/immortalwrt-mt798x` @ `740103d655bcee6da7bc3b49b1cfdfdee4cd5bb6`）
- **分区契约**：112 MiB NMBM 逻辑布局（`BL2` → `u-boot-env` → `Factory` → `FIP` → `ubi` 117,440,512 B）

#### (1) 编译 NX30 Pro 112M 固件

```sh
# 1. 仅校验源码锁与构建计划（不下载、不编译）
sh devices/nx30pro/build/build.sh \
  --lock devices/nx30pro/source-lock.json \
  --check-only

# 2. 完整编译（脚本会自动克隆锁定源码与 feeds，应用 devices/nx30pro/patches/ 并校验 DTS 与镜像）
sh devices/nx30pro/build/build.sh \
  --lock devices/nx30pro/source-lock.json \
  --source-dir work/nx30pro-source \
  --feed-dir work/nx30pro-feeds \
  --pinned-revision 740103d655bcee6da7bc3b49b1cfdfdee4cd5bb6 \
  --artifact-dir output/nx30pro-firmware \
  --jobs 8
```

> [!TIP]
> 若只想验证 `make defconfig` 后软件表是否完整而不耗时编译，可追加 `--probe-defconfig`，证据将输出到 `logs/` 与 `probe/`。

产物位于 `output/nx30pro-firmware/images/`：
- `*-h3c_nx30pro_112M-squashfs-factory.bin`（原始 UBI 镜像，<= 114688 KiB）
- `*-h3c_nx30pro_112M-squashfs-sysupgrade.bin`（带元数据的升级包）

#### (2) 编译 NX30 Pro 112M U-Boot

- **U-Boot 源码锁**：[`devices/nx30pro/uboot/uboot-source-lock.json`](devices/nx30pro/uboot/uboot-source-lock.json)
- **锁定仓库**：`https://github.com/Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`
- **额外宿主依赖**：除交叉编译器 `gcc-aarch64-linux-gnu` 外，还需安装 `npm`（用于前端 Failsafe 资源压缩）。

```sh
# 1. 仅检查 U-Boot 锁与布局合同
sh devices/nx30pro/build/build-uboot.sh \
  --lock devices/nx30pro/uboot/uboot-source-lock.json \
  --check-only

# 2. 克隆并编译
git clone --filter=blob:none --no-checkout https://github.com/Yuzhii0718/bl-mt798x-dhcpd work/nx30pro-uboot
git -C work/nx30pro-uboot checkout --detach e4cf4dc72d451dc7a86c9508390ad5a2e50743c4

sh devices/nx30pro/build/build-uboot.sh \
  --lock devices/nx30pro/uboot/uboot-source-lock.json \
  --source-dir work/nx30pro-uboot \
  --artifact-dir output/nx30pro-uboot
```

产出 `bl2-mt7981_h3c_magic-nx30-pro_SP1_md5-*.img` 与 `fip-mt7981_h3c_magic-nx30-pro_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-*.bin`。**U-Boot 默认布局为 `immortalwrt-112m`，切换布局前必须完成整片闪存只读备份。**

---

### 4.4 Xiaomi Redmi AX6S（`ax6s`，V2 通用驱动 `generic`）

- **设备描述**：[`devices/ax6s/device.yml`](devices/ax6s/device.yml)
- **说明文档**：[`devices/ax6s/README.md`](devices/ax6s/README.md)
- **目标架构**：`mediatek/mt7622`，profile `xiaomi_redmi-router-ax6s`，源码 `immortalwrt-25.12`（`full` 变体）
- **U-Boot 说明**：`uboot.mode: external`，原厂 `Preloader` / `ATF` / 主 `u-boot` 保持不变；ImmortalWrt 25.12 源码树内 `uboot-mediatek` 直接构建二级链式引导 `ubi-loader.itb`（上限 `512 KiB`），**本仓库不单独维护外部 U-Boot 源码锁**。
- **分区与镜像契约**：10 分区 `physical` 固定布局，`ubi-loader` 分区 `524,288 B`（`512 KiB`），`ubi` 分区 `0x7280000`（`120,061,952 B` = `117,248 KiB`）；`sysupgrade.itb` 上限 `117,248 KiB`，`factory.bin`（前置 `512 KiB` `ubi-loader`）上限 `117,760 KiB`，`ubi-loader.itb` 上限 `512 KiB`。

```sh
# 1. 解析构建计划（不下载、不编译；因 status=planned 必须显式传 --allow-planned）
bash common/scripts/build-firmware.sh --source immortalwrt-25.12 --device ax6s --variant full --allow-planned --check-only

# 2. 执行完整构建（8 阶段：门禁 → 源码/feeds → 补丁 → 配置审计 → 下载 → 编译 → 镜像契约校验 → build-report.json）
bash common/scripts/build-firmware.sh --source immortalwrt-25.12 --device ax6s --variant full --allow-planned \
  --source-dir <source-dir> --feed-dir <feed-dir> --artifact-dir <artifact-dir>
```

---

### 4.5 Xiaomi Mi Router WR30U（`wr30u`，可编译候选 / 未真机验证）

- **设备描述**：[`devices/wr30u/device.yml`](devices/wr30u/device.yml)
- **说明文档**：[`devices/wr30u/README.md`](devices/wr30u/README.md)
- **支持变体与源码**：
  - `full` 变体使用 `immortalwrt-25.12`（profile：`xiaomi_mi-router-wr30u-ubootmod`，NMBM 112 MiB `ubi` 布局，`sysupgrade.itb` 上限 `114688 KiB`）。
  - 独立多布局 DHCP U-Boot 由 [`devices/wr30u/build/build-uboot.sh`](devices/wr30u/build/build-uboot.sh) 与 [`devices/wr30u/uboot/uboot-source-lock.json`](devices/wr30u/uboot/uboot-source-lock.json) 驱动（`Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7`，默认 `immortalwrt-112m`）。
- **状态**：`planned`（`build.ready: true`，尚未真机刷写验证）。可通过 `common/scripts/build-firmware.sh --source immortalwrt-25.12 --device wr30u --variant full --allow-planned`（需指定 `--source-dir`/`--feed-dir`/`--artifact-dir`）或 GitHub Actions `Build Matrix`（`source=immortalwrt-25.12`、`allow_planned=true`）构建。

---

## 5. 单独插件的编译与导入

根据插件类型（纯应用/LuCI 界面 vs 内核模块 `kmod-*`），有两种方式编译并部署插件。更完整的操作细节与排障见 [`docs/package-build-and-install-guide.md`](docs/package-build-and-install-guide.md)。

### 5.1 方案 A：集成进固件编译（适合 `kmod-*` 与长期依赖）

1. **通用设备（V2 `generic` 驱动）**：
   - 仅针对单个设备：修改 `devices/<id>/config.config`（如追加 `CONFIG_PACKAGE_luci-app-example=y`）。
   - 针对公共集合：修改 `configs/common/packages/base.config`、`lite.config` 或 `full.config`，或启用 `configs/common/packages/modules/` 下的可选模块。
   - 仅限本机测试、不提交仓库的插件或配置：放入 `local/`（不入 Git）。
2. **专用设备（TR3000 / NX30 Pro）**：
   - TR3000：修改 `devices/tr3000/lite/config.seed`（或 `full/config.seed`）；若需新 feed，按 40 位 Commit SHA 固定写入对应的 `feeds.lock`。
   - NX30 Pro：修改 `devices/nx30pro/config.config`，并确保软件源与硬门禁在 `devices/nx30pro/source-lock.json` 中有对应记录。
3. **验证配置是否真正生效**：
   ```sh
   bash scripts/verify-packages.sh \
     --config <构建生成的 final.config> \
     --fragment <请求的片段.config> \
     --strict
   ```

### 5.2 方案 B：使用 OpenWrt / ImmortalWrt SDK 单独编译 `.ipk`（无需重刷固件）

适合独立命令行工具、纯 LuCI 界面插件或第三方插件，耗时仅数分钟：

1. **在本地已有的源码树中单编**（如果刚用 `scripts/build-firmware.sh` 编译过工具链）：
   ```sh
   cd work/ax6s-source
   ./scripts/feeds update -a && ./scripts/feeds install -a
   make package/<包名>/compile -j$(nproc) V=s
   # 生成的 .ipk 位于 bin/packages/<arch>/ 下
   ```
2. **使用官方预编译 SDK（适合 GitHub Actions 或无完整源码树时）**：
   - 从对应版本下载与目标架构一致的 SDK（如 TR3000 / WR30U 为 `mediatek/filogic` 的 `aarch64_cortex-a53`；AX6S 为 `mediatek/mt7622`）。
   - 解压后克隆第三方插件到 `package/<name>`，执行 `./scripts/feeds update -a && ./scripts/feeds install -a && make defconfig && make package/<name>/compile -j$(nproc) V=s`。
   - 完整示例工作流模板见 [`docs/package-build-and-install-guide.md`](docs/package-build-and-install-guide.md) 第三节。

### 5.3 将 `.ipk` 导入运行中的路由器

```sh
# 1. 在路由器上检查架构与剩余空间（/overlay 至少预留插件体积 3 倍空间）
opkg print-architecture
df -h /overlay

# 2. 从本机上传 .ipk 到路由器的内存临时目录 /tmp
scp ./example.ipk root@192.168.10.1:/tmp/

# 3. 在路由器上安装并清理临时文件
opkg update
opkg install /tmp/example.ipk
rm -f /tmp/example.ipk
```

> [!WARNING]
> **必须上传到 `/tmp`**，切勿直接写入持久化闪存目录以免挤爆 `/overlay`。若安装失败提示内核版本或 `kernel (= ...)` 依赖不匹配，说明该 `kmod-*` 与当前固件内核版本不一致，必须使用方案 A 随固件一同编译。

---

## 6. 日常校验、清理与新设备接入

### 6.1 提交前必跑的自动化检查

```sh
# 1. 校验源码目录 (sources/)、设备描述 (devices/*/device.yml) 与清单 (manifests/)
bash scripts/validate.sh

# 2. 列出所有来源/设备组合与就绪状态
bash scripts/list-targets.sh

# 3. 运行全部本地单元测试（注意：test_scripts.py 中有 2 项检查要求 work/ 目录不存在）
python3 -m unittest discover -s tests -v
```

### 6.2 产物与契约独立校验命令

```sh
# 软件包契约（检查缺失包、禁用复活、互斥包冲突）
bash scripts/verify-packages.sh --config <final.config> --fragment <fragment.config>

# 分区合同（比对设备树 DTS 或 mtdparts 文件与 device.yml）
bash scripts/verify-partitions.sh --device <id> --device-tree <path/to/dts>
bash scripts/verify-partitions.sh --device <id> --table <path/to/mtdparts>

# 镜像产物契约（检查角色齐全、大小上限、SHA256SUMS 完整性）
bash scripts/verify-images.sh --device <id> --image-dir <images_dir>
```

### 6.3 清理本地生成目录

```sh
bash scripts/clean.sh work     # 清理 work/（源码与 feeds 检出目录）
bash scripts/clean.sh output   # 清理 output/（构建产物与日志）
bash scripts/clean.sh cache    # 清理 cache/
```

### 6.4 接入新设备

请严格按照 [`docs/adding-a-device.md`](docs/adding-a-device.md) 与 [`docs/device-profile-spec.md`](docs/device-profile-spec.md) 操作：
1. 在锁定源码的真实 commit 中核实 `target`、`subtarget`、`profile`、分区表与镜像大小上限，**禁止从其他型号猜测复制，未核实字段填 `UNRESOLVED`**。
2. 创建 `devices/<id>/device.yml`、设备配置片段与文档。
3. 运行 `bash scripts/validate.sh` 与 `python3 -m unittest discover -s tests -v` 验证门禁与隔离性。

---

## 7. 安全与刷写边界

- 本仓库的任何脚本与 GitHub Actions 工作流**只负责生成与校验镜像，绝不执行任何写入闪存的操作**。
- `factory.bin`、`sysupgrade.bin` / `.itb` 与 `BL2` / `FIP` 属于三类不同用途的产物，**严禁跨类混刷**。
- 刷写前必须完成当前分区表核对、整片闪存与 `Factory`（MAC/无线校准）分区只读备份，并确认具备不依赖候选产物的独立恢复路径（见 [`FLASH.md`](FLASH.md) 与 [`RECOVERY.md`](RECOVERY.md)）。
