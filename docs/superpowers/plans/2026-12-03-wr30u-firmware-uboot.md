# WR30U Firmware (ImmortalWrt 25.12) and U-Boot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enable reproducible ImmortalWrt 25.12 (`full`) firmware compilation via the V2 generic driver and independent multi-layout DHCP U-Boot (`immortalwrt-112m`) compilation for Xiaomi Mi Router WR30U (`wr30u`).

**Architecture:** Unlock `devices/wr30u/device.yml` with the verified 9-partition `nmbm-logical` contract (`ubi` at `0x600000`, size `0x7000000` / `114688 KiB`), `source: immortalwrt-25.12`, and `sysupgrade.itb` image role so `common/scripts/build-firmware.sh` handles firmware builds. Add a locked U-Boot descriptor (`devices/wr30u/uboot/uboot-source-lock.json`) and gated build script (`devices/wr30u/build/build-uboot.sh` + `devices/wr30u/build/uboot_lock.py`) pinned to `Yuzhii0718/bl-mt798x-dhcpd@e4cf4dc7`, then wire `wr30u` U-Boot into `.github/workflows/build-matrix.yml`.

**Tech Stack:** Bash, Python 3.12 (stdlib only), YAML subset (`tools/yamlmin.py`), JSON source locks, GitHub Actions (`build-matrix.yml`).

**Spec:** [`docs/superpowers/specs/2026-12-02-wr30u-firmware-uboot-design.md`](../specs/2026-12-02-wr30u-firmware-uboot-design.md)

## Global Constraints

- Keep `tr3000`, `nx30pro`, and `ax6s` device profiles, source locks, patches, and build scripts untouched.
- Pin all source and U-Boot repositories to full 40-character commit SHAs (`immortalwrt-25.12`: `b1088b5661bf257b3e89f8537df906a67b8e7289`, `Yuzhii0718/bl-mt798x-dhcpd`: `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`); never resolve moving branch names at build time.
- Keep `status: planned` on `wr30u` (candidate builds require `--allow-planned`; never publish as stable release).
- Never include flash, erase, or device-write commands (`mtd write`, `nandwrite`, `flash_erase`, `dd of=/dev/mtd*`, `sysupgrade`) in any script or workflow.
- Validation stage must remain standard-library-only (`bash scripts/validate.sh` and `python3 -m unittest discover -s tests -v`).

## Review Focus

- `verify-images.sh` on `wr30u` receiving `initramfs-recovery.itb` or `preloader.bin` alongside `squashfs-sysupgrade.itb` -> `suffix: "sysupgrade.itb"` must match only `*-sysupgrade.itb` and reject missing `sysupgrade.itb`.
- WR30U `uboot-source-lock.json` `default_label` set to `"default"` instead of `"immortalwrt-112m"` -> lock gate must exit `3` (`BUILD_NOT_READY`) so stock dual-partition layout never becomes default.
- WR30U U-Boot DTS missing `6144k` pre-`ubi` offset alignment or carrying `CONFIG_ENV_MTD_NAME` != `"Nvram"` -> `verify-source` / effective-config gate must reject before compiling.
- Passing `wr30u` with `immortalwrt-24.10` instead of `immortalwrt-25.12` -> `build-firmware.sh` and `matrix.py` must reject the mismatched source with exit code `3` / non-zero.
- `tests/manifest/test_manifest.py` and `tests/scripts/test_v2_framework.py` previously asserting `wr30u` is `build_ready: false` -> must be updated to assert `wr30u` is ready while keeping a negative fixture test for `build.ready: false` gating.

---

### Task 1: Add WR30U U-Boot Source Lock, Gate Helper, and Build Script

**Files:**
- Create: `devices/wr30u/uboot/uboot-source-lock.json`
- Create: `devices/wr30u/build/uboot_lock.py`
- Create: `devices/wr30u/build/build-uboot.sh`
- Test: `tests/scripts/test_wr30u_uboot_build.py`

**Interfaces:**
- Produces CLI: `devices/wr30u/build/uboot_lock.py check --lock FILE` (exit `0` on valid lock, `3` on build-blocked / invalid layout), `verify-source --lock FILE --source-dir DIR`, `verify-config --lock FILE --config FILE`, `verify-artifacts --lock FILE --image-dir DIR`.
- Produces CLI: `sh devices/wr30u/build/build-uboot.sh --lock FILE --source-dir DIR --artifact-dir DIR [--check-only]`.

- [ ] **Step 1: Write failing unit tests in `tests/scripts/test_wr30u_uboot_build.py`**

