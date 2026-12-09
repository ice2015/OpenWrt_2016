"""Only the selected device's system images belong in candidate artifacts."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ImageCollectionTests(unittest.TestCase):
    def test_device_contract_does_not_collect_ram_bl2_helpers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / 'source/bin/targets/mediatek/filogic'
            target.mkdir(parents=True)
            artifact = root / 'artifact'
            (artifact / 'images').mkdir(parents=True)
            profile = 'h3c_magic-nx30-pro-112m-nmbm'
            names = [f'immortalwrt-{profile}-{suffix}' for suffix in
                     ('squashfs-factory.bin', 'squashfs-sysupgrade.bin', 'initramfs-kernel.bin')]
            for name in names + ['mt7981-ram-ddr3-bl2.bin', 'mt7988-ram-ddr4-bl2.bin', 'foreign-sysupgrade.bin']:
                (target / name).write_bytes(b'fixture')
            script = (ROOT / 'common/scripts/build-firmware.sh').read_text()
            start = script.index('TARGET_DIR="$SOURCE_DIR/bin/targets/')
            end = script.index('framework_write_checksums', start)
            result = subprocess.run(['bash', '-c', 'set -Eeuo pipefail\n'
                'framework_die() { exit 2; }; plan_value() { echo contract.py; }\n' + script[start:end]],
                env=dict(os.environ, SOURCE_DIR=str(root/'source'), TARGET='mediatek', SUBTARGET='filogic',
                         ARTIFACT_DIR=str(artifact), PROFILE=profile), text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(sorted(p.name for p in (artifact/'images').iterdir()), sorted(names))
