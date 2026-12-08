# NX30 Pro 官方 24.10 配置探针

当前阶段只允许配置探针，不编译固件、不重新编译 U-Boot、不刷机。

## 当前入口与安全边界

复用已登记的 `.github/workflows/build-nx30pro.yml`：手动输入 `probe_defconfig=true`，会运行官方 24.10 的 Base/Full 两个独立配置探针，旧固件 build job 被条件跳过。工作流默认 false 仍属于旧固件构建入口，本次不要以默认值触发。

新候选显式使用 `devices/nx30pro/firmware-24.10.yml` 和 `firmware-24.10-lock.json`；原 device.yml 和旧锁暂不切换，保留历史来源。候选设置 `probe_only: true`，未传 `--probe-defconfig` 时通用构建器在下载前拒绝运行，不可用它绕过新固件尚缺的镜像验证阶段。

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

## 探针通过后仍需完成

合并实际配置证据、补全源码与 NMBM 一致性和镜像结构门禁、正式切换设备入口、支持 Base/Full 编译及两版同源比对，再运行完整候选固件构建。新 Base/Full 的真机验证仍需单独记录；不改现有 U-Boot。
