# 设备配置规范（device.yml）

> 2026-12-01。本文件是 `devices/<id>/device.yml` 的规范。
> 校验器：`tools/device_catalog.py`；命令：`python3 tools/device_catalog.py validate`。

## 1. 位置与原则

- 一个设备一个描述文件：`devices/<id>/device.yml`。
- 描述文件是该设备的**唯一**清单；`manifests/devices/<id>.json` 不再为同一设备存在。
- 描述文件描述“设备是什么、能构建什么、验证到哪一步”，
  **不**包含密码、密钥、Wi-Fi 凭据、MAC 或任何现场数据。
- 未核实的字段保持 `UNRESOLVED`，不得猜测。

## 2. 字段

### 2.1 标识与硬件

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `schema_version` | 是 | 固定为 `1` |
| `id` | 是 | 设备 ID，小写字母、数字与连字符；必须与目录名一致 |
| `display_name` | 是 | 显示名称 |
| `soc` | 否 | SoC 型号，例如 `MT7981` |
| `status` | 是 | `verified` / `candidate` / `planned`，表示**真机验证状态** |
| `target` / `subtarget` / `profile` | 是 | 原生 OpenWrt 目标；未核实写 `UNRESOLVED` |
| `source` | 是 | 设备登记的源码版本 ID，必须存在于 `sources/` |

### 2.2 层

```yaml
layers:
  config_layers: [...]
  feed_layers: [...]
  patch_layers: [...]
  overlay_layers: [...]
```

所有路径是仓库内相对路径，禁止 `..` 与绝对路径，禁止引用其他设备的目录。
每个路径必须存在，否则校验失败。

### 2.3 变体

```yaml
variants:
  - id: full
    display_name: Full
    package_set: full      # base | lite | full | custom
    status: candidate
    layers:
      config_layers: [...]
```

- `package_set` 指向 `configs/common/packages/<集合>.config`；
  `custom` 表示设备自己定义软件包表（5.4 底座等）。
- `status` 与设备的 `status` 一样表示验证状态。

### 2.4 启动链

```yaml
uboot:
  mode: built        # built | external
  lock: devices/<id>/uboot/uboot-source-lock.json
  script: devices/<id>/build/build-uboot.sh
  layouts: [immortalwrt-112m]
```

- `built`：本仓库编译启动链，必须同时提供 `lock` 与 `script`，且两者必须存在。
- `external`：设备使用自己的启动链，本仓库不编译。

启动链镜像与系统固件**不是**同一类产物，任何工作流都不得互相替代。

### 2.5 分区合同

```yaml
partition_contract:
  address_space: nmbm-logical   # nmbm-logical | physical
  unit: bytes
  complete: true
  note: ...
  partitions:
    - label: BL2
      offset: 0
      size: 1048576
```

- `address_space` 决定这些偏移的含义：NMBM 逻辑地址**不是**物理 NAND 地址。
- `complete: false` 只允许出现在 `status: planned` 的设备上，表示合同尚未完整核实。
- 校验器检查：标签唯一、偏移不重叠、大小为正、按偏移递增。
- 校验命令：

  ```sh
  bash scripts/verify-partitions.sh --device <id> --device-tree <dts>
  bash scripts/verify-partitions.sh --device <id> --table <mtdparts 文件>
  ```

### 2.6 产物

```yaml
image:
  image_size_kib: 114688
  blocksize: 128k
  pagesize: 2048
  roles:
    - id: factory
      suffix: factory.bin
      limit_kib: 114688
      rule: "append-ubi | check-size $$$$(IMAGE_SIZE)"
      purpose: ...
```

- `roles` 列出该设备会产出的镜像；`suffix` 是文件名后缀。
- `limit_kib` 可覆盖设备级上限（有些镜像比分区还大，例如带引导器的工厂镜像）。
- 校验命令：`bash scripts/verify-images.sh --device <id> --image-dir <目录>`。

### 2.7 构建

```yaml
build:
  driver: generic            # generic | device-specific
  ready: true
  blocked_reason: ...        # ready 为 false 时必填
  script: devices/<id>/build/build.sh
```

- `driver: generic` 使用 `common/scripts/build-firmware.sh`。
- `driver: device-specific` 使用设备自己的构建实现（TR3000、NX30 Pro）。
- `ready: false` 的设备被 `tools/manifest.py resolve --require-build-ready`
  以状态码 `3` 拒绝，并打印 `blocked_reason`。

### 2.8 产物模式与文档

| 字段 | 说明 |
| --- | --- |
| `artifact_patterns` | 产物在 `bin/targets/` 下的匹配模式，必填 |
| `docs` | 该设备的文档列表，每个文件必须存在 |
| `notes` | 事实说明与警告 |

## 3. 两个状态轴

| 设备 | `status` | `build.ready` | 允许编译 | 允许发布为稳定版 |
| --- | --- | --- | --- | --- |
| `verified` | 真机验证通过 | true | 是 | 是 |
| `candidate` | 已编译，未真机验证 | true | 是 | **否** |
| `planned` | 未验证 | true | 是（需 `--allow-planned`） | **否** |
| 任意 | 任意 | false | **否** | 否 |

## 4. 校验清单

新增或修改设备描述后运行：

```sh
bash scripts/validate.sh
python3 tools/device_catalog.py validate
python3 tools/manifest.py resolve --distribution <来源> --device <设备> --require-build-ready
python3 -m unittest discover -s tests -v
```

`--require-build-ready` 返回 `0` 只表示“允许开始构建”，不表示固件已经在真机
上验证过。
