# Xiaomi Mi Router WR30U (`wr30u`)

## 当前状态

- **设备状态**：`planned`（`build.ready: true`，可编译候选，**尚未真机刷写验证**）
- **固件来源**：`immortalwrt-25.12`（`full` 变体，profile：`xiaomi_mi-router-wr30u-ubootmod`）
- **U-Boot 来源**：`Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7`（通过设备补丁与配置覆盖锁定默认布局为 `immortalwrt-112m`）

## 分区契约与已知未决项（`UNRESOLVED`）

- `devices/wr30u/device.yml` 与 `devices/wr30u/uboot/uboot-source-lock.json` 记录了 `nmbm-logical` 9 分区布局，其中 `ubi` 位于 `0x600000`（`6291456` 字节），大小为 `117440512` 字节（112 MiB），`sysupgrade.itb` 镜像上限为 `114688 KiB`。
- **兼容性提示（`UNRESOLVED`）**：`bl-mt798x-dhcpd`（`VARIANT=default`）启用 `CONFIG_ENABLE_NAND_NMBM=y`（`nmbm0`）及 `Nvram` 环境分区，而 ImmortalWrt 25.12 `xiaomi_mi-router-wr30u-ubootmod` 设备树采用无 `mediatek,nmbm` 的原始 `spi-nand0` 固定分区与 `UBOOTENV_IN_UBI=1`（且 `KF` 位于 `ubi` 之前、`BL2`/`Factory`/`FIP` 大小写不同）。两者在真实闪存坏块下的运行时兼容性在真机验证前保持 `UNRESOLVED`。

## 构建方式

### 1. 构建固件（`immortalwrt-25.12` / `full`）

```sh
bash common/scripts/build-firmware.sh --source immortalwrt-25.12 --device wr30u --variant full --allow-planned --check-only
bash common/scripts/build-firmware.sh --source immortalwrt-25.12 --device wr30u --variant full --allow-planned \
  --source-dir <source-dir> --feed-dir <feed-dir> --artifact-dir <artifact-dir>
```

### 2. 构建多布局 DHCP U-Boot

```sh
bash devices/wr30u/build/build-uboot.sh --lock devices/wr30u/uboot/uboot-source-lock.json --check-only
bash devices/wr30u/build/build-uboot.sh --lock devices/wr30u/uboot/uboot-source-lock.json \
  --source-dir <uboot-source-dir> --artifact-dir <uboot-artifact-dir>
```

- 默认布局通过 `devices/wr30u/uboot/patches/0001-wr30u-default-immortalwrt-112m-layout.patch` 与 `CONFIG_MTK_DEFAULT_MTD_LAYOUT="immortalwrt-112m"` 锁定，并禁用 `CONFIG_MTK_TELNETD`、`CONFIG_WEBUI_FAILSAFE_CONSOLE` 与 `CONFIG_WEBUI_FAILSAFE_ENV`。
- GitHub Actions 可通过 `Build Matrix` 选择 `device=wr30u`、`source=immortalwrt-25.12`、`variant=full`、`allow_planned=true` 与 `target=firmware-and-uboot` 触发构建。
