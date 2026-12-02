# WR30U 固件（ImmortalWrt 25.12）与独立 U-Boot 设计规范

> 日期：2026-12-02。状态：待用户审阅。
> 目标分支：`feature/multi-device-build-v2`。

## 1. 目标与边界

为小米 WR30U（`wr30u`，SoC `MT7981B`）接入两项可复现编译能力：

1. **系统固件编译**：基于 `sources/immortalwrt-25.12.yml`（Kernel `6.12`，commit `b1088b5661bf257b3e89f8537df906a67b8e7289`），使用 V2 通用构建框架 `common/scripts/build-firmware.sh` 编译 `xiaomi_mi-router-wr30u-ubootmod` 的 `full` 候选固件。
2. **独立 U-Boot 编译**：基于 `Yuzhii0718/bl-mt798x-dhcpd`（commit `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`）编译多布局 DHCP + Web Failsafe 启动链（BL2 + FIP），默认布局锁定为 `immortalwrt-112m`。

**明确排除**：
- 不改动 `tr3000`、`nx30pro`、`ax6s` 的配置、源码锁、补丁或构建脚本。
- 不执行任何闪存写入命令；未经真机验证前，`status` 保持 `planned`（U-Boot 锁保持 `candidate`），产物仅进入草稿/候选。

---

## 2. 共享的 112 MiB NMBM 分区合同

上游核实结果显示，固件设备树与 U-Boot 多布局设备树字节级对齐：

- **U-Boot 源**：`Yuzhii0718/bl-mt798x-dhcpd@e4cf4dc7` → `uboot-mtk-20250711/arch/arm/dts/mt7981-xiaomi-wr30u.dts` 中 `layout@1`（`label = "immortalwrt-112m"`）：
  `nmbm0:1024k(bl2),256k(Nvram),256k(Bdata),2048k(factory),2048k(fip),256k(crash),256k(crash_log),112m(ubi),256k(KF)`
- **固件 DTS**：`immortalwrt/immortalwrt@b1088b56` → `target/linux/mediatek/dts/mt7981b-xiaomi-mi-router-wr30u-ubootmod.dts` 中 `partition@600000`（`label = "ubi"`, `reg = <0x600000 0x7000000>`）。

完整 `nmbm-logical` 分区表（单位：字节）：

| 顺序 | 分区标签 | 偏移（offset） | 大小（size） | 说明 |
| --- | --- | ---: | ---: | --- |
| 0 | `bl2` | 0 | 1048576 | 1024 KiB，BL2 |
| 1 | `Nvram` | 1048576 | 262144 | 256 KiB，U-Boot 环境（`CONFIG_ENV_MTD_NAME="Nvram"`） |
| 2 | `Bdata` | 1310720 | 262144 | 256 KiB，原厂数据 |
| 3 | `factory` | 1572864 | 2097152 | 2048 KiB，MAC 与无线校准 |
| 4 | `fip` | 3670016 | 2097152 | 2048 KiB，FIP（BL31 + U-Boot） |
| 5 | `crash` | 5767168 | 262144 | 256 KiB |
| 6 | `crash_log` | 6029312 | 262144 | 256 KiB |
| 7 | `ubi` | 6291456 | 117440512 | `0x600000` 起，`0x7000000`（112 MiB） |
| 8 | `KF` | 123731968 | 262144 | 256 KiB |

**安全注意**：
- U-Boot 源码锁同时记录 `layout@0`（`default` 原厂双系统布局：`34816k(ubi_kernel),79872k(ubi)`）作为回退保留布局，但强制要求**默认构建布局为 `immortalwrt-112m`**，不得将原厂布局设为默认。
- 切换至 `immortalwrt-112m` 会合并原厂 `ubi_kernel` + `ubi` 空间，刷写前必须完成整片闪存及 `factory` 分区的只读备份。

---

## 3. 固件侧设计（V2 通用驱动）

1. **`devices/wr30u/device.yml`**：
   - `status: planned`（未真机验证），`build.driver: generic`，`build.ready: true`（解除门禁，构建候选仍需 `--allow-planned`）。
   - `source: immortalwrt-25.12`（Kernel `6.12`）。
   - `target: mediatek`、`subtarget: filogic`、`profile: xiaomi_mi-router-wr30u-ubootmod`。
   - `variants`：`id: full`，`package_set: full`，`status: planned`。通用驱动将按顺序合并：`configs/common/packages/full.config` → `configs/common/packages/sources/immortalwrt-25.12.config` → 公共/发行版层 → `devices/wr30u/config.config`。
   - `partition_contract`：写入第 2 节的完整 9 分区合同（`address_space: nmbm-logical`，`complete: true`）。
   - `image`：`image_size_kib: 114688`，`blocksize: 128k`，`pagesize: 2048`，`roles` 声明 `id: sysupgrade`、`suffix: "sysupgrade.itb"`（精确匹配 `*-xiaomi_mi-router-wr30u-ubootmod-squashfs-sysupgrade.itb`，避免误匹配 `initramfs-recovery.itb`）。
   - `uboot`：`mode: built`、`lock: devices/wr30u/uboot/uboot-source-lock.json`、`script: devices/wr30u/build/build-uboot.sh`、`layouts: [immortalwrt-112m]`。
