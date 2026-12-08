# NX30 Pro 官方 24.10 / 112M 来源研究

日期：2026-12-08。仅源码及历史产物调查，不代表已编译新固件或真机通过。

## 用户已验证的参考构建

用户补充 run [44666018945](https://github.com/parkes-mimir/nx30pro-112m-build/actions/runs/44666018945) 已在项目 U-Boot 下正常运行。本次已独立下载、校验其产物，详细身份、哈希与证据边界见 `REFERENCE-RUN-44666018945.md`。其构建工程 commit 为 `2844c2df50f311b297834b0ca7fa4708cb3fe018`，与下述调查时的最新参考 HEAD 不同，后续适配优先对照用户实际运行版本，不能把最新 HEAD 当作已验证版本。

## 固定输入

| 用途 | 仓库 | 已核实引用 |
|---|---|---|
| 官方固件 | https://github.com/immortalwrt/immortalwrt | 复用仓库锁 `2e13223aaa378a2cfcd01b9739aef6fa3cc645e1` |
| 112M 参考 | https://github.com/parkes-mimir/nx30pro-112m-build | 实际克隆 HEAD `1d16b891f0023a2340b189c5257ca80c7ecde70d` |
| 现有启动链 | https://github.com/Yuzhii0718/bl-mt798x-dhcpd | 构建锁 `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`，不升级 |

只读查询官方 24.10 分支当前 HEAD 为 `24a662bd8309844ccf51aba419de4978f4de3876`，启动链仓库 HEAD 为 `0a34c7a9a828f1335c90e0fcfe920cd485e647f9`。它们不替换既有构建输入。feeds 新锁与核查结果见 `FEEDS-UPGRADE.md`；包配方目录见 `PACKAGES-24.10-INVENTORY.md` 和 `LUCI-24.10-INVENTORY.md`。

## 官方树已读取的文件

以下路径均直接读取自锁定官方 commit，不从参考项目猜字段：

- `target/linux/mediatek/Makefile`。
- `target/linux/mediatek/image/filogic.mk`：`Device/h3c_magic-nx30-pro-nmbm` 为现有 NMBM profile，IMAGE_SIZE 65536k，page 2048、block 128k、UBINIZE_OPTS `-E 5`，KERNEL_IN_UBI=1。
- `target/linux/mediatek/dts/mt7981b-h3c-magic-nx30-pro.dts` 和 `mt7981b-h3c-magic-nx30-pro-nmbm.dts`。
- `target/linux/mediatek/filogic/base-files/etc/board.d/02_network`。
- `target/linux/mediatek/filogic/base-files/lib/upgrade/platform.sh`。

现有 NMBM profile 采用 `append-ubi | check-size` 的 factory、`sysupgrade-tar | append-metadata` 的 sysupgrade，内核为带 DTB 的 LZMA FIT，initramfs FIT 带 initrd。不得与同名无 NMBM profile 的 sysupgrade.itb、外置 rootfs FIT、UBOOTENV_IN_UBI 或启动链产物规则混用。

官方无线包为 `kmod-mt7915e kmod-mt7981-firmware mt7981-wo-firmware`。02_network 的现有 NX30 分支配置 `lan1 lan2 lan3` 与 WAN `eth1`；WAN MAC 来自 `mtd_get_mac_ascii pdt_data_1 ethaddr`，LAN 从 WAN 派生。扩大 UBI 会删除 pdt_data_1，所以必须增加本设备只读 MAC 来源和输入有效性检查，不能直接复制后声称保留了 MAC。

## parkes-mimir 的可复用与不可照搬部分

读取其 `scripts/apply-112m.sh`、`device/h3c_magic-nx30-pro-112m.mk`、`dts/mt7981b-h3c-magic-nx30-pro-112m.dts`、README。

可复用设计：从官方 NMBM DTS 派生，UBI 覆盖为 `<0x580000 0x7000000>`，删除 pdt_data、pdt_data_1、exp、plugin；保持前四个关键分区；沿用 mt76 和内核 UBI 卷、LZMA FIT，IMAGE_SIZE 114688k。

不能照搬：

1. DTS 保持旧 `h3c,magic-nx30-pro-nmbm` compatible，SUPPORTED_DEVICES 还包含旧 NMBM 和普通 NX30。仅凭该元数据不能阻止误把 112M 镜像交给 64M 布局；必须保留设备兼容检查并另证分区一致性，不扩大允许范围强行升级。
2. MAC 补丁遇到不存在的文件或模式时只 WARNING/exit 0；本项目必需条件必须 fail closed。Factory ASCII key 和网卡当前地址不等于原厂 MAC 的可靠证明，读取失败时不能从空值派生。
3. 原脚本会附加主题、在线壁纸与其自身服务配置；不执行整份脚本，不复制这些非设备适配内容。
4. README 的 UBI 擦除/Flash editor 操作不是本任务授权，且当前受限 U-Boot 禁用了该编辑器；不采用。
5. README 把 factory.bin 作为可直接 dumpimage 的 FIT 并不符合其 append-ubi 规则。应先验证 UBI、提取 kernel 卷，再验证 FIT/DTB。
6. README 中硬件 MAC 和分区剩余空间是参考作者环境信息，不写入本项目配置，不当作本机实测。

本项目拟使用独立 `h3c_magic-nx30-pro-112m-nmbm` profile；此处为本地新 profile 命名，不冒充已存在的官方目标。须同时接入新 board-id 的 network/upgrade 分支并验证 stock profile 不变。

## 风险来源

- https://github.com/hanwckf/immortalwrt-mt798x/issues/112 ：issue 本身请求 112M 支持；作者评论 https://github.com/hanwckf/immortalwrt-mt798x/issues/112#issuecomment-1711850559 明确警告原厂 YAFFS 分区可能导致 NMBM 错误标记坏块。已通过 gh API 读取正文及评论，不把“能扩容”当作“原厂数据可安全迁移”。
- https://github.com/immortalwrt/immortalwrt/issues/1735 ：报告 hanwckf bl-mt798x 下官方 24.10.0 NMBM 不能启动而 23.05 正常；本次 API 查询没有评论提供修复结论。它不能证明当前 Yuzhii SP1 必然失败，也不能当成已解决。

必须分开确认：原厂 NAND/OOB/关键分区备份、现有 NMBM 映射状态、逻辑容量、ATF/6.6 启动、MAC、镜像格式。未知值保持 UNRESOLVED，禁止刷写/擦除。

## 本地验证状态

- 既有 `bash scripts/validate.sh` 与新 feeds 读取测试通过。
- 此前全量测试在 120 秒和 600 秒工具上限被中断；增大超时后曾完整通过 801 项。接入构建消费者后出现两项报告结构回归，定位并修正后，最新完整运行 `python3 -m unittest discover -s tests -v`：809 项，OK（skipped=13），耗时 1104.750 秒。全量通过不代表新固件已编译。
- 已新增独立 `h3c_magic-nx30-pro-112m-nmbm` 候选补丁，离线测试在锁定官方源文件上执行 `git apply --check` 和实际应用，检查原 64M profile/DTS 不变、新 board-id/MAC 路径和 shell 语法；三个测试先红后绿。补丁位于 `patches/24.10/`，尚未切换当前设备接线。
- 设备 feeds 覆盖现已接入通用构建计划和矩阵，真实本地 Git checkout 测试验证覆盖 SHA 被消费；现有设备未 opt-in 时输入和缓存键保持原行为，U-Boot 缓存键不变。
- 已在被忽略的计划工作空间内下载并解包 Ubuntu host tools（未安装到系统）：dtc 1.7.0、ShellCheck 0.9.0。ShellCheck `-x --source-path=common/scripts common/scripts/build-firmware.sh` 通过。DTS 编译、完整源码专项审计、两版 defconfig 与新固件编译仍未执行，不能以 patch 应用成功代替这些验证。
- 已读取锁定官方源码 `include/kernel-6.6`，内核版本为 6.6.159，与用户已验证参考的内核版本一致；不能由版本号相同推断源码/包集相同。
- Base/Full 原生 Kconfig 片段及最终配置审计器已实现，包含两版 WireGuard、Full HomeProxy/sing-box/udp2raw 和 PassWall 排除。最新全量 815 tests，OK（skipped=13），1082.337 秒；服务 overlay 和设备入口尚未切换。
- 新 Full 要求：HomeProxy/sing-box、udp2raw，不加入 PassWall；默认 LAN 192.168.1.1/24，仍需最终产物审计。
