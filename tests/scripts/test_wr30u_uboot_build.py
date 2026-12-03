import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
LOCK_PATH = ROOT / "devices/wr30u/uboot/uboot-source-lock.json"
HELPER = ROOT / "devices/wr30u/build/uboot_lock.py"
SCRIPT = ROOT / "devices/wr30u/build/build-uboot.sh"

TOC_HEADER = struct.Struct("<IIQ")
TOC_ENTRY = struct.Struct("<16sQQQ")
BL31_UUID = bytes.fromhex("47d4086d4cfe98469b952950cbbd5a00")
BL33_UUID = bytes.fromhex("d6d0eea7fcead54b97829934f234b6e4")


def _make_bl2(size: int = 256, header: bytes = b"SPINAND!") -> bytes:
    return header + b"\x00" * max(0, size - len(header))


def _make_fip(with_uboot: bool = True, toc_magic: int = 0xAA640001) -> bytes:
    header_size = TOC_HEADER.size + TOC_ENTRY.size * 3
    bl31_payload = b"BL31_CODE" + b"\x00" * 32
    bl33_payload = (b"U-Boot 2025.07-wr30u" if with_uboot else b"INVALID_PAYLOAD") + b"\x00" * 32
    bl31_off = header_size
    bl33_off = bl31_off + len(bl31_payload)
    return (
        TOC_HEADER.pack(toc_magic, 0x12345678, 0)
        + TOC_ENTRY.pack(BL31_UUID, bl31_off, len(bl31_payload), 0)
        + TOC_ENTRY.pack(BL33_UUID, bl33_off, len(bl33_payload), 0)
        + TOC_ENTRY.pack(b"\x00" * 16, 0, 0, 0)
        + bl31_payload
        + bl33_payload
    )


def _valid_config_text() -> str:
    return "\n".join(
        [
            "CONFIG_TARGET_MT7981=y",
            'CONFIG_DEFAULT_DEVICE_TREE="mt7981-xiaomi-wr30u"',
            "CONFIG_MTK_DHCPD=y",
            "CONFIG_MTK_WEB_FAILSAFE=y",
            "CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y",
            "CONFIG_MTK_FIXED_MTD_MTDPARTS=y",
            "CONFIG_ENABLE_NAND_NMBM=y",
            'CONFIG_MTK_DEFAULT_MTD_LAYOUT="immortalwrt-112m"',
            'CONFIG_ENV_MTD_NAME="Nvram"',
            "# CONFIG_MTK_TELNETD is not set",
            "# CONFIG_WEBUI_FAILSAFE_CONSOLE is not set",
            "# CONFIG_WEBUI_FAILSAFE_ENV is not set",
            "# CONFIG_WEBUI_FAILSAFE_ENV_CUSTOM_ENV is not set",
        ]
    ) + "\n"


