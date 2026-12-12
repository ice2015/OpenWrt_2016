# Xiaomi Redmi AX6S (`ax6s`)

## 当前状态

- **设备状态**：`planned`（`build.ready: true`，可编译候选，**尚未真机刷写验证**）
- **固件来源**：`immortalwrt-25.12`（`full` 变体，profile：`xiaomi_redmi-router-ax6s`，`mediatek/mt7622`）
- **U-Boot 说明**：`uboot.mode: external`，设备自带的原厂 `Preloader`、`ATF` 与主 `u-boot` 保持不变；ImmortalWrt 25.12 源码树内 `uboot-mediatek` 会直接编出二级链式引导镜像 `ubi-loader.itb`（上限 `512 KiB`），用于写入 `ubi-loader` 分区。

## 分区与镜像契约

`devices/ax6s/device.yml` 记录了来自上游设备树的 10 分区 `physical` 固定布局（无 NMBM）：

| 分区 | 偏移（字节） | 大小（字节 / KiB） | 说明 |
| --- | --- | --- | --- |
| `Preloader` | `0` | `524288`（`512 KiB`） | 原厂保留 |
| `ATF` | `524288` | `262144`（`256 KiB`） | 原厂保留 |
| `u-boot` | `786432` | `524288`（`512 KiB`） | 原厂主 U-Boot 保留 |
| `u-boot-env` | `1310720` | `262144`（`256 KiB`） | U-Boot 环境 |
| `bdata` | `1572864` | `262144`（`256 KiB`） | 工厂配置 |
| `factory` | `1835008` | `524288`（`512 KiB`） | MAC / 无线校准 |
| `crash` | `2359296` | `262144`（`256 KiB`） | 崩溃记录 |
| `crash_log` | `2621440` | `262144`（`256 KiB`） | 崩溃日志 |
| `ubi-loader` | `2883584` | `524288`（`512 KiB`） | 二级链式 U-Boot 分区 |
| `ubi` | `3407872` | `120061952`（`117248 KiB`） | 内核与 rootfs FIT 镜像分区 |

构建产物角色与大小上限：

- `sysupgrade`（`*squashfs-sysupgrade.itb`）：上限 `117248 KiB`
- `factory`（`*factory.bin`，前置 `512 KiB` `ubi-loader`）：上限 `117760 KiB`
- `ubi-loader`（`*ubi-loader.itb`，ImmortalWrt 25.12 树内 `uboot-mediatek` 构建）：上限 `512 KiB`
- `initramfs-recovery`（`*initramfs-recovery.itb`，TFTP 恢复 / 布局迁移内存启动镜像）：上限 `117248 KiB`

设备层附加配置（[`devices/ax6s/config.config`](config.config)）：

- 在公共 `full` 软件包集合（HomeProxy + sing-box、WireGuard、Tailscale + `luci-app-tailscale-community`、FRPC、DDNS Cloudflare、SQM、Argon 等）基础上，额外启用 `smartdns` / `luci-app-smartdns`（含中文翻译）与 `CONFIG_TARGET_ROOTFS_INITRAMFS=y`。

迁移、第三方 U-Boot 兼容性、升级与 TFTP 恢复说明见：[`devices/ax6s/docs/MIGRATION-AND-RECOVERY.md`](docs/MIGRATION-AND-RECOVERY.md)。

## 构建方式

### 1. 本地校验与构建（`immortalwrt-25.12` / `full`）

因 `status: planned`，执行通用构建驱动时必须显式传入 `--allow-planned`：

```sh
bash common/scripts/build-firmware.sh --source immortalwrt-25.12 --device ax6s --variant full --allow-planned --check-only
bash common/scripts/build-firmware.sh --source immortalwrt-25.12 --device ax6s --variant full --allow-planned --source-dir <source-dir> --feed-dir <feed-dir> --artifact-dir <artifact-dir>
```

### 2. GitHub Actions

可通过 `Build Matrix`（`.github/workflows/build-matrix.yml`）选择以下参数触发构建：

- `device`: `ax6s`
- `source`: `immortalwrt-25.12`
- `variant`: `full`
- `allow_planned`: `true`
