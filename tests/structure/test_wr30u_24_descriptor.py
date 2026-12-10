"""Verify WR30U 24.10 descriptor aligns with U-Boot 112M NMBM layout and only exposes full."""
import json
from pathlib import Path
import unittest
try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parents[2]


class Wr30u24DescriptorTests(unittest.TestCase):
    @unittest.skipIf(yaml is None, 'PyYAML unavailable')
    def test_descriptor_matches_uboot_112m_nmbm_and_full_only(self):
        desc = yaml.safe_load((ROOT / 'devices/wr30u/firmware-24.10.yml').read_text())
        uboot = json.loads((ROOT / 'devices/wr30u/uboot/uboot-source-lock.json').read_text())
        self.assertEqual(desc['id'], 'wr30u')
        self.assertEqual(desc['source'], 'immortalwrt-24.10')
        self.assertEqual(desc['profile'], 'xiaomi_mi-router-wr30u-112m-nmbm')
        self.assertEqual([v['id'] for v in desc['variants']], ['full'])
        self.assertEqual(
            desc['partition_contract']['partitions'],
            uboot['layouts']['entries']['immortalwrt-112m']['partitions'],
        )
        lock = json.loads((ROOT / 'devices/wr30u/firmware-24.10-lock.json').read_text())
        self.assertEqual(list(lock['package_contract'].keys()), ['full'])
        self.assertIn('CONFIG_PACKAGE_ruby', lock['package_contract']['full']['excluded'])
