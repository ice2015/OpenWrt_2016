# Xiaomi Mi Router WR30U (`wr30u`)

## 当前状态

- **设备状态**：`planned`（`build.ready: true`，可编译候选，**尚未真机刷写验证**）
- **固件来源**：`immortalwrt-25.12`（`full` 变体，profile：`xiaomi_mi-router-wr30u-ubootmod`）
- **U-Boot 来源**：`Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc7`（默认布局：`immortalwrt-112m`）

## 分区契约（`nmbm-logical`）

`devices/wr30u/device.yml` 定义了 9 分区 NMBM 布局，其中 `ubi` 位于 `0x600000`（`6291456` 字节），大小为 `117440512` 字节（112 MiB），`sysupgrade.itb` 镜像上限为 `114688 KiB`。

## 构建方式

### 1. 构建固件（`immortalwrt-25.12` / `full`）

```sh
bash common/scripts/build-firmware.sh --distribution immortalwrt-25.12 --device wr30u --variant full --check-only
bash common/scripts/build-firmware.sh --distribution immortalwrt-25.12 --device wr30u --variant full
```

### 2. 构建多布局 DHCP U-Boot

```sh
bash devices/wr30u/build/build-uboot.sh --check-only
bash devices/wr30u/build/build-uboot.sh --layout immortalwrt-112m
```

- 默认启用 `immortalwrt-112m` 布局（与 `xiaomi_mi-router-wr30u-ubootmod` 对齐）。
- GitHub Actions 可通过 `Build Matrix` 选择 `device=wr30u`、`distribution=immortalwrt-25.12`、`variant=full` 触发固件与 U-Boot 构建。
