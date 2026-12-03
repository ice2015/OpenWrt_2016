"""Contract tests for the V2 catalogs.

The catalogs are the facts of the build: a pinned source version, a device
description, the layers that connect them and the boot loader lock of a device.
These tests keep the facts of one place from contradicting another.
"""

import json
from pathlib import Path
import re
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import device_catalog, source_catalog  # noqa: E402


COMMIT = re.compile(r"^[0-9a-f]{40}$")


class SourceCatalogTests(unittest.TestCase):
    def setUp(self):
        self.sources = source_catalog.load_catalog(ROOT)
        self.by_id = {source.id: source for source in self.sources}

    def test_the_catalog_is_valid(self):
        self.assertEqual([], source_catalog.validate_catalog(self.sources, ROOT))

    def test_every_source_pins_a_commit_and_its_feeds(self):
        for source in self.sources:
            with self.subTest(source=source.id):
                self.assertTrue(COMMIT.match(source.revision), source.revision)
                self.assertTrue(source.feeds)
                for feed in source.feeds:
                    self.assertTrue(COMMIT.match(feed.revision), feed.revision)
                    self.assertTrue(feed.repository.startswith("https://"))

    def test_the_primary_source_is_pinned(self):
        for identifier in ("immortalwrt-24.10", "immortalwrt-25.12"):
            with self.subTest(source=identifier):
                self.assertEqual("pinned", self.by_id[identifier].status)

    def test_the_device_fork_takes_its_facts_from_the_device_lock(self):
        source = self.by_id["immortalwrt-mt798x"]
        lock = json.loads((ROOT / "devices/nx30pro/source-lock.json").read_text(encoding="utf-8"))

        self.assertEqual("devices/nx30pro/source-lock.json", source.lock)
        self.assertEqual(lock["source"]["revision"], source.revision)
        self.assertEqual(lock["source"]["repository"], source.repository)
        self.assertEqual(lock["source"]["kernel"], source.kernel)

    def test_the_tr3000_source_takes_its_feeds_from_the_device_lock(self):
        source = self.by_id["immortalwrt-mt798x-6.6-tr3000"]
        lock = (ROOT / "devices/tr3000/lite/feeds.lock").read_text(encoding="utf-8")

        self.assertEqual("devices/tr3000/lite/feeds.lock", source.feeds_lock)
        for feed in source.feeds:
            self.assertIn(feed.revision, lock)
            self.assertIn(feed.repository, lock)

    def test_the_tr3000_variants_share_one_feed_lock(self):
        lite = (ROOT / "devices/tr3000/lite/feeds.lock").read_text(encoding="utf-8")
        full = (ROOT / "devices/tr3000/full/feeds.lock").read_text(encoding="utf-8")

        self.assertEqual(lite, full)

    def test_the_tr3000_boot_loader_lock_matches_the_workflow(self):
        lock = json.loads(
            (ROOT / "devices/tr3000/uboot/uboot-source-lock.json").read_text(encoding="utf-8")
        )
        workflow = (ROOT / ".github/workflows/build-uboot.yml").read_text(encoding="utf-8")

        self.assertIn(lock["source"]["commit"], workflow)


class DeviceCatalogTests(unittest.TestCase):
    def setUp(self):
        self.devices = device_catalog.load_catalog(ROOT)
        self.by_id = {device.id: device for device in self.devices}

    def test_the_catalog_is_valid(self):
        source_ids = [source.id for source in source_catalog.load_catalog(ROOT)]
        self.assertEqual(
            [], device_catalog.validate_catalog(self.devices, ROOT, source_ids)
        )

    def test_every_device_names_a_registered_source(self):
        source_ids = {source.id for source in source_catalog.load_catalog(ROOT)}
        for device in self.devices:
            with self.subTest(device=device.id):
                self.assertIn(device.source, source_ids)

    def test_the_verification_status_and_the_build_readiness_are_separate(self):
        self.assertEqual("verified", self.by_id["tr3000"].status)
        self.assertTrue(self.by_id["tr3000"].build_ready)
        self.assertEqual("candidate", self.by_id["nx30pro"].status)
        self.assertTrue(self.by_id["nx30pro"].build_ready)
        self.assertEqual("planned", self.by_id["ax6s"].status)
        self.assertTrue(self.by_id["ax6s"].build_ready)
        self.assertEqual("planned", self.by_id["wr30u"].status)
        self.assertTrue(self.by_id["wr30u"].build_ready)
        self.assertEqual("immortalwrt-25.12", self.by_id["wr30u"].source)

    def test_the_partition_contracts_are_not_copied_from_another_device(self):
        nx30pro = {
            (partition["label"], partition["offset"], partition["size"])
            for partition in self.by_id["nx30pro"].partition_contract["partitions"]
        }
        tr3000 = {
            (partition["label"], partition["offset"], partition["size"])
            for partition in self.by_id["tr3000"].partition_contract["partitions"]
        }
        wr30u = {
            (partition["label"], partition["offset"], partition["size"])
            for partition in self.by_id["wr30u"].partition_contract["partitions"]
        }

        self.assertIn(("ubi", 5767168, 117440512), nx30pro)
        self.assertIn(("ubi", 6029312, 117440512), tr3000)
        self.assertIn(("ubi", 6291456, 117440512), wr30u)
        self.assertNotEqual(nx30pro, tr3000)
        self.assertNotEqual(wr30u, tr3000)
        self.assertNotEqual(wr30u, nx30pro)

    def test_a_device_may_only_reference_its_own_layers(self):
        for device in self.devices:
            for field, layers in device.layers.items():
                for layer in layers:
                    with self.subTest(device=device.id, field=field):
                        parts = Path(layer).parts
                        if len(parts) >= 2 and parts[0] == "devices":
                            self.assertEqual(device.id, parts[1])

    def test_the_nx30pro_descriptor_keeps_the_locked_image_rules(self):
        lock = json.loads(
            (ROOT / "devices/nx30pro/source-lock.json").read_text(encoding="utf-8")
        )
        roles = {
            role["id"]: role for role in self.by_id["nx30pro"].image["roles"]
        }

        self.assertEqual(lock["image"]["factory_rule"], roles["factory"]["rule"])
        self.assertEqual(lock["image"]["sysupgrade_rule"], roles["sysupgrade"]["rule"])
        self.assertEqual(
            lock["image"]["image_size_kib"], self.by_id["nx30pro"].image["image_size_kib"]
        )