Test:
1. Committed `devices/wr30u/uboot/uboot-source-lock.json` passes `uboot_lock.py check` (exit `0`, prints `xiaomi_wr30u`, `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`, `immortalwrt-112m`).
2. A lock with `default_label: "default"` or missing `immortalwrt-112m` or wrong `ubi` offset (`!= 6291456`) is rejected with exit code `3`.
3. `verify-source` accepts a fixture DTS matching `layout@0` (`default`) and `layout@1` (`immortalwrt-112m`) and rejects a mismatched `mtdparts` or non-`nmbm0` address space.
4. `verify-config` requires `CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y`, `CONFIG_MTK_WEB_FAILSAFE=y`, `CONFIG_ENV_MTD_NAME="Nvram"` and rejects `CONFIG_MTK_DHCPD_USE_CUSTOM_MTDPARTS=y` or overclock settings.
5. `build-uboot.sh --check-only` exits `0` without cloning or compiling; `build-uboot.sh` contains no flash commands (`/dev/mtd`, `mtd write`, `nandwrite`, `flash_erase`).

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest tests.scripts.test_wr30u_uboot_build -v`
Expected: FAIL with `FileNotFoundError` / missing `uboot_lock.py`.

- [ ] **Step 3: Create `devices/wr30u/uboot/uboot-source-lock.json`, `devices/wr30u/build/uboot_lock.py`, and `devices/wr30u/build/build-uboot.sh`**

- Lock `https://github.com/Yuzhii0718/bl-mt798x-dhcpd` @ `e4cf4dc72d451dc7a86c9508390ad5a2e50743c4`, `BOARD=xiaomi_wr30u`, `SOC=mt7981`, `VERSION=SP1`, `MULTI_LAYOUT=1`, `FIXED_MTDPARTS=1`, `FSTHEME=bootstrap`, `TELNETD=0`, `atf_tree: atf-20240117-bacca82a8`, `uboot_tree: uboot-mtk-20250711`, `multi_layout_defconfig: configs/mt7981_xiaomi_wr30u_multi_layout_defconfig`, `dts: arch/arm/dts/mt7981-xiaomi-wr30u.dts`, `default_label: immortalwrt-112m`, and both `bl2` / `fip` artifact patterns (`bl2-mt7981_xiaomi_wr30u_SP1_md5-*.img`, `fip-mt7981_xiaomi_wr30u_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-*.bin`).
- Implement `uboot_lock.py` and `build-uboot.sh` (`chmod +x`) following the exact CLI and evidence-bundle pattern of `devices/nx30pro/build/` (`logs/`, `images/`, `SHA256SUMS`, `build-report.json`), with WR30U's 9-partition `immortalwrt-112m` contract and `Nvram` env checks.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest tests.scripts.test_wr30u_uboot_build -v`
Expected: PASS (all tests OK).

- [ ] **Step 5: Commit Task 1**

```bash
git add devices/wr30u/uboot/uboot-source-lock.json devices/wr30u/build/uboot_lock.py devices/wr30u/build/build-uboot.sh tests/scripts/test_wr30u_uboot_build.py
git commit -m "feat(wr30u): add locked multi-layout U-Boot config and build gates"
```

---

### Task 2: Unlock `devices/wr30u/device.yml` and Update Catalog/Framework Tests

**Files:**
- Modify: `devices/wr30u/device.yml`
- Modify: `devices/wr30u/config.config`
- Modify: `tests/structure/test_v2_catalogs.py:98-121`
- Modify: `tests/manifest/test_manifest.py:26-61`
- Modify: `tests/scripts/test_v2_framework.py:255-350`
- Modify: `tests/scripts/test_scripts.py:762-775`

**Interfaces:**
- Consumes: `devices/wr30u/uboot/uboot-source-lock.json` and `devices/wr30u/build/build-uboot.sh` from Task 1.
- Produces: `devices/wr30u/device.yml` passing `tools/device_catalog.py validate`, `tools/manifest.py validate`, and `common/scripts/build-firmware.sh --device wr30u --source immortalwrt-25.12 --variant full --allow-planned --check-only`.

- [ ] **Step 1: Write the failing tests**

