"""Apply the candidate 112M NMBM patch to actual files from the pinned official 24.10 tree."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'tests/fixtures/wr30u24-upstream'
PATCH = ROOT / 'devices/wr30u/patches/24.10/0001-wr30u-112m-nmbm.patch'
PROFILE = 'xiaomi_mi-router-wr30u-112m-nmbm'


class Wr30u24PortTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(PATCH.is_file(), '24.10 port patch missing')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tree = Path(self.temp.name)
        shutil.copytree(FIXTURE, self.tree, dirs_exist_ok=True)
        subprocess.run(['git', 'init', '--quiet', str(self.tree)], check=True)
        for args in (['--check'], []):
            result = subprocess.run(['git', '-C', str(self.tree), 'apply', *args, str(PATCH)],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_independent_profile_preserves_official_stock_profiles(self):
        path = 'target/linux/mediatek/image/filogic.mk'
        before = (FIXTURE / path).read_text()
        after = (self.tree / path).read_text()
        self.assertTrue(after.startswith(before))
        block = after[len(before):]
        self.assertIn('define Device/' + PROFILE, block)
        self.assertIn('IMAGE_SIZE := 114688k', block)
        self.assertIn('SUPPORTED_DEVICES := xiaomi,mi-router-wr30u-112m-nmbm\n', block)
        self.assertNotIn('ARTIFACT/', block)
        for field in ('KERNEL_IN_UBI := 1', 'BLOCKSIZE := 128k', 'PAGESIZE := 2048',
                      'append-ubi | check-size', 'sysupgrade-tar | append-metadata',
                      'kmod-mt7915e kmod-mt7981-firmware mt7981-wo-firmware'):
            self.assertIn(field, block)

    def test_dts_uses_nmbm_and_112m_ubi_without_touching_stock_dts(self):
        dts = (self.tree / 'target/linux/mediatek/dts/mt7981b-xiaomi-mi-router-wr30u-112m-nmbm.dts').read_text()
        self.assertIn('#include "mt7981b-xiaomi-mi-router-wr30u.dtsi"', dts)
        self.assertIn('compatible = "xiaomi,mi-router-wr30u-112m-nmbm", "mediatek,mt7981";', dts)
        self.assertIn('mediatek,nmbm;', dts)
        self.assertIn('reg = <0x600000 0x7000000>;', dts)
        for name in ('mt7981b-xiaomi-mi-router-wr30u.dtsi',
                     'mt7981b-xiaomi-mi-router-wr30u-stock.dts',
                     'mt7981b-xiaomi-mi-router-common.dtsi'):
            path = 'target/linux/mediatek/dts/' + name
            self.assertEqual((FIXTURE / path).read_bytes(), (self.tree / path).read_bytes())

    def test_new_board_gets_ports_and_bdata_mac(self):
        path = self.tree / 'target/linux/mediatek/filogic/base-files/etc/board.d/02_network'
        result = subprocess.run(['sh', '-n', str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = path.read_text()
        self.assertGreaterEqual(text.count('xiaomi,mi-router-wr30u-112m-nmbm'), 2)
        self.assertIn('mtd_get_mac_ascii Bdata ethaddr_wan', text)
