"""Apply the candidate 112M patch to actual files from the pinned official tree."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'tests/fixtures/nx30pro24-upstream'
PATCH = ROOT / 'devices/nx30pro/patches/24.10/0001-nx30pro-112m-nmbm.patch'
PROFILE = 'h3c_magic-nx30-pro-112m-nmbm'


class Nx30pro24PortTests(unittest.TestCase):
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
        self.assertIn('SUPPORTED_DEVICES := h3c,magic-nx30-pro-112m-nmbm\n', block)
        self.assertNotIn('ARTIFACT/', block)
        for field in ('KERNEL_IN_UBI := 1', 'BLOCKSIZE := 128k', 'PAGESIZE := 2048',
                      'append-ubi | check-size', 'sysupgrade-tar | append-metadata',
                      'kmod-mt7915e kmod-mt7981-firmware mt7981-wo-firmware'):
            self.assertIn(field, block)

    def test_dts_extends_nmbm_without_changing_bootloader_partitions(self):
        dts = (self.tree / 'target/linux/mediatek/dts/mt7981b-h3c-magic-nx30-pro-112m-nmbm.dts').read_text()
        self.assertIn('#include "mt7981b-h3c-magic-nx30-pro-nmbm.dts"', dts)
        self.assertIn('compatible = "h3c,magic-nx30-pro-112m-nmbm", "mediatek,mt7981";', dts)
        self.assertIn('reg = <0x0580000 0x7000000>;', dts)
        for address in ('4580000', '4b80000', '5180000', '5280000'):
            self.assertIn('/delete-node/ partition@' + address, dts)
        for name in ('mt7981b-h3c-magic-nx30-pro.dts', 'mt7981b-h3c-magic-nx30-pro-nmbm.dts'):
            path = 'target/linux/mediatek/dts/' + name
            self.assertEqual((FIXTURE / path).read_bytes(), (self.tree / path).read_bytes())

    def test_new_board_gets_ports_and_does_not_write_factory(self):
        path = self.tree / 'target/linux/mediatek/filogic/base-files/etc/board.d/02_network'
        result = subprocess.run(['sh', '-n', str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = path.read_text()
        self.assertGreaterEqual(text.count('h3c,magic-nx30-pro-112m-nmbm'), 2)
        self.assertIn('/etc/nx30pro/wan-mac', text)
        self.assertNotRegex(text, r'(?:mtd\s+write|mtd_write|fw_setenv)')
        self.assertIn('No valid provisioned WAN MAC', text)