2. **`devices/wr30u/config.config`**：
   - 保持轻量设备层，仅声明通用包集合未包含且该机型需要的配置（若无特殊覆盖则保留说明注释，目标选择由通用驱动根据 `device.yml` 自动生成）。
3. **镜像拷贝隔离处理**：
   - 上游 `filogic.mk` 对 `xiaomi_mi-router-wr30u-ubootmod` 还会产出 `preloader.bin`、`bl31-uboot.fip`、`initramfs-recovery.itb` 与 `initramfs-factory.ubi`。`verify-images.sh` 以 `suffix: "sysupgrade.itb"` 校验系统升级包角色与 `114688 KiB` 上限，确保不会被误判。

---

## 4. 独立 U-Boot 侧设计

1. **`devices/wr30u/uboot/uboot-source-lock.json`**：
   - 锁定 `https://github.com/Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`。
   - `board`: `name: "xiaomi_wr30u"`、`soc: "mt7981"`、`atf_tree: "atf-20240117-bacca82a8"`、`uboot_tree: "uboot-mtk-20250711"`、`defconfig: "configs/mt7981_xiaomi_wr30u_defconfig"`、`multi_layout_defconfig: "configs/mt7981_xiaomi_wr30u_multi_layout_defconfig"`、`dts: "arch/arm/dts/mt7981-xiaomi-wr30u.dts"`。
   - `build_env`: `SOC=mt7981`、`BOARD=xiaomi_wr30u`、`VERSION=SP1`、`MULTI_LAYOUT=1`、`FIXED_MTDPARTS=1`、`FSTHEME=bootstrap`、`SILENT=Y`、`TELNETD=0`。
   - `layouts`：记录第 2 节的 `default` 与 `immortalwrt-112m`，要求 `default_label: "immortalwrt-112m"`。
   - `artifacts`：`bl2` 匹配 `bl2-mt7981_xiaomi_wr30u_SP1_md5-*.img`，`fip` 匹配 `fip-mt7981_xiaomi_wr30u_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-*.bin`。
2. **构建脚本 `devices/wr30u/build/build-uboot.sh` 与门禁**：
   - 复用或抽象与 `devices/nx30pro/build/` 一致的锁门禁与布局校验逻辑（检查 commit、检查 `mt7981-xiaomi-wr30u.dts` 中的 `/mtd-layout` 节点、`MULTI_LAYOUT=1` 启用、`CONFIG_MTK_WEB_FAILSAFE=y` 与 `CONFIG_ENV_MTD_NAME="Nvram"`、禁止超频/危险特性、校验输出 BL2/FIP 头部与分区大小上限）。
   - 支持 `--lock FILE --source-dir DIR --artifact-dir DIR [--check-only]`，生成 `images/`、`SHA256SUMS`、`build-report.json` 与 `logs/`。
3. **CI 工作流集成**：
   - 更新 `.github/workflows/build-matrix.yml` 的 `Build the boot loader` 步骤，增加 `wr30u` 分支：从 `devices/wr30u/uboot/uboot-source-lock.json` 读取仓库与 commit，克隆后调用 `devices/wr30u/build/build-uboot.sh`。

---

## 5. 测试与验证计划

1. **目录与矩阵测试**：
   - `bash scripts/validate.sh` 通过（5 个源码版本、4 个设备描述、`build.ready: true`）。
   - `common/scripts/matrix.py --device wr30u --source immortalwrt-25.12 --variant full --target firmware-and-uboot --allow-planned` 生成两个 Job（`firmware` 使用 `generic` 驱动，`uboot` 使用 `devices/wr30u/build/build-uboot.sh`）。
   - 更新 `tests/manifest/test_manifest.py`、`tests/structure/test_v2_catalogs.py`、`tests/scripts/test_v2_framework.py` 中原断言 `wr30u` 被阻止的用例，新增 WR30U 分区合同与 U-Boot 门禁契约测试。
2. **工作流契约测试**：
   - 更新 `tests/workflows/test_workflows.py`，验证 `build-matrix.yml` 正确调用 `devices/wr30u/build/build-uboot.sh --lock devices/wr30u/uboot/uboot-source-lock.json`。
3. **全量回归**：
   - 运行 `python3 -m unittest discover -s tests -v` 全量通过。
