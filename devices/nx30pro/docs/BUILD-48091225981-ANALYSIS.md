# Run 48091225981 失败分析

运行：https://github.com/ice2015/OpenWrt_2016/actions/runs/48091225981

结论：Base/Full 的 make 编译和 checksum 阶段已完成，真正失败的是后续镜像一致性门禁；不是工具链、软件包编译或容量不足。整个 Actions run 仍为 failure，不能改写为远程构建验收成功。

## 根因与证据

两个 artifact 的 `logs/image-audit.json` 均报 `factory and sysupgrade kernel/rootfs do not match`。下载实际 Factory UBI 和 Sysupgrade tar，按 UBI 卷提取 kernel/rootfs 后核对：

| 项目 | Base | Full |
|---|---:|---:|
| kernel 与 sysupgrade 是否一致 | 是 | 是 |
| SquashFS bytes_used | 9265344 | 35197988 |
| bytes_used 范围内 rootfs 是否一致 | 是 | 是 |
| Sysupgrade root 尾部填充 | 832 字节 0x00 | 988 字节 0x00 |
| Factory rootfs 卷尾部填充 | 3904 字节 0xFF | 101340 字节 0xFF |

原校验器直接比较整个 tar root 载荷，误把 mksquashfs 与 ubinize 不同的对齐填充当成内容损坏。正确规则以 SquashFS v4 superblock 的 bytes_used 为边界：校验两边长度/版本/边界、有效内容完全一致，并限制尾部长度和允许字节；不能简单忽略所有尾部数据。

## 已实施的修复

- 保持 kernel/FIT/DTB/hash/NMBM/分区/元数据门禁不变。
- rootfs 按 bytes_used 比较，拒绝内容变化、截断、越界及非 0x00/0xFF 的填充。
- 补充回归测试，复现容器填充不同但有效内容一致的情况，并验证真正内容篡改仍失败。
- 产物收集限定为本 profile 的 factory/sysupgrade/initramfs 三种镜像，不再把 target/install 目录中其他 SoC 的 RAM BL2 辅助文件复制到固件下载目录。这些辅助文件不是本项目已保存的 NX30 Pro U-Boot 产物，不得当作系统固件使用。

## 对已经生成的六个镜像复查

在当前 Worktree 只读复查下载的原始镜像，使用与锁定官方源码 Makefile 相同版本的 fwtool（commit `8f7fe925ca205c8e8e2d0d1b16218c1e148d5173`，只编译 host 工具，不涉及 U-Boot）。修正后的完整镜像门禁两版均返回 errors=[]，包括 Factory UBI、Sysupgrade、Initramfs 的结构和载荷检查。

| 镜像 | 大小 bytes | SHA256 |
|---|---:|---|
| Base factory | 15073280 | 3cbc76f4589abaac935090be8c81ce59f09788e5cd86d1c457e3edb6ba15b834 |
| Base sysupgrade | 13650752 | d2d4fbfc3ce690ff3107d37e440f692f25deb821389102b83ae747501b5c09e2 |
| Base initramfs | 12998012 | 3ca2d25b53afc4b707a7f44fcf2942668e9c8d1b4019e38823ba6bfd6e38a940 |
| Full factory | 41943040 | 07e3c48ea7cc47ce1458b843a465709d7617463c73b45d18f3d9859f8ce752c5 |
| Full sysupgrade | 39588672 | 34155203c670089dec29f90940e1799e2dc2c0fe4368b92ad495ce77320c644b |
| Full initramfs | 31936944 | ad206b5fb8e6d6708bad12ff626e20c1e3ca1fa76fc53610ee15d67a362a220e |

这是对原失败 run 产物的本地结构复查，不是新固件的真机验证，也不证明旧 board-id 可以直接升级到独立新 board-id。不得使用强制升级绕过兼容检查；本记录不授权刷写、擦除或发布稳定版。
