# FLASH — 刷写边界与前置条件

> **本文件不包含任何写入闪存的命令。** 刷写是**不可逆**操作，必须由持有
> 硬件的人单独、明确授权后执行。本仓库的任何脚本、任何工作流都**不会**
> 写入闪存设备。

## 1. 三类产物

| 产物 | 是什么 | 不是什么 |
| --- | --- | --- |
| `factory.bin` | 分区的原始镜像（UBI 或带引导器的组合镜像） | 不是启动链镜像 |
| `sysupgrade.bin` / `.itb` | 带元数据的升级包，供 LuCI 升级页或 `sysupgrade` 使用 | 不是启动链镜像，不能当工厂镜像刷 |
| BL2 / FIP | 启动链镜像 | 不是系统固件，不能用系统升级包替代 |

**刷错类别会变砖。** 任何时候都要先确认目标分区的真实映射。

## 2. 刷写前必须完成

1. **确认硬件**：厂商、完整型号、硬件 revision、闪存容量与型号。
   AX6S 与 TR3000 是 128 MiB 级，NX30 Pro 的布局随启动链版本变化。
2. **确认当前布局**：读出设备当前的分区表（`cat /proc/mtd`、`ubinfo -a`、
   启动日志），与目标固件的分区合同逐项比对。
3. **完整备份**：整片闪存与关键分区（`bl2`、`u-boot-env`、`Factory`、
   `fip`、`ubi`）的**只读**备份，并校验哈希。
   - `Factory` 里通常有 MAC 与校准数据，丢失后无线可能失配。
   - NX30 Pro 切换到 112 MiB 布局会占用 `pdt_data`、`pdt_data_1`、
     `exp`、`plugin`，**必须**先有整片备份，且该切换不能只靠 112M 布局回退。
4. **准备独立的恢复路径**：一条不依赖候选启动链与候选固件的恢复方式
   （原厂 U-Boot + 原厂固件，或已验证的 TFTP/UART 流程）。
5. **核对哈希**：产物文件与 `SHA256SUMS` 一一对应。

## 3. 各设备的前置条件

### 3.1 NX30 Pro（112 MiB NMBM）

| 项 | 要求 |
| --- | --- |
| 分区合同 | `devices/nx30pro/device.yml` → `partition_contract`（NMBM 逻辑地址） |
| 启动链 | `devices/nx30pro/uboot/uboot-source-lock.json`，布局 `immortalwrt-112m` |
| 固件 | 候选固件（`status: candidate`），**未在真机验证** |
| 额外 | 部署前准备好 `/etc/nx30pro/wan-mac`；112M 布局没有 `pdt_data_1` |

详见 [`devices/nx30pro/docs/FLASH.md`](devices/nx30pro/docs/FLASH.md) 与
[`devices/nx30pro/docs/RECOVERY.md`](devices/nx30pro/docs/RECOVERY.md)。

### 3.2 TR3000

Lite 与 Full 已在真机验证。启动链是 DHCP U-Boot 多布局版本，
刷写对象与步骤见
[`devices/tr3000/uboot/README.md`](devices/tr3000/uboot/README.md) 与
[`devices/tr3000/uboot/flashing-record.md`](devices/tr3000/uboot/flashing-record.md)。

**禁止**把 256 MiB 的固件或启动链刷进 128 MiB 的设备。

### 3.3 AX6S / WR30U

两者都**未验证**。AX6S 使用设备自带的 `ubi-loader`，系统升级包与工厂镜像
的角色不同；WR30U 的 112 MiB 布局尚未在真机评估。

## 4. 恢复

恢复流程按场景区分，见 [`RECOVERY.md`](RECOVERY.md)。要点：

- 有独立恢复路径（UART / TFTP / 原厂 U-Boot）时，恢复不依赖候选产物。
- 没有独立恢复路径时，**不要**开始刷写。
- 网页恢复只在有 UART 或 TFTP 兜底时才可使用。

## 5. 本仓库的边界

| 规则 | 落实方式 |
| --- | --- |
| 不自动刷写 | 工作流只构建与上传产物；没有任何 `nandwrite`、`flash_erase`、`dd of=/dev/mtd*` |
| 不无人值守刷写 | TR3000 文档明确要求本地有线连接下人工执行 |
| 不提交敏感数据 | 备份、MAC、校准数据留在本地，不进入 Git，也不进入公开 artifact |
| 编译成功 ≠ 真机可用 | 报告区分“编译通过”“静态布局匹配”“真机验证通过”三种状态 |
