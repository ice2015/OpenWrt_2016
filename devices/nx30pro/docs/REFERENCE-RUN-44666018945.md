# 已有真机可用参考：parkes-mimir run 44666018945

记录日期：2026-12-08。

## 用户提供的真机证据

用户明确反馈：https://github.com/parkes-mimir/nx30pro-112m-build/actions/runs/44666018945 的固件已刷入使用本项目 U-Boot 的设备，运行正常。

记录为 **用户报告的实际刷写/运行通过**，不是 Agent 执行的真机测试，也不扩展为 Base/Full 新固件已验证。用户随后明确确认刷入的是 **sysupgrade 镜像**，对应本 run 唯一 sysupgrade 文件 `immortalwrt-mediatek-filogic-h3c_magic-nx30-pro-112m-squashfs-sysupgrade.bin`。尚未确认具体入口是 Linux CLI、LuCI 还是 U-Boot 网页，也未提供设备当前启动链回读哈希、启动日志与逐项测试表，因此不将 factory/initramfs、所有恢复方法和硬件功能都标成已测。

这条证据说明：现有项目 U-Boot 与该官方 24.10 / 112M 路线已有正向真机配对案例；不能继续笼统描述为“所有官方 24.10 配对均无真机证据”。后续适配应以它作为优先比较基线，而不是要求重新开发启动链。

## 本次独立核查的远程事实

通过 gh API 核查：

| 项 | 值 |
|---|---|
| Run | 44666018945 |
| 结论 | success |
| 时间 | 2026-11-20T03:11:31Z |
| 构建工程分支 | main |
| 构建工程 commit | 2844c2df50f311b297834b0ca7fa4708cb3fe018 |
| 工作流 | Build ImmortalWrt 24.10 112M (NX30 Pro) |
| Artifact | immortalwrt-h3c_magic-nx30-pro-112m，ID 14609017016 |

已下载该 artifact 到当前 Worktree 被忽略的诊断目录，复算三个镜像 SHA256 并逐项对照 artifact 自带 sha256sums，全部一致。用户确认实际使用的是下表 sysupgrade 角色；其下载产物 SHA256 已独立核实，但并未从设备回读验证刷入字节。

| 文件角色（共同前缀 immortalwrt-mediatek-filogic-h3c_magic-nx30-pro-112m） | 大小 bytes | SHA256 |
|---|---:|---|
| -squashfs-factory.bin | 34603008 | 9d5896183ddd7539735a82e616a0f3cf0de595ed092e9ec79dffc934a123b5f9 |
| -initramfs-kernel.bin | 28540680 | 93585c33a2e32bcced3c0180badcd31bd27dadb915a101e535969e9a522ed8ba |
| -squashfs-sysupgrade.bin | 32492389 | e1ddefc96580131eafb83babbab854f66abd9e574c14778bfe610cefd4446f71 |

仅头部初查：factory 为 `UBI#`，initramfs 为 FDT/FIT magic `d00dfeed`，sysupgrade 以 `sysu` 开头。此处不是完整结构和可刷写性验证。

## 产物实际版本与来源边界

从 profiles.json 读取：

- target：mediatek/filogic；arch_packages：aarch64_cortex-a53。
- version_number：24.10-SNAPSHOT；version_code：r0-af0775a。
- Linux：6.6.159。

从 manifest 读取：base-files `1~af0775a`、kernel `6.6.159~9f422001c382fee03acdce013c216d7b-r1`，有 mt7915e/mt7981 开源无线包、mt7981-wo-firmware，以及 luci-app-nikki `1.26.2-r1`。

构建工程 commit 不是固件源码 commit。该版本工作流通过 `git clone --depth 1 -b openwrt-24.10` 获取浮动分支；profiles.json 只给出源码短标识 af0775a，不足以当作完整可复现源码锁。gh run --log 本次返回空输出，artifact 不含 config.buildinfo/version.buildinfo/feeds.buildinfo，尚不能锁定其完整固件与 feeds SHA。

本项目的官方源码锁为 `2e13223aaa378a2cfcd01b9739aef6fa3cc645e1`，不能把此参考的 af0775a 短标识当成相同源码。本项目 Full 使用 HomeProxy/sing-box+udp2raw，不使用该参考的 Nikki，因此仍需重新构建与验证。

## 对实施计划的影响

1. 现有 U-Boot 保持不变，参考该成功案例的 LZMA FIT、UBI 卷、DTS/MTD/NMBM 参数与 MAC 处理，而非盲目复制最新 HEAD。
2. 后续研究需补取构建工程 `2844c2df...` 的 DTS/profile/script 版本，与此前研究的较新 `1d16b891...` 区分；不能把最新参考仓库状态说成用户已测试的版本。
3. 用户报告的正常运行与独立下载/校验是两类证据；新 Base/Full、sysupgrade 往返、恢复入口、72 小时稳定性仍分别验证。
4. 原厂 YAFFS/NMBM 迁移风险对其他设备和首次迁移路径仍存在；该设备已有可用案例不授权擦除或再次刷写。
