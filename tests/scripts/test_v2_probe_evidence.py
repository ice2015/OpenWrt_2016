"""Exercise actual probe publication shell code without fetching firmware sources."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ProbeEvidenceTests(unittest.TestCase):
    def run_probe_publication(self, overlays):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        source = root / 'source'
        artifact = root / 'artifact'
        source.mkdir()
        (source / '.config').write_text('CONFIG_TARGET_mediatek=y\n')
        (artifact / 'logs').mkdir(parents=True)
        (artifact / 'logs/build-plan.json').write_text('{}\n')
        for i, name in enumerate(overlays):
            path = root / name
            path.mkdir()
            (path / f'overlay-{i}').write_text(name)
        script = (ROOT / 'common/scripts/build-firmware.sh').read_text()
        start = script.index('while IFS= read -r overlay; do')
        end = script.index('# Stage 5 and 6:', start)
        env = dict(os.environ, PLAN=json.dumps({'overlay_layers': overlays}),
                   PROJECT_ROOT=str(root), SOURCE_DIR=str(source), ARTIFACT_DIR=str(artifact),
                   PYTHON_BIN=sys.executable, PROBE='1', VARIANT='full')
        result = subprocess.run(['bash', '-c', 'set -Eeuo pipefail\n' +
            'framework_die() { echo "$*" >&2; exit 2; }\n' + script[start:end] +
            '\nexit 99\n'], env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return source, artifact

    def test_report_is_valid_json_and_stops_before_compile(self):
        _, artifact = self.run_probe_publication([])
        self.assertEqual(json.loads((artifact / 'probe/report.json').read_text()),
                         {'status': 'config-only-not-built', 'variant': 'full'})

    def test_multiple_overlay_layers_are_copied_separately(self):
        source, _ = self.run_probe_publication(['first', 'second'])
        self.assertEqual((source / 'files/overlay-0').read_text(), 'first')
        self.assertEqual((source / 'files/overlay-1').read_text(), 'second')