class Wr30uUbootBuildTests(unittest.TestCase):
    def run_helper(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(HELPER), *args],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        )

    def test_committed_lock_and_patches_pass_check(self) -> None:
        result = self.run_helper("check", "--lock", str(LOCK_PATH))
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("xiaomi_wr30u", result.stdout)
        self.assertIn("e4cf4dc72d451dc7a86c9508390ad5a2e50743c4", result.stdout)
        self.assertIn("immortalwrt-112m", result.stdout)

        patch_res = self.run_helper("verify-patches", "--lock", str(LOCK_PATH), "--repo-root", str(ROOT))
        self.assertEqual(0, patch_res.returncode, patch_res.stderr)

    def test_stock_default_layout_and_wrong_ubi_offset_are_rejected(self) -> None:
        base_lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            stock_default = json.loads(json.dumps(base_lock))
            stock_default["layouts"]["default_label"] = "default"
            p1 = root / "stock.json"
            p1.write_text(json.dumps(stock_default), encoding="utf-8")
            self.assertEqual(3, self.run_helper("check", "--lock", str(p1)).returncode)

            wrong_offset = json.loads(json.dumps(base_lock))
            wrong_offset["layouts"]["entries"]["immortalwrt-112m"]["partitions"][-2]["offset"] = 5767168
            p2 = root / "offset.json"
            p2.write_text(json.dumps(wrong_offset), encoding="utf-8")
            self.assertEqual(3, self.run_helper("check", "--lock", str(p2)).returncode)

    def test_verify_source_accepts_matching_dts_and_rejects_mismatch(self) -> None:
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory)
            dts = src / lock["uboot_tree"] / lock["board"]["dts"]
            dts.parent.mkdir(parents=True)
            (src / lock["atf_tree"] / lock["board"]["atf_defconfig"]).parent.mkdir(parents=True)
            (src / lock["atf_tree"] / lock["board"]["atf_defconfig"]).write_text("# atf\n", encoding="utf-8")
            (src / lock["uboot_tree"] / lock["board"]["multi_layout_defconfig"]).parent.mkdir(parents=True, exist_ok=True)
            (src / lock["uboot_tree"] / lock["board"]["multi_layout_defconfig"]).write_text(
                "CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y\n", encoding="utf-8"
            )
            dts.write_text(
                """
                / {
                    mtd-layout {
                        /* upstream default */
                        layout@0 {
                            label = "default";
                            mtdids = "nmbm0=nmbm0";
                            mtdparts = "nmbm0:1024k(bl2),256k(Nvram),256k(Bdata),2048k(factory),2048k(fip),256k(crash),256k(crash_log),34816k(ubi_kernel),79872k(ubi),256k(KF)";
                        };
                        layout@1 {
                            label = "immortalwrt-112m";
                            mtdids = "nmbm0=nmbm0";
                            mtdparts = "nmbm0:1024k(bl2),256k(Nvram),256k(Bdata),2048k(factory),2048k(fip),256k(crash),256k(crash_log),112m(ubi),256k(KF)";
                        };
                        layout@2 {
                            label = "qwrt";
                            mtdids = "nmbm0=nmbm0";
                            mtdparts = "nmbm0:1024k(bl2),256k(Nvram),256k(Bdata),2048k(factory),2048k(fip),256k(crash),256k(crash_log),112m(ubi),256k(KF)";
                        };
                    };
                };
                """,
                encoding="utf-8",
            )
            ok = self.run_helper("verify-source", "--lock", str(LOCK_PATH), "--source-dir", str(src))
            self.assertEqual(0, ok.returncode, ok.stderr)

            bad_dts = dts.read_text(encoding="utf-8").replace("256k(crash_log),112m(ubi)", "512k(crash_log),112m(ubi)")
            dts.write_text(bad_dts, encoding="utf-8")
            bad = self.run_helper("verify-source", "--lock", str(LOCK_PATH), "--source-dir", str(src))
            self.assertNotEqual(0, bad.returncode)

    def test_verify_config_gates_required_and_forbidden_symbols(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cfg = Path(directory) / ".config"
            cfg.write_text(_valid_config_text(), encoding="utf-8")
            ok = self.run_helper("verify-config", "--lock", str(LOCK_PATH), "--config", str(cfg))
            self.assertEqual(0, ok.returncode, ok.stderr)

            for bad_line in (
                "CONFIG_MTK_TELNETD=y",
                "CONFIG_WEBUI_FAILSAFE_CONSOLE=y",
                "CONFIG_WEBUI_FAILSAFE_ENV=y",
                'CONFIG_MTDPARTS_DEFAULT="nmbm0:1024k(bl2)"',
                "CONFIG_MT7981_CPU_FREQ_OVERCLOCK=y",
            ):
                cfg.write_text(_valid_config_text() + bad_line + "\n", encoding="utf-8")
                res = self.run_helper("verify-config", "--lock", str(LOCK_PATH), "--config", str(cfg))
                self.assertNotEqual(0, res.returncode, f"expected {bad_line} to fail")

            cfg.write_text(
                _valid_config_text().replace('"immortalwrt-112m"', '"default"'),
                encoding="utf-8",
            )
            self.assertNotEqual(
                0,
                self.run_helper("verify-config", "--lock", str(LOCK_PATH), "--config", str(cfg)).returncode,
            )

    def test_verify_artifacts_validates_headers_and_sizes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            img_dir = Path(directory)
            bl2 = img_dir / "bl2-mt7981_xiaomi_wr30u_SP1_md5-abc.img"
            fip = img_dir / "fip-mt7981_xiaomi_wr30u_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-def.bin"
            bl2.write_bytes(_make_bl2())
            fip.write_bytes(_make_fip())
            ok = self.run_helper("verify-artifacts", "--lock", str(LOCK_PATH), "--image-dir", str(img_dir))
            self.assertEqual(0, ok.returncode, ok.stderr)

            bl2.write_bytes(_make_bl2(header=b"BADHDR!!"))
            self.assertNotEqual(
                0,
                self.run_helper("verify-artifacts", "--lock", str(LOCK_PATH), "--image-dir", str(img_dir)).returncode,
            )
            bl2.write_bytes(_make_bl2())

            fip.write_bytes(_make_fip(toc_magic=0xDEADBEEF))
            self.assertNotEqual(
                0,
                self.run_helper("verify-artifacts", "--lock", str(LOCK_PATH), "--image-dir", str(img_dir)).returncode,
            )
            fip.write_bytes(_make_fip(with_uboot=False))
            self.assertNotEqual(
                0,
                self.run_helper("verify-artifacts", "--lock", str(LOCK_PATH), "--image-dir", str(img_dir)).returncode,
            )
            fip.write_bytes(_make_fip())

            bl2.write_bytes(_make_bl2(size=1048577))
            self.assertNotEqual(
                0,
                self.run_helper("verify-artifacts", "--lock", str(LOCK_PATH), "--image-dir", str(img_dir)).returncode,
            )

    def test_build_script_check_only_and_no_flash_commands(self) -> None:
        result = subprocess.run(
            ["sh", str(SCRIPT), "--lock", str(LOCK_PATH), "--check-only"],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("xiaomi_wr30u", result.stdout)

        script_text = SCRIPT.read_text(encoding="utf-8")
        for forbidden in ("mtd write", "nandwrite", "ubiformat", "dd of=/dev/"):
            self.assertNotIn(forbidden, script_text)

    def test_build_script_end_to_end_with_stub_source(self) -> None:
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            src = tmp / "src"
            art = tmp / "artifacts"
            bin_dir = tmp / "bin"
            bin_dir.mkdir()
            stub_gcc = bin_dir / "aarch64-linux-gnu-gcc"
            stub_gcc.write_text("#!/bin/sh\necho stub-gcc\n", encoding="utf-8")
            stub_gcc.chmod(0o755)

            # Seed source tree with exact Kconfig and mtd_layout.c lines expected by patch
            kconfig = src / lock["uboot_tree"] / "board/mediatek/Kconfig"
            mtd_c = src / lock["uboot_tree"] / "board/mediatek/common/mtd_layout.c"
            atf_cfg = src / lock["atf_tree"] / lock["board"]["atf_defconfig"]
            uboot_cfg = src / lock["uboot_tree"] / lock["board"]["multi_layout_defconfig"]
            dts = src / lock["uboot_tree"] / lock["board"]["dts"]
            for p in (kconfig, mtd_c, atf_cfg, uboot_cfg, dts):
                p.parent.mkdir(parents=True, exist_ok=True)

            # Use the exact patch target lines from 0001-wr30u
            kconfig_lines = [""] * 330 + [
                "config MEDIATEK_MTD_LAYOUT_PRINT",
                "\tdepends on MEDIATEK_MULTI_MTD_LAYOUT",
                "\tdefault n",
                "",
                "config MTD_LAYOUT_SPI_NAND",
                '\tbool "Replace nmbm0 with spi-nand0 in MTD layout"',
                "\tdepends on MEDIATEK_MULTI_MTD_LAYOUT",
            ]
            kconfig.write_text("\n".join(kconfig_lines) + "\n", encoding="utf-8")

            mtd_lines = [""] * 11 + [
                '#define MTD_LAYOUT_CUSTOM_LABEL\t"custom"',
                '#define MTD_LAYOUT_CUSTOM_ENV\t"mtd_layout_custom"',
                "",
                "#ifdef CONFIG_MTD_LAYOUT_SPI_NAND",
                "static char mtd_layout_ids_buf[256];",
                "static char mtd_layout_parts_buf[512];",
            ]
            mtd_lines += [""] * (77 - len(mtd_lines)) + [
                "static ofnode ofnode_get_default_mtd_layout(void)",
                "{",
                "\tofnode node, layout;",
                "",
                '\tlayout = ofnode_get_mtd_layout("default");',
                "\tif (ofnode_valid(layout))",
                "\t\treturn layout;",
            ]
            mtd_lines += [""] * (115 - len(mtd_lines)) + [
                "\t\t\tlayout_label = legacy_label;",
                "",
                "\t\tif (!layout_label || !layout_label[0])",
                '\t\t\tlayout_label = "default";',
                "",
                "\t\tif (!legacy_label || strcmp(legacy_label, layout_label))",
                "\t\t\tenv_set(MTD_LAYOUT_ENV_LEGACY, layout_label);",
            ]
            mtd_lines += [""] * (131 - len(mtd_lines)) + [
                "\t}",
                "",
                "\tif (!layout_label)",
                '\t\tlayout_label = "default";',
                "",
                "\treturn layout_label;",
                "}",
            ]
            mtd_lines += [""] * (155 - len(mtd_lines)) + [
                "\t\tif (custom_parts)",
                "\t\t\tlayout_node = ofnode_get_default_mtd_layout();",
                "\t\telse",
                '\t\t\tlayout_node = ofnode_get_mtd_layout("default");',
                "\t} else {",
                "\t\tlayout_node = ofnode_get_mtd_layout(layout_label);",
                "\t}",
            ]
            mtd_c.write_text("\n".join(mtd_lines) + "\n", encoding="utf-8")

            atf_cfg.write_text("# atf\n", encoding="utf-8")
            uboot_cfg.write_text("CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y\n", encoding="utf-8")
            dts.write_text(
                '/ { mtd-layout {\n'
                'layout@0 { label = "default"; mtdids = "nmbm0=nmbm0"; '
                'mtdparts = "nmbm0:1024k(bl2),256k(Nvram),256k(Bdata),2048k(factory),2048k(fip),256k(crash),256k(crash_log),34816k(ubi_kernel),79872k(ubi),256k(KF)"; };\n'
                'layout@1 { label = "immortalwrt-112m"; mtdids = "nmbm0=nmbm0"; '
                'mtdparts = "nmbm0:1024k(bl2),256k(Nvram),256k(Bdata),2048k(factory),2048k(fip),256k(crash),256k(crash_log),112m(ubi),256k(KF)"; };\n'
                '}; };\n',
                encoding="utf-8",
            )
            build_sh = src / "build.sh"
            build_sh.write_text(
                "#!/bin/sh\nset -eu\n"
                f"mkdir -p output\n"
                f"cp {lock['uboot_tree']}/{lock['board']['multi_layout_defconfig']} {lock['uboot_tree']}/.config\n"
                "cat >> uboot-mtk-20250711/.config <<'CFG'\n"
                "CONFIG_TARGET_MT7981=y\n"
                'CONFIG_DEFAULT_DEVICE_TREE="mt7981-xiaomi-wr30u"\n'
                "CONFIG_MTK_DHCPD=y\n"
                "CONFIG_MTK_WEB_FAILSAFE=y\n"
                "CONFIG_MTK_FIXED_MTD_MTDPARTS=y\n"
                "CONFIG_ENABLE_NAND_NMBM=y\n"
                'CONFIG_ENV_MTD_NAME="Nvram"\n'
                "CFG\n"
                "python3 - <<'PY'\n"
                "import struct\n"
                "from pathlib import Path\n"
                "Path('output/bl2-mt7981_xiaomi_wr30u_SP1_md5-1234.img').write_bytes(b'SPINAND!' + b'\\x00'*64)\n"
                "hdr = struct.Struct('<IIQ')\n"
                "ent = struct.Struct('<16sQQQ')\n"
                "b31 = bytes.fromhex('47d4086d4cfe98469b952950cbbd5a00')\n"
                "b33 = bytes.fromhex('d6d0eea7fcead54b97829934f234b6e4')\n"
                "off = hdr.size + ent.size*3\n"
                "p1 = b'BL31' + b'\\x00'*12\n"
                "p2 = b'U-Boot 2025' + b'\\x00'*12\n"
                "data = hdr.pack(0xAA640001, 1, 0) + ent.pack(b31, off, len(p1), 0) + ent.pack(b33, off+len(p1), len(p2), 0) + ent.pack(b'\\x00'*16, 0, 0, 0) + p1 + p2\n"
                "Path('output/fip-mt7981_xiaomi_wr30u_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-5678.bin').write_bytes(data)\n"
                "PY\n",
                encoding="utf-8",
            )
            build_sh.chmod(0o755)

            subprocess.run(["git", "-C", str(src), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(src), "config", "user.email", "test@example.com"], check=True)
            subprocess.run(["git", "-C", str(src), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(src), "add", "."], check=True)
            subprocess.run(["git", "-C", str(src), "commit", "-q", "-m", "stub"], check=True)
            head_sha = subprocess.check_output(["git", "-C", str(src), "rev-parse", "HEAD"], text=True).strip()

            stub_lock = json.loads(json.dumps(lock))
            stub_lock["source_commit"] = head_sha
            stub_lock_path = tmp / "lock.json"
            stub_lock_path.write_text(json.dumps(stub_lock), encoding="utf-8")

            env = os.environ.copy()
            env["PATH"] = f"{bin_dir}:{env['PATH']}"
            res = subprocess.run(
                [
                    "sh",
                    str(SCRIPT),
                    "--lock",
                    str(stub_lock_path),
                    "--source-dir",
                    str(src),
                    "--artifact-dir",
                    str(art),
                    "--repo-root",
                    str(ROOT),
                ],
                capture_output=True,
                text=True,
                check=False,
                env=env,
            )
            patch_log = ""
            if (art / "logs" / "patch-verify.log").is_file():
                patch_log = "\n" + (art / "logs" / "patch-verify.log").read_text(encoding="utf-8")
            self.assertEqual(0, res.returncode, res.stderr + "\n" + res.stdout + patch_log)
            sums = (art / "images" / "SHA256SUMS").read_text(encoding="utf-8")
            self.assertNotIn("./", sums)
            self.assertIn("bl2-mt7981_xiaomi_wr30u_SP1_md5-1234.img", sums)
            self.assertIn("fip-mt7981_xiaomi_wr30u_SP1-Yuzhii-dhcpd-fixed-parts-multi-layout_md5-5678.bin", sums)
            report = json.loads((art / "build-report.json").read_text(encoding="utf-8"))
            self.assertEqual("candidate", report["status"])
            self.assertEqual("immortalwrt-112m", report["default_layout"])
            self.assertEqual("UNRESOLVED", report["dts_alignment_status"])


if __name__ == "__main__":
    unittest.main()
