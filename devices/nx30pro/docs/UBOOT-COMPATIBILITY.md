# NX30 Pro 现有 U-Boot 与官方 24.10 兼容性

调查日期：2026-12-08。结论：**已有启动链产物重新校验通过；用户确认参考 run 44666018945 的官方 24.10/112M 固件在本项目 U-Boot 下正常运行。本任务新 Base/Full 尚未真机验证。** 不修改或重新编译启动链。

新增正向证据见 [REFERENCE-RUN-44666018945.md](REFERENCE-RUN-44666018945.md)：已独立核查 run 成功、下载产物并复算三个镜像哈希；参考为 Linux 6.6.159 / 24.10-SNAPSHOT。运行正常来自用户反馈，不冒充 Agent 亲测。以下镜像矩阵的“未验证”指本任务新镜像各角色的独立验证，不否认参考固件已经有用户真机成功案例。

## 1. 现有启动链身份

- 来源：Yuzhii0718/bl-mt798x-dhcpd，commit `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`。
- SP1：`atf-20240117-bacca82a8`、`uboot-mtk-20250711`。
- U-Boot defconfig：`configs/mt7981_h3c_magic-nx30-pro_multi_layout_defconfig`；DTS：`arch/arm/dts/mt7981-h3c_magic-nx30-pro.dts`，均为上述 U-Boot 树下路径。
- 历史构建：https://github.com/ice2015/OpenWrt_2016/actions/runs/46096386417 ，本次 gh 查询结论 success，head `dc12477a7817de204eac5bf90237970f6616f352`。
- 已下载 `nx30pro-uboot-candidate-112m` 和 `nx30pro-uboot-candidate-logs`，未改动原有存档；读取 layout-source、effective-config、build-report 及日志。诊断副本位于当前 Worktree 被忽略的计划工作空间，不写其他 Worktree。

## 2. 本次二进制重新校验

| 产物 | 大小 bytes | 本次复算 SHA256 |
|---|---:|---|
| BL2 `bl2-mt7981_h3c_magic-nx30-pro_SP1_md5-d790ec64347cf25ace5ec867f0bbb113.img` | 238432 | `6498a8e73fc331dd533d9466839453cc9ef66e2464b0a179c95d7950e4e7298e` |
| FIP `fip-mt7981_h3c_magic-nx30-pro_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-b89addb7e585fe8848948a3af85512b2.bin` | 916865 | `c0ea269471d40a2431ba3dcf067123098b122dbe1000d8e1bc12f423d3b6bd43` |

两项均与已提交 build-report 相同。本次没有重编译，也没有将产物写入路由器。

## 3. 分区合同

全部为 **NMBM 逻辑地址**，不能当作物理 NAND 刷写地址。

| 分区 | offset | size |
|---|---|---|
| BL2 | 0x000000 | 0x100000 |
| u-boot-env | 0x100000 | 0x80000 |
| Factory | 0x180000 | 0x200000 |
| FIP | 0x380000 | 0x200000 |
| ubi | 0x580000 | 0x7000000 |

目标布局 `immortalwrt-112m` 与原厂备选 `default` 均在既有锁和 artifact layout-source 内。默认选择受现有设备补丁控制；本任务不改这些文件。UBI 逻辑末端为 0x7580000，真实映射可用容量未测量。

## 4. 镜像类型矩阵

| 类型 | 静态证据 | 当前可作结论 | 真机 |
|---|---|---|---|
| Factory UBI | 官方 NMBM profile append-ubi；U-Boot 有 firmware 上传字段及 UBI 支持 | 候选格式方向一致；需继续追踪底层 validate/write 及实际 kernel 卷格式 | 未验证 |
| Sysupgrade tar | 官方 profile sysupgrade-tar/metadata；用户确认参考 run 44666018945 实际刷入此类型并正常运行 | 参考 sysupgrade 镜像已有用户真机成功案例；具体刷入入口未确认，不能由此推断 U-Boot 网页可接受该 tar | 参考用户报告通过；新 Base/Full 未验证 |
| FIT 内核 | 官方 NMBM LZMA FIT；现有 U-Boot defconfig CONFIG_FIT=y | 有 FIT 格式能力，不等于已证明 6.6/ATF/内存布局匹配 | 未验证 |
| Initramfs | failsafe/modules/upgrade.c 的 initramfs 字段进入 FW_TYPE_INITRD；注释说明后续 boot_image_from_mem 区分 FIT/legacy/raw | 有内存启动入口；不是可写入 UBI 的 factory，不是完整恢复能力证明 | 未验证 |
| Recovery | 现有 WEB_FAILSAFE、DHCP/DNS 门禁与历史最终配置 | 恢复网络和上传入口存在；应按具体文件角色验证，不额外伪造 recovery 镜像 | 未验证 |

已读取锁定版本 `failsafe/modules/upgrade.c`、`board/mediatek/common/bootmenu_common.{c,h}`、board DTS/defconfig。尚未完全追踪底层 UBI write helper 和实际 boot_image_from_mem 实现，不能把上传字段存在当成写入/启动已验证。

DHCPD 是恢复网络的 DHCP 服务器；不等于自动从服务器下载固件。TFTPPUT 是上传方向能力，也不能单独证明 TFTP 下载恢复路径。

## 5. NMBM 参数与 YAFFS 风险

官方 `mt7981b-h3c-magic-nx30-pro-nmbm.dts`：`mediatek,nmbm`、bmt-max-ratio=1、bmt-max-reserved-blocks=64。

锁定 U-Boot `board/mediatek/Kconfig`：NMBM_MAX_RATIO 默认 1（N/16），NMBM_MAX_BLOCKS 默认 256。两端最大块数上限字面不同，不能直接声明一致。以假设的 128MiB/128KiB 几何估算，1024/16=64，两者上限未必产生差异；但这是计算示例，不是本机 NAND 测量或驱动算法兼容性证明。需核对实际配置、映射加载算法及设备逻辑容量；若需要适配，只允许在固件设备层分析，不改现有 U-Boot。

issue #112 的作者警告：原厂 YAFFS 区域可能使大分区方案错误标记 NMBM 坏块。扩大 DTS 分区不能消除 OOB/映射历史；必须先取得 NAND/OOB/Factory/BL2/FIP/OEM 分区备份及独立恢复能力，不执行擦除/重建映射。

## 6. ATF 与停止条件

SP1 原选择说明针对 Linux 5.4/hwrng，本身不能证明 6.6 兼容性。现已补充用户在本项目 U-Boot 下运行参考 6.6.159 固件正常的正向案例；该报告支持继续优先适配现有启动链，不应把 issue #1735 的其他启动链故障泛化为当前启动链必然不兼容。新 Base/Full 与参考源码/包集不同，仍须独立验证。

若后续底层源码/产物分析确认无法兼容新 FIT/UBI 或 NAND 映射，停止相关构建/发布路径，输出建议，不修改启动链。仅缺少真机证据时可继续源码和候选静态/编译工作，但不得放行刷写或称为可安全发布。

## 7. 尚缺证据

- 本机 NAND/OOB/几何/ECC、NMBM 映射状态和实际逻辑容量。
- 官方 6.6 在现有 SP1 上的真实启动日志、hwrng、UBI attach。
- 网页写入的具体底层校验/卷写入路径与实际新镜像配对。
- MAC/校准数据、网口/双频 Wi-Fi、升级/恢复和稳定性真机结果。

上述细项尚未获得逐项证据；参考固件整体正常运行另有用户报告，见前述记录。无刷写、擦除或其他设备操作授权由本文件产生。