class PackageSetTests(unittest.TestCase):
    def test_the_full_set_covers_the_requirement_list(self):
        full = (ROOT / "configs/common/packages/full.config").read_text(encoding="utf-8")

        for symbol in (
            "CONFIG_PACKAGE_luci=y",
            "CONFIG_PACKAGE_luci-ssl-openssl=y",
            "CONFIG_PACKAGE_luci-i18n-base-zh-cn=y",
            "CONFIG_PACKAGE_luci-theme-argon=y",
            "CONFIG_PACKAGE_luci-app-homeproxy=y",
            "CONFIG_PACKAGE_sing-box=y",
            "CONFIG_PACKAGE_kmod-wireguard=y",
            "CONFIG_PACKAGE_wireguard-tools=y",
            "CONFIG_PACKAGE_luci-proto-wireguard=y",
            "CONFIG_PACKAGE_tailscale=y",
            "CONFIG_PACKAGE_frpc=y",
            "CONFIG_PACKAGE_ddns-scripts=y",
            "CONFIG_PACKAGE_ddns-scripts-cloudflare=y",
            "CONFIG_PACKAGE_dnsmasq-full=y",
            "CONFIG_PACKAGE_sqm-scripts=y",
            "CONFIG_PACKAGE_nlbwmon=y",
            "CONFIG_PACKAGE_luci-app-wol=y",
            "CONFIG_PACKAGE_ttyd=y",
            "CONFIG_PACKAGE_openssh-sftp-server=y",
            "CONFIG_PACKAGE_tcpdump-mini=y",
            "CONFIG_PACKAGE_iperf3=y",
            "CONFIG_PACKAGE_mtr-nojson=y",
        ):
            with self.subTest(symbol=symbol):
                self.assertIn(symbol, full)

    def test_the_excluded_packages_stay_out_of_the_default_sets(self):
        for name in ("base.config", "lite.config", "full.config"):
            text = (ROOT / "configs/common/packages" / name).read_text(encoding="utf-8")
            for symbol in (
                "CONFIG_PACKAGE_dockerd=y",
                "CONFIG_PACKAGE_docker=y",
                "CONFIG_PACKAGE_luci-app-docker=y",
                "CONFIG_PACKAGE_luci-app-openclash=y",
                "CONFIG_PACKAGE_luci-app-passwall2=y",
                "CONFIG_PACKAGE_luci-app-adguardhome=y",
            ):
                with self.subTest(set=name, symbol=symbol):
                    self.assertNotIn(symbol, text)

    def test_the_mutually_exclusive_variants_are_excluded(self):
        for name in ("base.config", "lite.config", "full.config"):
            text = (ROOT / "configs/common/packages" / name).read_text(encoding="utf-8")
            with self.subTest(set=name):
                self.assertIn("# CONFIG_PACKAGE_dnsmasq is not set", text)
        for name in ("lite.config", "full.config"):
            text = (ROOT / "configs/common/packages" / name).read_text(encoding="utf-8")
            with self.subTest(set=name):
                self.assertIn("CONFIG_PACKAGE_tcpdump-mini=y", text)
                self.assertIn("# CONFIG_PACKAGE_tcpdump is not set", text)

    def test_the_ruby_exclusion_keeps_the_build_inside_the_runner_limit(self):
        for name in ("base.config", "lite.config", "full.config"):
            text = (ROOT / "configs/common/packages" / name).read_text(encoding="utf-8")
            with self.subTest(set=name):
                self.assertIn("# CONFIG_PACKAGE_ruby is not set", text)
                self.assertIn("# CONFIG_PACKAGE_libruby is not set", text)


if __name__ == "__main__":
    unittest.main()
