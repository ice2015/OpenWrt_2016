"""Image contract gates for WR30U 24.10 112M NMBM."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Wr30u24ImageTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / 'devices/wr30u/build/image_contract.py'
        spec = importlib.util.spec_from_file_location('wr30u_image_test', path)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def test_board_profile_and_partitions_match_uboot_lock(self):
        self.assertEqual(self.module.BOARD, 'xiaomi,mi-router-wr30u-112m-nmbm')
        self.assertEqual(self.module.PROFILE, 'xiaomi_mi-router-wr30u-112m-nmbm')
        uboot = json.loads((ROOT / 'devices/wr30u/uboot/uboot-source-lock.json').read_text())
        expected = [(p['label'], p['offset'], p['size']) for p in uboot['layouts']['entries']['immortalwrt-112m']['partitions']]
        self.assertEqual(self.module.PARTITIONS, expected)

    def test_oversized_or_non_ubi_factory_is_rejected(self):
        errors = self.module.audit_ubi(b'\x00' * 131072, 131072, 2048, 117440512)
        self.assertTrue(errors)
        oversized = self.module.audit_ubi(b'UBI#' + b'\x00' * (117440512 + 131072 - 4), 131072, 2048, 117440512)
        self.assertEqual(oversized, ['UBI size/alignment exceeds partition contract'])

    def test_foreign_board_metadata_is_rejected(self):
        self.assertEqual(self.module.audit_metadata({'supported_devices': ['xiaomi,mi-router-wr30u-112m-nmbm']}, self.module.BOARD), [])
        self.assertTrue(self.module.audit_metadata({'supported_devices': ['xiaomi,mi-router-wr30u-stock']}, self.module.BOARD))
