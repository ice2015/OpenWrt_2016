# 新增设备指南（V2）

新增设备不需要修改核心脚本。示例使用稳定 ID `new-router`；ID 只使用小写
字母、数字和连字符，创建后不要因显示名称变化而重命名。

V2 的设备描述文件是 `devices/<id>/device.yml`，规范见
[`device-profile-spec.md`](device-profile-spec.md)。本指南只讲流程。

## 1. 核实上游信息

在**指定的源码 revision** 中核实，不是在“最新版”里：

- 厂商、完整型号和硬件 revision；
- `target`、`subtarget` 和 `profile`；
- 启动方式、闪存布局、分区表与升级镜像限制；
- 实际产物文件名模式与镜像大小上限；
- 该内核系列上可用与不可用的软件包。

不能确认的字段填写精确字符串 `UNRESOLVED`。不要复制相似型号的 profile
作为猜测值。

## 2. 选择源码版本

在 `sources/` 中登记该设备使用的源码版本：

```yaml
id: new-router-24.10
display_name: New Router (ImmortalWrt 24.10)
distribution: immortalwrt
status: pinned
repository: https://github.com/immortalwrt/immortalwrt.git
branch: openwrt-24.10
revision: <40 位 commit>
kernel: "6.6"
feeds:
  packages:
    repository: https://github.com/immortalwrt/packages.git
    branch: openwrt-24.10
    revision: <40 位 commit>
```

如果设备使用设备专用 fork，把事实放进设备源码锁，用 `lock:` 指向它，
不要在两处各写一份 revision。

## 3. 创建设备描述

```text
devices/new-router/
├── device.yml
├── config.config
├── files/
├── patches/
├── build/
├── uboot/
└── docs/
```

最小描述：

```yaml
schema_version: 1
id: new-router
display_name: New Router
soc: MT7981
status: planned
target: mediatek
subtarget: filogic
profile: new_router_v1
source: new-router-24.10
layers:
  config_layers:
    - devices/new-router/config.config
variants:
  - id: full
    display_name: Full
    package_set: full
    status: planned
uboot:
  mode: external
partition_contract:
  address_space: physical
  unit: bytes
  complete: true
  partitions:
    - label: firmware
      offset: 0
      size: 134217728
image:
  image_size_kib: 131072
  roles:
    - id: sysupgrade
      suffix: ".bin"
      purpose: The sysupgrade image of the device.
build:
  driver: generic
  ready: false
  blocked_reason: The flash layout of this device is not verified yet.
artifact_patterns:
  - bin/targets/mediatek/filogic/*new_router_v1*sysupgrade*
docs:
  - docs/adding-a-device.md
```

要点：

- `status: planned` 表示未在真机验证；`build.ready: false` 表示**现在还不能
  构建**，两者含义不同。
- 分区合同必须来自设备自己的来源（设备树或启动链的 mtdparts），不能抄另一台设备。
- `uboot.mode: external` 表示设备使用自带启动链，本仓库不编译它。

## 4. 添加设备层

按实际需要创建，不要创建空目录或占位补丁：

```text
devices/new-router/config.config     # 原生 Kconfig 片段
devices/new-router/files/             # rootfs 覆盖（不含秘密）
devices/new-router/patches/           # 设备补丁，说明适用 commit
devices/new-router/build/             # 设备专属构建实现（可选）
```

软件包集合从 `configs/common/packages/` 选择：`base`、`lite`、`full`，
或者 `custom`（设备自己定义软件包表）。容器、ZRAM、Cloudflare Tunnel、
OpenClash/PassWall2 属于**可选模块**，默认不启用。

## 5. 校验

```sh
bash scripts/validate.sh
python3 tools/source_catalog.py validate
python3 tools/device_catalog.py validate
bash scripts/list-targets.sh
python3 -m unittest discover -s tests -v
```

`bash scripts/list-targets.sh` 中应出现新的“来源 / 设备”组合，
状态为 `unresolved` 或 `ready`。

## 6. 检查构建就绪状态

```sh
python3 tools/manifest.py resolve \
  --distribution new-router-24.10 \
  --device new-router \
  --require-build-ready
```

状态码 `3` 表示仍有必填构建值未确认，并打印原因。只有返回 `0` 之后才可以
触发真实构建。

## 7. 试构建（候选）

```sh
bash scripts/build-firmware.sh \
  --device new-router --source new-router-24.10 --variant full \
  --allow-planned \
  --source-dir work/new-router-source \
  --feed-dir work/new-router-feeds \
  --artifact-dir output/new-router
```

`--allow-planned` 只表示“这不是已验证设备，产物只是候选”，
不代表可以发布为稳定版。构建过程会执行：

- 最终 `.config` 与软件包片段的比对；
- 唯一 profile 的检查；
- 产物角色、大小与 SHA256 的检查。

## 8. 提交与 CI

Pull Request 会运行只读结构校验，不使用 Secrets、不编译固件。合并前确认
改动只影响目标设备；修改公共层时要列出对所有既有目标的影响。

设备在真实硬件上验证通过之后，才把 `status` 改为 `verified`，
并把证据写进 `TEST-REPORT.md`。
