# NX30 Pro 24.10 feeds 升级检查点

核查日期：2026-12-08。状态：新版本已独立锁定，尚未接入构建，未进行 defconfig 或固件编译。

用户要求：在本会话直接执行；feeds 更新后先展示结果，暂停并等待确认再进行下一步。

## 清单和版本

保留原来四个仓库，分支世代从 `openwrt-21.02` 升为 `openwrt-24.10`。

| Feed | 仓库 | 原 SHA | 新 SHA |
|---|---|---|---|
| packages | https://github.com/immortalwrt/packages.git | e09f3c7d1903cfe7f523e209ab3ec778013ba309 | e6b6f0a1f46e72d2c4973dac3909dca63f347a94 |
| luci | https://github.com/immortalwrt/luci.git | 5829eabba50ec0afa17d2ee486bc90dc15180c34 | cc142cd196d425d9f14f9c18f072913730b642ce |
| routing | https://github.com/openwrt/routing.git | a9e43101bb726070cbf81b6225fc0625f4a4a5e5 | 6310a34d521da859ad577ab734afef85304c25d8 |
| telephony | https://github.com/openwrt/telephony.git | 920fbc5c0a2e4badf51bceff42e9a1e3eb693462 | 695f4f4a733dfaf10922d24bf9dbdfd509b8a6d4 |

对每个仓库实际执行 `git ls-remote <repository> refs/heads/openwrt-24.10`，返回的分支 HEAD 为上表新 SHA，且与现有 `sources/immortalwrt-24.10.yml` 登记值相同。本次没有改用 master、25.12 或额外 feed。

新输入保存于 `devices/nx30pro/feeds-24.10.lock`，采用已有 source catalog 支持的 `name repository revision` 格式；自动测试使用真实 catalog 读取该文件。后续设备级输入解析需消费这份锁，不能重新追踪浮动分支。

## 为什么此时不直接替换 feeds.conf

当前设备固件入口仍指向旧 Linux 5.4 / 21.02 包合同；直接换成 24.10 feeds 会形成跨世代混搭。故此阶段保留 `feeds.conf` 和 `source-lock.json` 的旧输入，新锁先供用户审阅，迁移到官方 24.10 时再统一切换。

本次没有修改共享来源 YAML、其他设备或 U-Boot，也未触发 Actions、推送、刷写。

## 本阶段本地验证

- 新锁读取测试先因缺少新锁失败，再于添加锁后通过：`python3 -m unittest tests.structure.test_nx30pro_24_feeds -v`，1 项 OK。
- `bash scripts/validate.sh`：退出 0。
- `python3 -m unittest discover -s tests -v`：首次基线运行在 120 秒超时；添加新锁后的运行在 600 秒超时，停在 TR3000 Lite remote-controller 测试阶段，未得到全量结论。超时前日志未见 FAIL/ERROR，不能据此宣称全量通过。
- Linux 下 `python` 指向不可执行的 Windows pyenv shim，以上使用 `python3`，没有修改系统或项目环境。

## 未验证与后续约束

分支 HEAD 核查只证明选定 commit 来自目标分支，不证明单个包版本、依赖或构建兼容。

此外，本次只读查询官方固件 `openwrt-24.10` 的分支 HEAD 为 `24a662bd8309844ccf51aba419de4978f4de3876`，与仓库已锁定的 `2e13223aaa378a2cfcd01b9739aef6fa3cc645e1` 不同。按已批准设计，不擅自更新共享固件源码；新 feeds 和当前锁定源码的兼容性仍需后续审计/探针。若不兼容，报告具体冲突，不静默回退或升级。

待用户确认后再进行完整来源/启动链研究、设备接线、实际 feeds checkout 核验、包版本清单和 make defconfig。Base/Full 必须共用这些新 feeds；本阶段不宣称已完成实施计划 Task 1 或 Task 2。
