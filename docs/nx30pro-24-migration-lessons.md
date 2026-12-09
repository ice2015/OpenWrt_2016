# NX30 Pro 官方 24.10 迁移中的已确认问题

来源：官方 ImmortalWrt 24.10 / 112M / Base+Full 迁移任务（2026-12）。每条包含症状、已确认根因、修复与验证方式；Skill 只保留一行索引。

## 1. 镜像校验：SquashFS 容器填充不等于内容差异

- **症状**：`make` 编译与 checksum 阶段全部成功，自建镜像门禁报 `factory and sysupgrade kernel/rootfs do not match`，Actions 失败。
- **根因**：`ubinize` 写 UBI 卷用 `0xFF` 填充到擦除块边界，Sysupgrade tar 的 `root` 用 mksquashfs 对齐补 `0x00`；尾部字节天然不同，但 SquashFS 有效内容（superblock `bytes_used` 内）完全一致。
- **修复**：以 v4 superblock 的 `bytes_used` 为边界比较；校验 magic、版本、边界，有效内容必须完全相同；尾部长度设上限且只允许 `0x00`/`0xFF`。
- **验证**：用失败 run 下载的真实镜像复现——kernel 逐字节相同，rootfs 在 `bytes_used` 内相同，尾部为 832/988 字节 `0x00` 与 3904/101340 字节 `0xFF`；修正后两版 errors=[]。不能用“忽略尾部”掩盖差异。

## 2. 产物收集：target/install 会带出其他 SoC 的 RAM BL2

- **症状**：固件下载目录出现 `mt7981-ram-ddr3-bl2.bin`、`mt7988-ram-ddr4-bl2.bin` 等无关文件。
- **根因**：`target/install` 为多个 SoC 输出 RAM 引导辅助文件，`find bin/targets/... -name '*.bin'` 会全部复制。
- **修复**：设备级构建只按 profile 名收集 `*-squashfs-factory.bin`、`*-squashfs-sysupgrade.bin`、`*-initramfs-kernel.bin`，并拒绝 BL2/FIP/preloader 混入固件目录。
- **验证**：临时目录模拟 target 目录，断言只收集三个本设备镜像。

## 3. 设备级 feeds 升级：不改共享来源目录

- **症状**：某设备需把 feeds 升到与新发行版兼容的版本，但共享 `sources/*.yml` 被其他设备共用。
- **根因**：共享来源目录的 revision 是全局事实，单设备升级没有公共含义。
- **修复**：`common/scripts/device_inputs.py` 只允许覆盖 feeds commit：仓库地址须与目录一致、feed 列表完整不重复、SHA 为 40 位、来源与内核不变；失败返回状态码 3 且先于下载停止。固件缓存键按有效输入摘要派生，启动链缓存键不变。
- **验证**：用本地临时 Git 仓库做真实 clone/fetch/checkout，断言 HEAD 等于覆盖 SHA；改一个 feed SHA 只改变固件缓存键。

## 4. Actions 工作流：候选入口与旧入口必须互斥

- **症状**：新增官方 24.10 构建后，旧固件 job 也被触发。
- **根因**：同一工作流多个 job 缺少互斥条件；新增布尔输入不参与 `if:` 时所有 job 都会运行。
- **修复**：每个构建模式写明互斥 `if:`（如 `official_24_10=true` 且 `probe_defconfig=false`），旧 job 显式排除；probe 阶段不得进入下载/编译。
- **验证**：工作流合同测试断言 job 数量、矩阵变体、`if` 条件、是否出现 `--probe-defconfig`、是否出现 `build-uboot.sh`；Actionlint 与 ShellCheck 同跑。

## 5. 工作流中不要使用 `${{ runner.` 上下文

- **症状**：GitHub 拒绝解析工作流，dispatch 返回 422，每次推送留下 0 秒失败记录。
- **根因**：`runner` 上下文在部分位置不可用；仓库合同测试禁止工作流出现 `${{ runner.`。
- **修复**：需要临时目录时在 shell 中读 `$RUNNER_TEMP`，或用 `github.workspace` 派生路径；缓存路径也写在 `github.workspace` 下。
- **验证**：`tests/workflows/test_workflows.py` 断言工作流文本不含 `${{ runner.` 与 `${{ secrets.`。

## 6. 测试不得依赖被忽略的本地产物

- **症状**：本地全量测试通过，同一 commit 在 Actions 干净检出报 `FileNotFoundError`，探针停在预检。
- **根因**：测试读取 `BUILD-ARTIFACTS/` 下未被版本控制的旧构建产物。
- **修复**：需要历史证据时提交最小可核对摘录 fixture 并注明来源；临时目录不要放在未跟踪的 `.superpowers/` 下。
- **验证**：用 `git archive` 导出干净检出后单独运行同一测试模块。

## 7. `luci-ssl-openssl` 已安装 ≠ LuCI HTTPS 已启用

- **症状**：镜像含 `luci-ssl-openssl` 与 `openssl-util`，管理界面却只有 80 端口。
- **根因**：HTTPS 依赖只提供能力，`uhttpd` 的 `listen_https` 与证书仍需配置。
- **修复**：把 HTTPS 监听作为设备层持久默认配置单独实现并审计；验收以端口监听和证书校验为准。
- **验证**：真机检查 `uhttpd.main.listen_https` 与 443 监听；路由器自身 curl 出网成功不能替代管理面验收。

## 8. UBI 坏块预留不足告警

- **症状**：启动出现 `ubi_eba_init: cannot reserve enough PEBs for bad PEB handling, reserved 17, need 19`。
- **根因**：UBI 按卷布局预留坏块管理空间，预留量由卷数量与布局决定；提示本身不代表坏块异常。
- **修复**：先读 `sysfs` 的 `bad_peb_count`、`reserved_for_bad`、`avail_eraseblocks` 与几何再判断；不要为消除告警自动擦除、重建映射或缩放卷（不可逆，需单独授权）。
- **验证**：0 坏块、0 损坏 PEB、overlay 可写可记为“当前无坏块异常”，告警本身仍记为未解决项。

## 9. 远程分支被他人推进时的推送策略

- **症状**：`git push` 被拒（non-fast-forward），远程分支有本地没有的提交。
- **根因**：同一分支存在远程新增提交；强推会破坏他人工作，仓库纪律禁止 `--force`。
- **修复**：先 `git fetch` 查看分叉，把本地工作发布到独立探测分支（例如 `probe/<主题>-<短 SHA>`）并从该分支触发 Actions；不合并、不改写他人提交。
- **验证**：推送后确认原分支未改动，Actions 运行记录的 `headSha` 属于新分支。

## 10. 本地缺少主机工具时的做法

- **症状**：本机无 `dtc`、`shellcheck`、`actionlint`，无法本地完成 DTS 编译或工作流检查。
- **根因**：Windows/WSL 开发机未预装这些工具；系统级安装会污染环境且不可复现。
- **修复**：在被忽略的工作空间内下载并解包发行版二进制（`apt-get download` + `dpkg-deb -x`，或校验过 SHA256 的官方 release tarball），只在该目录内使用。
- **验证**：记录工具版本与来源；DTS 编译使用锁定官方 commit 的精确版本头文件，并确认警告类别与数量和原厂 DTS 一致。
