"""Contract tests for the V2 build framework.

The tests read the framework the way a build does: they merge configuration
fragments, read partition tables, compare a final configuration with a package
fragment and check the images of a build against the image contract.
"""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
COMMON = ROOT / "common" / "scripts"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


config_merge = load("config_merge", COMMON / "config_merge.py")
partition_contract = load("partition_contract", COMMON / "partition_contract.py")


class ConfigMergeTests(unittest.TestCase):
    def test_a_later_layer_overrides_an_earlier_one(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            common = root / "common.config"
            device = root / "device.config"
            common.write_text("CONFIG_PACKAGE_luci=y\nCONFIG_PACKAGE_dnsmasq-full=y\n")
            device.write_text("# CONFIG_PACKAGE_dnsmasq-full is not set\nCONFIG_PACKAGE_luci-ssl-openssl=y\n")

            merged = config_merge.merge([common, device])
            rendered = config_merge.render(merged)

        self.assertIn("CONFIG_PACKAGE_luci=y", rendered)
        self.assertIn("CONFIG_PACKAGE_luci-ssl-openssl=y", rendered)
        self.assertNotIn("CONFIG_PACKAGE_dnsmasq-full=y", rendered)
        self.assertIn("# CONFIG_PACKAGE_dnsmasq-full is not set", rendered)

    def test_package_symbols_with_a_hyphen_survive(self):
        """luci-ssl-openssl is a normal symbol; a reader that drops it is wrong."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fragment = root / "fragment.config"
            fragment.write_text(
                "CONFIG_PACKAGE_luci-ssl-openssl=y\n"
                "CONFIG_PACKAGE_luci-i18n-base-zh-cn=y\n"
                "# CONFIG_PACKAGE_tcpdump is not set\n"
            )

            rendered = config_merge.render(config_merge.merge([fragment]))

        self.assertIn("CONFIG_PACKAGE_luci-ssl-openssl=y", rendered)
        self.assertIn("CONFIG_PACKAGE_luci-i18n-base-zh-cn=y", rendered)
        self.assertIn("# CONFIG_PACKAGE_tcpdump is not set", rendered)

    def test_a_line_that_is_not_a_config_line_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            fragment = Path(directory) / "fragment.config"
            fragment.write_text("this is not a config line\n")

            with self.assertRaises(config_merge.MergeError):
                config_merge.merge([fragment])


class PartitionContractTests(unittest.TestCase):
    def test_reads_a_fixed_partition_device_tree(self):
        tree = """
        &nand {
            partitions {
                partition@0 {
                    label = "BL2";
                    reg = <0x0000000 0x0100000>;
                };
                partition@100000 {
                    label = "u-boot-env";
                    reg = <0x0100000 0x0080000>;
                };
            };
        };
        """

        partitions = partition_contract.parse_device_tree(tree)

        self.assertEqual(
            [("BL2", 0, 1048576), ("u-boot-env", 1048576, 524288)],
            [partition.as_tuple() for partition in partitions],
        )

    def test_reads_fixed_partitions_with_nested_subnodes(self):
        tree = """
        partitions {
            factory: partition@1c0000 {
                label = "factory";
                reg = <0x1c0000 0x80000>;
                nvmem-layout {
                    macaddr_factory_4: macaddr@4 {
                        reg = <0x4 0x6>;
                    };
                };
            };
            partition@340000 {
                label = "ubi";
                reg = <0x340000 0x7280000>;
                volumes {
                    ubi_rootfs: ubi-volume-fit {
                        volname = "fit";
                    };
                };
            };
        };
        """

        partitions = partition_contract.parse_device_tree(tree)

        self.assertEqual(
            [("factory", 0x1C0000, 0x80000), ("ubi", 0x340000, 0x7280000)],
            [partition.as_tuple() for partition in partitions],
        )

    def test_reads_an_mtdparts_string(self):
        parts = "nmbm0:1024k(bl2),512k(u-boot-env),2048k(Factory),256k(bdinfo),2048k(fip),114688k(ubi)"

        partitions = partition_contract.parse_mtdparts(parts)

        self.assertEqual("bl2", partitions[0].label)
        self.assertEqual(0, partitions[0].offset)
        self.assertEqual(1048576, partitions[0].size)
        self.assertEqual(6029312, partitions[-1].offset)
        self.assertEqual(117440512, partitions[-1].size)

    def test_a_different_layout_is_reported(self):
        expected = [partition_contract.Partition("ubi", 0, 117440512)]
        actual = [partition_contract.Partition("ubi", 0, 67108864)]

        errors = partition_contract.compare(expected, actual)

        self.assertEqual(1, len(errors))
        self.assertIn("is not the contract", errors[0])

    def test_overlapping_partitions_are_reported(self):
        expected = [
            partition_contract.Partition("a", 0, 1024),
            partition_contract.Partition("b", 512, 1024),
        ]

        errors = partition_contract.compare(expected, expected)

        self.assertTrue(any("overlaps" in error for error in errors), errors)


class VerificationScriptTests(unittest.TestCase):
    def run_script(self, name, *arguments):
        return subprocess.run(
            ["bash", str(COMMON / name), *arguments],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_package_verification_accepts_a_matching_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / ".config"
            fragment = root / "fragment.config"
            config.write_text(
                "CONFIG_PACKAGE_luci=y\n"
                "CONFIG_PACKAGE_luci-ssl-openssl=y\n"
                "# CONFIG_PACKAGE_dnsmasq is not set\n"
            )
            fragment.write_text(
                "CONFIG_PACKAGE_luci=y\n"
                "CONFIG_PACKAGE_luci-ssl-openssl=y\n"
                "# CONFIG_PACKAGE_dnsmasq is not set\n"
            )

            result = self.run_script(
                "verify-packages.sh", "--config", str(config), "--fragment", str(fragment)
            )

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_package_verification_reports_a_missing_symbol(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / ".config"
            fragment = root / "fragment.config"
            config.write_text("CONFIG_PACKAGE_luci=y\n")
            fragment.write_text("CONFIG_PACKAGE_luci=y\nCONFIG_PACKAGE_sing-box=y\n")

            result = self.run_script(
                "verify-packages.sh", "--config", str(config), "--fragment", str(fragment)
            )

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("sing-box", result.stderr)

    def test_package_verification_refuses_two_exclusive_variants(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / ".config"
            fragment = root / "fragment.config"
            config.write_text(
                "CONFIG_PACKAGE_dnsmasq=y\nCONFIG_PACKAGE_dnsmasq-full=y\n"
            )
            fragment.write_text("CONFIG_PACKAGE_dnsmasq-full=y\n")

            result = self.run_script(
                "verify-packages.sh", "--config", str(config), "--fragment", str(fragment)
            )

        self.assertEqual(1, result.returncode)
        self.assertIn("dnsmasq", result.stderr)

    def test_partition_verification_accepts_the_contract_of_a_device(self):
        with tempfile.TemporaryDirectory() as directory:
            table = Path(directory) / "table.mtdparts"
            table.write_text(
                "nmbm0:1024k(bl2),512k(u-boot-env),2048k(Factory),"
                "256k(bdinfo),2048k(fip),114688k(ubi)\n"
            )

            result = self.run_script(
                "verify-partitions.sh", "--device", "tr3000", "--table", str(table)
            )

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_partition_verification_refuses_a_different_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            table = Path(directory) / "table.mtdparts"
            table.write_text(
                "nmbm0:1024k(bl2),512k(u-boot-env),2048k(Factory),"
                "256k(bdinfo),2048k(fip),65536k(ubi)\n"
            )

            result = self.run_script(
                "verify-partitions.sh", "--device", "tr3000", "--table", str(table)
            )

        self.assertEqual(1, result.returncode)
        self.assertIn("contract", result.stderr)

    def test_image_verification_refuses_a_missing_role(self):
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory)
            images.joinpath("some-image.bin").write_bytes(b"x")

            result = self.run_script(
                "verify-images.sh", "--device", "nx30pro", "--image-dir", str(images)
            )

        self.assertEqual(1, result.returncode)
        self.assertIn("factory", result.stderr)

    def test_image_verification_requires_sysupgrade_itb_for_ax6s(self):
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory)
            images.joinpath("ax6s-ubi-loader.itb").write_bytes(b"u")
            images.joinpath("ax6s-factory.bin").write_bytes(b"f")
            images.joinpath("ax6s-initramfs-recovery.itb").write_bytes(b"r")
            images.joinpath("SHA256SUMS").write_text(
                "0" * 64 + "  ax6s-ubi-loader.itb\n"
                + "0" * 64 + "  ax6s-factory.bin\n"
                + "0" * 64 + "  ax6s-initramfs-recovery.itb\n",
                encoding="utf-8",
            )

            result = self.run_script(
                "verify-images.sh", "--device", "ax6s", "--image-dir", str(images)
            )

        self.assertEqual(1, result.returncode)
        self.assertIn("sysupgrade", result.stderr)

    def test_image_verification_requires_and_bounds_ubi_loader_for_ax6s(self):
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory)
            images.joinpath("ax6s-sysupgrade.itb").write_bytes(b"s")
            images.joinpath("ax6s-factory.bin").write_bytes(b"f")
            images.joinpath("ax6s-initramfs-recovery.itb").write_bytes(b"r")
            images.joinpath("SHA256SUMS").write_text(
                "0" * 64 + "  ax6s-sysupgrade.itb\n"
                + "0" * 64 + "  ax6s-factory.bin\n"
                + "0" * 64 + "  ax6s-initramfs-recovery.itb\n",
                encoding="utf-8",
            )

            missing = self.run_script(
                "verify-images.sh", "--device", "ax6s", "--image-dir", str(images)
            )
            self.assertEqual(1, missing.returncode)
            self.assertIn("ubi-loader", missing.stderr)

            images.joinpath("ax6s-ubi-loader.itb").write_bytes(b"u" * 524289)
            images.joinpath("SHA256SUMS").write_text(
                "0" * 64 + "  ax6s-sysupgrade.itb\n"
                + "0" * 64 + "  ax6s-factory.bin\n"
                + "0" * 64 + "  ax6s-initramfs-recovery.itb\n"
                + "0" * 64 + "  ax6s-ubi-loader.itb\n",
                encoding="utf-8",
            )

            oversized = self.run_script(
                "verify-images.sh", "--device", "ax6s", "--image-dir", str(images)
            )
            self.assertEqual(1, oversized.returncode)
            self.assertIn("524289", oversized.stderr)

            images.joinpath("ax6s-ubi-loader.itb").write_bytes(b"u" * 524288)
            valid = self.run_script(
                "verify-images.sh", "--device", "ax6s", "--image-dir", str(images)
            )
            self.assertEqual(0, valid.returncode, valid.stdout + valid.stderr)

    def test_image_verification_requires_initramfs_recovery_itb_for_ax6s(self):
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory)
            images.joinpath("ax6s-sysupgrade.itb").write_bytes(b"s")
            images.joinpath("ax6s-factory.bin").write_bytes(b"f")
            images.joinpath("ax6s-ubi-loader.itb").write_bytes(b"u")
            images.joinpath("SHA256SUMS").write_text(
                "0" * 64 + "  ax6s-sysupgrade.itb\n"
                + "0" * 64 + "  ax6s-factory.bin\n"
                + "0" * 64 + "  ax6s-ubi-loader.itb\n",
                encoding="utf-8",
            )

            result = self.run_script(
                "verify-images.sh", "--device", "ax6s", "--image-dir", str(images)
            )

        self.assertEqual(1, result.returncode)
        self.assertIn("initramfs-recovery", result.stderr)

    def test_image_verification_requires_sysupgrade_itb_for_wr30u(self):
        with tempfile.TemporaryDirectory() as directory:
            images = Path(directory)
            images.joinpath("wr30u-initramfs-recovery.itb").write_bytes(b"r")
            images.joinpath("wr30u-preloader.bin").write_bytes(b"p")
            images.joinpath("SHA256SUMS").write_text(
                "0" * 64 + "  wr30u-initramfs-recovery.itb\n"
                + "0" * 64 + "  wr30u-preloader.bin\n",
                encoding="utf-8",
            )

            result = self.run_script(
                "verify-images.sh", "--device", "wr30u", "--image-dir", str(images)
            )

        self.assertEqual(1, result.returncode)
        self.assertIn("sysupgrade", result.stderr)


class BuildPlanTests(unittest.TestCase):
    def test_the_plan_of_a_ready_target_resolves(self):
        result = subprocess.run(
            [
                "bash",
                str(COMMON / "build-firmware.sh"),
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
        self.assertEqual("ax6s", plan["device"])
        self.assertEqual("xiaomi_redmi-router-ax6s", plan["profile"])
        self.assertEqual(
            "b1088b5661bf257b3e89f8537df906a67b8e7289", plan["revision"]
        )
        self.assertIn("configs/common/packages/full.config", plan["config_layers"])
        self.assertIn("configs/common/packages/sources/immortalwrt-25.12.config", plan["config_layers"])
        self.assertIn("devices/ax6s/config.config", plan["config_layers"])

    def test_ax6s_rejects_old_source_24_10(self):
        result = subprocess.run(
            [
                "bash",
                str(COMMON / "build-firmware.sh"),
                "--device",
                "ax6s",
                "--source",
                "immortalwrt-24.10",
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

        self.assertEqual(3, result.returncode)
        self.assertIn("immortalwrt-25.12", result.stderr)

    def test_wr30u_25_12_plan_resolves(self):
        result = subprocess.run(
            [
                "bash",
                str(COMMON / "build-firmware.sh"),
                "--device",
                "wr30u",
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
        self.assertEqual("wr30u", plan["device"])
        self.assertEqual("xiaomi_mi-router-wr30u-ubootmod", plan["profile"])
        self.assertEqual(
            "b1088b5661bf257b3e89f8537df906a67b8e7289", plan["revision"]
        )
        self.assertIn("configs/common/packages/sources/immortalwrt-25.12.config", plan["config_layers"])

    def test_wr30u_rejects_wrong_source_24_10(self):
        result = subprocess.run(
            [
                "bash",
                str(COMMON / "build-firmware.sh"),
                "--device",
                "wr30u",
                "--source",
                "immortalwrt-24.10",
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

        self.assertEqual(3, result.returncode)
        self.assertIn("immortalwrt-25.12", result.stderr)

    def test_a_planned_device_needs_the_explicit_flag(self):
        result = subprocess.run(
            [
                "bash",
                str(COMMON / "build-firmware.sh"),
                "--device",
                "ax6s",
                "--source",
                "immortalwrt-25.12",
                "--variant",
                "full",
                "--check-only",
            ],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        )

        self.assertEqual(3, result.returncode)
        self.assertIn("--allow-planned", result.stderr)


if __name__ == "__main__":
    unittest.main()
