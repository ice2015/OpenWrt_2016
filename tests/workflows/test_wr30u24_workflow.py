"""Verify WR30U 24.10 workflow only builds full firmware and optional U-Boot (no base)."""
from pathlib import Path
import unittest
try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parents[2]


class Wr30u24WorkflowTests(unittest.TestCase):
    @unittest.skipIf(yaml is None, 'PyYAML unavailable')
    def test_workflow_dispatches_full_firmware_probe_and_uboot_without_base(self):
        doc = yaml.safe_load((ROOT / '.github/workflows/build-wr30u.yml').read_text())
        on = doc.get('on', doc.get(True, {}))
        self.assertEqual(list(on.keys()), ['workflow_dispatch'])
        inputs = on['workflow_dispatch']['inputs']
        self.assertIn('probe_defconfig', inputs)
        self.assertIn('build_uboot', inputs)

        jobs = doc['jobs']
        self.assertIn('probe-config', jobs)
        self.assertIn('build-full', jobs)
        self.assertIn('build-uboot', jobs)

        probe_run = '\n'.join(str(s.get('run', '')) for s in jobs['probe-config']['steps'])
        self.assertIn('--descriptor devices/wr30u/firmware-24.10.yml', probe_run)
        self.assertIn('--variant full', probe_run)
        self.assertIn('--probe-defconfig', probe_run)
        self.assertNotIn('--variant base', probe_run)

        build_run = '\n'.join(str(s.get('run', '')) for s in jobs['build-full']['steps'])
        self.assertIn('--descriptor devices/wr30u/firmware-24.10.yml', build_run)
        self.assertIn('--variant full', build_run)
        self.assertNotIn('--probe-defconfig', build_run)
        self.assertNotIn('--variant base', build_run)

        uboot_run = '\n'.join(str(s.get('run', '')) for s in jobs['build-uboot']['steps'])
        self.assertIn('devices/wr30u/build/build-uboot.sh', uboot_run)
        self.assertIn('devices/wr30u/uboot/uboot-source-lock.json', uboot_run)