Update:
- `tests/structure/test_v2_catalogs.py`: assert `wr30u` `build_ready` is `True`, `source == "immortalwrt-25.12"`, and `("ubi", 6291456, 117440512)` is in `wr30u` `partition_contract`.
- `tests/manifest/test_manifest.py`: update `("immortalwrt-25.12", "wr30u")` in `test_targets_are_listed_deterministically`; test `build.ready: false` gating via a temporary `CatalogFixture` in `test_a_device_that_is_not_ready_to_build_is_not_build_ready`.
- `tests/scripts/test_v2_framework.py`: add `test_wr30u_25_12_plan_resolves` (`--device wr30u --source immortalwrt-25.12 --variant full --allow-planned --check-only` -> exit `0`, `configs/common/packages/sources/immortalwrt-25.12.config` in `config_layers`), `test_wr30u_rejects_wrong_source_24_10` (exit `3`), and `test_image_verification_requires_sysupgrade_itb_for_wr30u` (ensuring `initramfs-recovery.itb` + `preloader.bin` without `sysupgrade.itb` fails with exit `1`). Update `test_a_device_that_is_not_ready_is_refused` to test a temporary unready descriptor or `build.ready: false` fixture.
- `tests/scripts/test_scripts.py`: update `test_list_targets_runs_outside_repository` to expect `immortalwrt-25.12\twr30u\tready\tXiaomi Mi Router WR30U`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest tests.structure.test_v2_catalogs tests.manifest.test_manifest tests.scripts.test_v2_framework -v`
Expected: FAIL because `devices/wr30u/device.yml` still has `build.ready: false` and `source: immortalwrt-24.10`.

- [ ] **Step 3: Update `devices/wr30u/device.yml` and `devices/wr30u/config.config`**

Set `source: immortalwrt-25.12`, `build.ready: true`, full 9-partition `nmbm-logical` contract, `sysupgrade.itb` image role (`114688 KiB`), `uboot.mode: built`, `lock`, `script`, and `artifact_patterns`.

- [ ] **Step 4: Run validation and tests to verify they pass**

Run: `bash scripts/validate.sh && python3 -m unittest tests.structure.test_v2_catalogs tests.manifest.test_manifest tests.scripts.test_v2_framework -v`
Expected: `Source catalog is valid (5 versions). Device catalog is valid (4 devices). Manifest catalog is valid.` and all tests PASS.

- [ ] **Step 5: Commit Task 2**

```bash
git add devices/wr30u/device.yml devices/wr30u/config.config tests/structure/test_v2_catalogs.py tests/manifest/test_manifest.py tests/scripts/test_v2_framework.py tests/scripts/test_scripts.py
git commit -m "feat(wr30u): enable ImmortalWrt 25.12 firmware profile and partition contract"
```

---

### Task 3: Wire WR30U U-Boot into `build-matrix.yml`

**Files:**
- Modify: `.github/workflows/build-matrix.yml:222-252`
- Modify: `tests/workflows/test_workflows.py:780-790`

**Interfaces:**
- Consumes: `devices/wr30u/uboot/uboot-source-lock.json` and `devices/wr30u/build/build-uboot.sh` from Task 1, `common/scripts/matrix.py` reading `devices/wr30u/device.yml` from Task 2.
- Produces: `build-matrix.yml` supporting `device: wr30u`, `source: immortalwrt-25.12`, `target: firmware | uboot | firmware-and-uboot`.

- [ ] **Step 1: Write the failing test in `tests/workflows/test_workflows.py`**

In `BuildMatrixWorkflowTests.test_device_specific_drivers_use_exact_script_interfaces`, assert `devices/wr30u/uboot/uboot-source-lock.json` and `devices/wr30u/build/build-uboot.sh` appear in `build-matrix.yml`, and verify `python3 common/scripts/matrix.py --device wr30u --source immortalwrt-25.12 --variant full --target firmware-and-uboot --allow-planned` outputs both `firmware` (`generic`) and `uboot` (`devices/wr30u/build/build-uboot.sh`) jobs.

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest tests.workflows.test_workflows -v`
Expected: FAIL because `build-matrix.yml` does not yet handle `DEVICE == "wr30u"` in `Build the boot loader`.

- [ ] **Step 3: Update `.github/workflows/build-matrix.yml`**

In `Build the boot loader`, add `elif [ "$DEVICE" = "wr30u" ]; then` reading `source_repository` and `source_commit` from `devices/wr30u/uboot/uboot-source-lock.json`, cloning and checking out the pinned commit, and invoking `sh devices/wr30u/build/build-uboot.sh --lock devices/wr30u/uboot/uboot-source-lock.json --source-dir "$RUNNER_TEMP/matrix-uboot" --artifact-dir "$GITHUB_WORKSPACE/matrix-artifact"`.

- [ ] **Step 4: Run workflow tests to verify they pass**

Run: `python3 -m unittest tests.workflows.test_workflows -v`
Expected: PASS.

- [ ] **Step 5: Commit Task 3**

```bash
git add .github/workflows/build-matrix.yml tests/workflows/test_workflows.py
git commit -m "ci(wr30u): wire WR30U U-Boot build into build-matrix workflow"
```

---

### Task 4: Update Documentation and Run Full Verification

**Files:**
- Modify: `README.md`
- Modify: `MANUAL.md`
- Modify: `TEST-REPORT.md`
- Modify: `devices/wr30u/README.md`

- [ ] **Step 1: Update `README.md`, `MANUAL.md`, `TEST-REPORT.md`, and `devices/wr30u/README.md`**

Update WR30U entries from "gate blocked on `immortalwrt-24.10`" to: `immortalwrt-25.12` (`6.12` kernel, `xiaomi_mi-router-wr30u-ubootmod`, `status: planned`, `build.ready: true` — candidate build via `--allow-planned`, plus independent `Yuzhii0718/bl-mt798x-dhcpd` `immortalwrt-112m` U-Boot; **not verified on hardware**).

- [ ] **Step 2: Run full repository validation and test suite**

Run:
```sh
bash scripts/validate.sh
python3 -m unittest discover -s tests -v
```
Expected: `validate.sh` exits `0` and all unit tests pass (`OK`).

- [ ] **Step 3: Commit Task 4**

```bash
git add README.md MANUAL.md TEST-REPORT.md devices/wr30u/README.md
git commit -m "docs(wr30u): document WR30U 25.12 firmware and U-Boot build support"
```
