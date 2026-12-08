# NX30 Pro 官方 24.10 配置探针

配置探针已通过，现已接通带镜像结构门禁的完整候选构建；不重新编译 U-Boot、不刷机。

## 当前入口与安全边界

复用已登记的 `.github/workflows/build-nx30pro.yml`：`probe_defconfig=true` 运行官方 Base/Full 配置探针；`official_24_10=true` 且 `probe_defconfig=false` 运行官方 Base/Full 完整候选编译。两种官方模式均跳过旧固件 build job，不调用启动链工作流。两个参数都为 false 仍属于旧入口，不要以默认值触发本次官方构建。

新候选显式使用 `devices/nx30pro/firmware-24.10.yml` 和 `firmware-24.10-lock.json`；原 device.yml 和旧锁暂不切换，保留历史来源。候选现已解除 probe-only 限制；最终配置审计仍必须通过，完整构建还必须通过专属镜像门禁才生成成功候选报告。

## 探针过程

1. 读取官方来源锁和设备 feeds 覆盖，校验来源/内核与 catalog 相同。
2. 按完整 SHA 获取官方源码和四个 feeds，逐项核对 checkout HEAD。
3. 应用独立 112M 补丁，保留原 64M profile。
4. 先 feeds update/install，再合并 Base 或 Base+Full，写入目标选择并运行真实 make defconfig。
5. 验证最终选中目标及新包合同，WireGuard 三项必须在两版保持 built-in，Full 还须包含 HomeProxy/sing-box/udp2raw；PassWall 必须排除。
6. 复制本设备首启默认 overlay，保存最终配置与真实解析输入后退出。不会执行 make download 或 make 编译。

失败日志无论结果均上传。artifact：`nx30pro-24.10-base-defconfig-probe` 和 `nx30pro-24.10-full-defconfig-probe`。产物中 `probe/report.json` 的 config-only-not-built 不得当作固件构建成功；依赖不满足时必须根据 final.config 与审计日志分析，不能静默删包。

本地仅查看解析计划：

```sh
bash common/scripts/build-firmware.sh \
  --device nx30pro --descriptor devices/nx30pro/firmware-24.10.yml \
  --source immortalwrt-24.10 --variant full --probe-defconfig --check-only
```

## 已有本地证据

- 最新全量测试：821 项，OK（skipped=13），1086.411 秒；仓库校验通过。
- ShellCheck 0.9.0 与 Actionlint 1.7.7 检查修改的构建脚本和工作流通过。
- 独立 cpp/dtc 编译和反编译分区核对通过，详见 `DTB-VALIDATION.json`；四个警告的类别/数量与官方原 64M DTS 相同。这不是完整内核或固件编译。
- 首启服务默认脚本已通过离线重入/失败重试测试，实际镜像行为尚待验证。

## 已执行的 Actions 探针

- 独立分支：`probe/nx30pro-24.10-base-full-d22a360`，未覆盖原远程分支。
- 最新成功 run：[48025106061](https://github.com/ice2015/OpenWrt_2016/actions/runs/48025106061)，构建工程 commit `aa17f45940bef05738ae661fa34c24a16193f95f`。
- Base/Full 均成功，旧 build job 被跳过，没有下载编译阶段、固件镜像或 U-Boot 构建。
- 已下载两份 artifact，重新解析有效的 probe/report.json，审计最终 .config：两版 WireGuard 三项为 =y，Full HomeProxy/sing-box/udp2raw 为 =y，PassWall 未启用，必需/排除项审计错误数均为 0，源码和 feeds 输入相同。
- 配置哈希和来源证据保存于 `CONFIG-PROBE-EVIDENCE.json`，不把配置通过当成包编译或真机通过。
- 首次 run `48017925037` 因测试依赖本地忽略的旧配置文件而在预检失败；已用入库的真实配置摘录修复，并修复 clean checkout 缺少 .superpowers 目录的测试依赖。
- 第二次 run `48021334331` 配置检查通过，但下载后发现摘要 JSON 转义有误。已增加实际 shell 产物回归测试并修复、多 overlay 分隔同时修复，最新 run 的 JSON 已重新解析验证。
- 最新全量本地测试 823 项，OK（skipped=13），1110.692 秒；仓库校验和 ShellCheck 通过。

## 完整候选构建与镜像门禁

已新增官方 Base/Full 独立编译任务、隔离构建目录及共享下载缓存，不发布 Release。失败时也上传完整日志。镜像检查包含：UBI 尺寸/128KiB 擦除块/2KiB 页/EC 与 VID CRC、kernel/rootfs 卷连续性、与 sysupgrade tar 载荷一致性、FIT 选中内核及 DTB 的哈希、编译后 DTB 的五分区及只读标记/NMBM 属性、fwtool 元数据仅允许新独立 board-id，initramfs FIT 单独验证，并拒绝混入 bootloader。保存最终配置、buildinfo、manifest、source.lock、镜像校验和及审计报告。

新的完整入口本地已通过 828 项测试（skipped=13）、仓库校验、Actionlint 和 ShellCheck。UBI 解析与 kernel 卷提取另用用户已验证参考的实际产物做了只读检查。尚不能把这些结果当作新镜像编译成功。

后续需根据实际编译日志修复、下载核对 Base/Full 产物并进行同源比对；再正式提升设备目录当前入口。新 Base/Full 的真机验证仍需单独记录；不改现有 U-Boot。
