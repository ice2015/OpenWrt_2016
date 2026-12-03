import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
LOCK_PATH = ROOT / "devices/wr30u/uboot/uboot-source-lock.json"
HELPER = ROOT / "devices/wr30u/build/uboot_lock.py"
SCRIPT = ROOT / "devices/wr30u/build/build-uboot.sh"


class Wr30uUbootBuildTests(unittest.TestCase):
    def run_helper(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(HELPER), *args],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        )

    def test_committed_lock_passes_check(self) -> None:
        result = self.run_helper("check", "--lock", str(LOCK_PATH))
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("xiaomi_wr30u", result.stdout)
        self.assertIn("e4cf4dc72d451dc7a86c9508390ad5a2e50743c4", result.stdout)
        self.assertIn("immortalwrt-112m", result.stdout)

    def test_stock_default_layout_and_wrong_ubi_offset_are_rejected(self) -> None:
        base_lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            stock_default = json.loads(json.dumps(base_lock))
            stock_default["layouts"]["default_label"] = "default"
            p1 = root / "stock.json"
            p1.write_text(json.dumps(stock_default), encoding="utf-8")
            r1 = self.run_helper("check", "--lock", str(p1))
            self.assertEqual(3, r1.returncode)

            wrong_offset = json.loads(json.dumps(base_lock))
            wrong_offset["layouts"]["entries"]["immortalwrt-112m"]["partitions"][-2]["offset"] = 5767168
            p2 = root / "offset.json"
            p2.write_text(json.dumps(wrong_offset), encoding="utf-8")
            r2 = self.run_helper("check", "--lock", str(p2))
            self.assertEqual(3, r2.returncode)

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
                    };
                };
                """,
                encoding="utf-8",
            )
            ok = self.run_helper("verify-source", "--lock", str(LOCK_PATH), "--source-dir", str(src))
            self.assertEqual(0, ok.returncode, ok.stderr)

            dts.write_text(
                dts.read_text(encoding="utf-8").replace("nmbm0=nmbm0", "spi-nand0=spi-nand0"),
                encoding="utf-8",
            )
            bad = self.run_helper("verify-source", "--lock", str(LOCK_PATH), "--source-dir", str(src))
            self.assertNotEqual(0, bad.returncode)

    def test_verify_config_gates_required_and_forbidden_symbols(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cfg = Path(directory) / ".config"
            cfg.write_text(
                'CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y\n'
                'CONFIG_MTK_WEB_FAILSAFE=y\n'
                'CONFIG_ENV_MTD_NAME="Nvram"\n',
                encoding="utf-8",
            )
            ok = self.run_helper("verify-config", "--lock", str(LOCK_PATH), "--config", str(cfg))
            self.assertEqual(0, ok.returncode, ok.stderr)

            cfg.write_text(
                'CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y\n'
                'CONFIG_MTK_WEB_FAILSAFE=y\n'
                'CONFIG_ENV_MTD_NAME="u-boot-env"\n',
                encoding="utf-8",
            )
            bad_env = self.run_helper("verify-config", "--lock", str(LOCK_PATH), "--config", str(cfg))
            self.assertNotEqual(0, bad_env.returncode)

            cfg.write_text(
                'CONFIG_MEDIATEK_MULTI_MTD_LAYOUT=y\n'
                'CONFIG_MTK_WEB_FAILSAFE=y\n'
                'CONFIG_ENV_MTD_NAME="Nvram"\n'
                'CONFIG_MTK_DHCPD_USE_CUSTOM_MTDPARTS=y\n',
                encoding="utf-8",
            )
            bad_custom = self.run_helper("verify-config", "--lock", str(LOCK_PATH), "--config", str(cfg))
            self.assertNotEqual(0, bad_custom.returncode)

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
        for forbidden in ("/dev/mtd", "mtd write", "nandwrite", "flash_erase"):
            self.assertNotIn(forbidden, script_text)


if __name__ == "__main__":
    unittest.main()
