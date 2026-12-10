"""Final-config gates for WR30U 24.10 full variant."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Wr30u24PackageTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / 'devices/wr30u/build/firmware_contract.py'
        spec = importlib.util.spec_from_file_location('wr30u_contract_test', path)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.lock = {'package_contract': {'full': {
            'required': ['CONFIG_PACKAGE_kmod-wireguard', 'CONFIG_PACKAGE_luci-app-homeproxy', 'CONFIG_PACKAGE_sing-box'],
            'excluded': ['CONFIG_PACKAGE_ruby', 'CONFIG_PACKAGE_luci-app-passwall'],
        }}}

    def test_full_requires_builtin_and_rejects_excluded_and_duplicates(self):
        good = 'CONFIG_PACKAGE_kmod-wireguard=y\nCONFIG_PACKAGE_luci-app-homeproxy=y\nCONFIG_PACKAGE_sing-box=y\n'
        self.assertEqual(self.module.audit_config(good, self.lock, 'full'), [])
        self.assertTrue(self.module.audit_config(good.replace('=y', '=m', 1), self.lock, 'full'))
        self.assertTrue(self.module.audit_config(good + 'CONFIG_PACKAGE_ruby=y\n', self.lock, 'full'))
        self.assertTrue(self.module.audit_config(good + '# CONFIG_PACKAGE_sing-box is not set\n', self.lock, 'full'))

    def test_non_full_variant_fails_closed(self):
        with self.assertRaises(ValueError):
            self.module.audit_config('', self.lock, 'base')
