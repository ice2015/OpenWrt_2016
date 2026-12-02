# 公共构建框架（common/）

本目录是 V2 工程中**与设备无关**的部分：通用固件构建驱动、构建后的验证脚本、
配置合并与分区解析。设备专属的实现仍在 `devices/<id>/build/`。

```text
common/
├── README.md
└── scripts/
    ├── build-firmware.sh       通用固件构建驱动（8 个阶段）
    ├── verify-packages.sh      最终 .config 与软件包片段的比对
    ├── verify-partitions.sh    分区表与设备合同的比对
    ├── verify-images.sh        产物角色、大小与校验和的比对
    ├── matrix.py               从目录渲染 GitHub Actions 矩阵
    ├── config_merge.py         配置分层合并
    ├── partition_contract.py   设备树 / mtdparts 解析与比对
    └── lib/framework.sh        公共 shell 辅助函数
```

## 为什么不把配置层搬进来

`configs/common/`、`feeds/common.conf`、`overlays/common/files/` 已经是既有的
公共层入口，迁移会触及 TR3000 已经真机验证的流程。因此本目录只放**新增的
框架代码**，公共配置层保持原位。两者的对照见
[`docs/DIRECTORY-MAPPING.md`](../docs/DIRECTORY-MAPPING.md)。

## 与稳定入口的关系

`scripts/` 保留稳定命令入口，实际实现在本目录：

| 稳定入口 | 实现 |
| --- | --- |
| `scripts/build-firmware.sh` | `common/scripts/build-firmware.sh` |
| `scripts/verify-packages.sh` | `common/scripts/verify-packages.sh` |
| `scripts/verify-partitions.sh` | `common/scripts/verify-partitions.sh` |
| `scripts/verify-images.sh` | `common/scripts/verify-images.sh` |

## 使用

```sh
# 只解析目标，不下载
bash scripts/build-firmware.sh --device ax6s --source immortalwrt-24.10 \
  --variant full --allow-planned --check-only

# 构建
bash scripts/build-firmware.sh --device ax6s --source immortalwrt-24.10 \
  --variant full --allow-planned \
  --source-dir work/ax6s-source --feed-dir work/ax6s-feeds \
  --artifact-dir output/ax6s --jobs 12
```

退出码：`0` 成功，`1` 校验或构建失败，`2` 参数错误，`3` 目录门禁拒绝
（设备未就绪、来源未锁定或设备未验证且未显式允许候选构建）。
