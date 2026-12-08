"""The registered NX30 workflow can run official 24.10 probes, never U-Boot."""
from pathlib import Path
import unittest
try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parents[2]


class Nx30pro24ProbeWorkflowTests(unittest.TestCase):
    @unittest.skipIf(yaml is None, 'PyYAML unavailable; Actionlint still required')
    def test_official_full_build_uses_guarded_descriptor_and_not_bootloader(self):
        doc = yaml.safe_load((ROOT / '.github/workflows/build-nx30pro.yml').read_text())
        self.assertIn('official-build', doc['jobs'])
        job = doc['jobs']['official-build']
        self.assertEqual(job['strategy']['matrix']['variant'], ['base', 'full'])
        self.assertIn('inputs.official_24_10', job['if'])
        self.assertIn('!inputs.official_24_10', doc['jobs']['build']['if'])
        run = '\n'.join(str(s.get('run', '')) for s in job['steps'])
        self.assertIn('--descriptor devices/nx30pro/firmware-24.10.yml', run)
        self.assertNotIn('--probe-defconfig', run)
        self.assertNotIn('build-uboot.sh', run)

    @unittest.skipIf(yaml is None, 'PyYAML unavailable; Actionlint still required')
    def test_official_probe_is_both_variants_and_cannot_run_legacy_build(self):
        doc = yaml.safe_load((ROOT / '.github/workflows/build-nx30pro.yml').read_text())
        jobs = doc['jobs']
        self.assertIn('official-config', jobs)
        self.assertEqual(jobs['official-config']['strategy']['matrix']['variant'], ['base', 'full'])
        self.assertIn('!inputs.probe_defconfig', jobs['build']['if'])
        self.assertIn('inputs.probe_defconfig', jobs['official-config']['if'])
        self.assertEqual(jobs['official-config']['runs-on'], 'ubuntu-22.04')
        steps = jobs['official-config']['steps']
        run = '\n'.join(str(step.get('run', '')) for step in steps)
        self.assertIn('--probe-defconfig', run)
        self.assertIn('--descriptor devices/nx30pro/firmware-24.10.yml', run)
        self.assertNotIn('build-uboot.sh', run)
        uploads = [s for s in steps if str(s.get('uses', '')).startswith('actions/upload-artifact@')]
        self.assertTrue(any(s.get('if') == 'always()' for s in uploads))
