import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Ax6sContractTests(unittest.TestCase):
    def test_ax6s_config_enables_smartdns_and_initramfs(self) -> None:
        text = (ROOT / "devices/ax6s/config.config").read_text(encoding="utf-8")
        for symbol in (
            "CONFIG_TARGET_ROOTFS_INITRAMFS=y",
            "CONFIG_PACKAGE_smartdns=y",
            "CONFIG_PACKAGE_luci-app-smartdns=y",
            "CONFIG_PACKAGE_luci-i18n-smartdns-zh-cn=y",
        ):
            self.assertIn(symbol, text)

    def test_ax6s_partitions_match_upstream_dts(self) -> None:
        dts = ROOT / "tests/fixtures/ax6s-upstream/mt7622-xiaomi-redmi-router-ax6s.dts"
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "common/scripts/verify-partitions.sh"),
                "--device",
                "ax6s",
                "--device-tree",
                str(dts),
            ],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_ax6s_build_plan_includes_four_roles_and_full_layers(self) -> None:
        result = subprocess.run(
            [
                "bash",
                str(ROOT / "common/scripts/build-firmware.sh"),
                "--device",
                "ax6s",
                "--source",
                "immortalwrt-25.12",
                "--variant",
                "full",
                "--allow-planned",
                "--check-only",
            ],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        plan = json.loads(result.stdout)
        roles = {role["id"] for role in plan["image"]["roles"]}
        self.assertEqual(
            {"sysupgrade", "factory", "ubi-loader", "initramfs-recovery"},
            roles,
        )
        self.assertEqual("full", plan["variant"])
        self.assertIn("devices/ax6s/config.config", plan["config_layers"])
