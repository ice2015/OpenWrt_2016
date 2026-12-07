# BUILD-ARTIFACTS 目录清单

本目录按设备存放对应的**刷机说明**、**使用说明书**、**`SHA256SUMS` 校验清单**与**构建报告**；二进制固件（`*.bin` / `*.itb` / `*.img` / `*.ubi`）与大型构建日志默认被 `BUILD-ARTIFACTS/.gitignore` 忽略，不直接推入 Git 仓库。

---

## 一、目录结构与文档索引

| 设备 | 说明文档 | 镜像子目录 | 对应 GitHub Actions Run |
| --- | --- | --- | --- |
| **TR3000** (`tr3000`) | [FLASH-AND-FILES.md](tr3000/FLASH-AND-FILES.md) · [FIRMWARE-USER-GUIDE.md](tr3000/FIRMWARE-USER-GUIDE.md) | `full/` · `lite/` · `uboot/` | Full [45350009078](https://github.com/ice2015/OpenWrt_2016/actions/runs/45350009078) · Lite [45431586485](https://github.com/ice2015/OpenWrt_2016/actions/runs/45431586485) · U-Boot [43368155899](https://github.com/ice2015/OpenWrt_2016/actions/runs/43368155899) |
| **NX30 Pro** (`nx30pro`) | [FLASH-AND-FILES.md](nx30pro/FLASH-AND-FILES.md) · [FIRMWARE-USER-GUIDE.md](nx30pro/FIRMWARE-USER-GUIDE.md) | `firmware/` · `uboot/` | Firmware [46832800328](https://github.com/ice2015/OpenWrt_2016/actions/runs/46832800328) · U-Boot [46096386417](https://github.com/ice2015/OpenWrt_2016/actions/runs/46096386417) |
| **WR30U** (`wr30u`) | [FLASH-AND-FILES.md](wr30u/FLASH-AND-FILES.md) · [FIRMWARE-USER-GUIDE.md](wr30u/FIRMWARE-USER-GUIDE.md) | `firmware/` · `uboot/` | Firmware [47673847907](https://github.com/ice2015/OpenWrt_2016/actions/runs/47673847907) · U-Boot [47729747462](https://github.com/ice2015/OpenWrt_2016/actions/runs/47729747462) |
| **AX6S** (`ax6s`) | [FLASH-AND-FILES.md](ax6s/FLASH-AND-FILES.md) · [FIRMWARE-USER-GUIDE.md](ax6s/FIRMWARE-USER-GUIDE.md) | `firmware/` | Firmware + `ubi-loader` [47673853704](https://github.com/ice2015/OpenWrt_2016/actions/runs/47673853704) |

---

## 二、按需拉取二进制产物（需安装 `gh` CLI）

```sh
# TR3000
gh run download 45350009078 -n TR3000-128M-112M-Full -D BUILD-ARTIFACTS/tr3000/full
gh run download 45431586485 -n tr3000-lite-128m-ubootmod-112m -D BUILD-ARTIFACTS/tr3000/lite
gh run download 43368155899 -n tr3000-dhcp-uboot-128m-multilayout -D BUILD-ARTIFACTS/tr3000/uboot

# NX30 Pro
gh run download 46832800328 -n nx30pro-firmware-candidate-112m -D BUILD-ARTIFACTS/nx30pro/firmware
gh run download 46096386417 -n nx30pro-uboot-candidate-112m -D BUILD-ARTIFACTS/nx30pro/uboot

# WR30U
gh run download 47673847907 -n firmware-wr30u-immortalwrt-25.12-full -D BUILD-ARTIFACTS/wr30u/firmware
gh run download 47729747462 -n uboot-wr30u-immortalwrt-25.12 -D BUILD-ARTIFACTS/wr30u/uboot

# AX6S
gh run download 47673853704 -n firmware-ax6s-immortalwrt-25.12-full -D BUILD-ARTIFACTS/ax6s/firmware
```
