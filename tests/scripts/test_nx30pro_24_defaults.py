"""Run the actual service-default helper against temporary init scripts."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'devices/nx30pro/profiles/files/usr/libexec/nx30pro/defaults.sh'


class Nx30pro24DefaultsTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(HELPER.exists(), '24.10 default service helper missing')
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.init = self.root / 'init.d'
        self.init.mkdir()
        self.log = self.root / 'log'

    def service(self, name, fail=False):
        path = self.init / name
        path.write_text('#!/bin/sh\n[ "$1" = disable ] || exit 99\nprintf "%s\\n" "${0##*/}:$1" >> "$LOGFILE"\nexit ' + ('1' if fail else '0') + '\n')
        path.chmod(0o755)

    def run_helper(self):
        return subprocess.run(['sh', '-c', '. "$1"; nx30pro_disable_optional_services "$2"',
            'sh', str(HELPER), str(self.init)], env=dict(os.environ, LOGFILE=str(self.log)),
            text=True, capture_output=True)

    def test_only_optional_services_disabled_and_rerun_safe(self):
        services = ('homeproxy', 'tailscale', 'frpc', 'ddns', 'miniupnpd', 'ttyd', 'sqm', 'watchcat')
        for name in services + ('network', 'dnsmasq', 'firewall', 'dropbear'):
            self.service(name)
        for _ in range(2):
            result = self.run_helper()
            self.assertEqual(result.returncode, 0, result.stderr)
        lines = self.log.read_text().splitlines()
        self.assertEqual(lines, [name + ':disable' for name in services] * 2)

    def test_absent_full_only_services_are_allowed_in_base(self):
        result = self.run_helper()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.log.exists())

    def test_failed_disable_returns_failure_for_firstboot_retry(self):
        self.service('homeproxy', fail=True)
        result = self.run_helper()
        self.assertNotEqual(result.returncode, 0)

    def test_nonexecutable_service_fails_closed(self):
        self.service('homeproxy')
        (self.init / 'homeproxy').chmod(0o644)
        self.assertNotEqual(self.run_helper().returncode, 0)
