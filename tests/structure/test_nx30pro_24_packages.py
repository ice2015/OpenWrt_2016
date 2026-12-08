"""Final-config gates for NX30 Pro; synthetic configs are not defconfig proof."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Nx30pro24PackageTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / 'devices/nx30pro/build/firmware_contract.py'
        self.assertTrue(path.exists(), '24.10 final-config auditor missing')
        spec = importlib.util.spec_from_file_location('nx30_contract_test', path)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.lock = {'package_contract': {'base': {
            'required': ['CONFIG_PACKAGE_kmod-wireguard', 'CONFIG_PACKAGE_wireguard-tools',
                         'CONFIG_PACKAGE_luci-proto-wireguard'],
            'excluded': ['CONFIG_PACKAGE_luci-app-homeproxy']}, 'full': {
            'required': ['CONFIG_PACKAGE_kmod-wireguard', 'CONFIG_PACKAGE_wireguard-tools',
                         'CONFIG_PACKAGE_luci-proto-wireguard', 'CONFIG_PACKAGE_luci-app-homeproxy',
                         'CONFIG_PACKAGE_sing-box', 'CONFIG_PACKAGE_udp2raw'],
            'excluded': ['CONFIG_PACKAGE_luci-app-passwall', 'CONFIG_PACKAGE_luci-app-passwall2']}}}

    def config(self, variant):
        return '\n'.join(s + '=y' for s in self.lock['package_contract'][variant]['required'])

    def test_wireguard_required_in_base_and_full(self):
        for variant in ('base', 'full'):
            good = self.config(variant)
            self.assertEqual(self.module.audit_config(good, self.lock, variant), [])
            for name in ('kmod-wireguard', 'wireguard-tools', 'luci-proto-wireguard'):
                with self.subTest(variant=variant, package=name):
                    bad = good.replace(f'CONFIG_PACKAGE_{name}=y', f'CONFIG_PACKAGE_{name}=m')
                    self.assertTrue(self.module.audit_config(bad, self.lock, variant))

    def test_full_requires_homeproxy_singbox_and_udp2raw(self):
        for name in ('luci-app-homeproxy', 'sing-box', 'udp2raw'):
            bad = self.config('full').replace(f'CONFIG_PACKAGE_{name}=y', '')
            self.assertTrue(self.module.audit_config(bad, self.lock, 'full'))

    def test_base_excludes_full_package_and_full_excludes_passwall(self):
        self.assertTrue(self.module.audit_config(self.config('base') + '\nCONFIG_PACKAGE_luci-app-homeproxy=y', self.lock, 'base'))
        for value in ('y', 'm'):
            self.assertTrue(self.module.audit_config(self.config('full') + '\nCONFIG_PACKAGE_luci-app-passwall=' + value, self.lock, 'full'))

    def test_duplicate_conflicts_and_unknown_variant_fail_closed(self):
        text = self.config('full') + '\n# CONFIG_PACKAGE_kmod-wireguard is not set'
        self.assertTrue(self.module.audit_config(text, self.lock, 'full'))
        with self.assertRaises(ValueError): self.module.audit_config('', self.lock, 'both')
        with self.assertRaises(ValueError): self.module.audit_config('', {}, 'full')

    def test_legacy_54_actual_final_config_cannot_satisfy_full_contract(self):
        lock = json.loads((ROOT / 'devices/nx30pro/profiles/package-contract.json').read_text())
        # Use committed authentic relevant lines, not an ignored local artifact.
        old = (ROOT / 'tests/fixtures/nx30pro24-legacy54-final.config').read_text()
        errors = self.module.audit_config(old, lock, 'full')
        self.assertTrue(any('CONFIG_PACKAGE_kmod-wireguard must be built-in' in e for e in errors))
        self.assertTrue(any('CONFIG_PACKAGE_luci-app-passwall must be excluded' in e for e in errors))

    def test_profiles_match_device_package_contract(self):
        spec = importlib.util.spec_from_file_location('nx30_config_merge', ROOT / 'common/scripts/config_merge.py')
        merge = importlib.util.module_from_spec(spec)
        import sys
        sys.modules[spec.name] = merge
        spec.loader.exec_module(merge)
        profiles = ROOT / 'devices/nx30pro/profiles'
        lock = json.loads((profiles / 'package-contract.json').read_text())
        for variant in ('base', 'full'):
            paths = [profiles / 'base.config']
            if variant == 'full': paths.append(profiles / 'full.config')
            seed = merge.render(merge.merge(paths))
            self.assertEqual(self.module.audit_config(seed, lock, variant), [])
            for name in ('kmod-wireguard', 'wireguard-tools', 'luci-proto-wireguard'):
                self.assertIn(f'CONFIG_PACKAGE_{name}=y', seed)
