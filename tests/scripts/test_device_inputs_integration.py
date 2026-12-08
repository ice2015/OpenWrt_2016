"""Exercise real matrix and Bash plan consumers with isolated device inputs."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DeviceInputConsumerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for directory in ('common', 'tools', 'sources', 'devices', 'manifests', 'configs', 'docs'):
            shutil.copytree(ROOT / directory, self.root / directory,
                            ignore=shutil.ignore_patterns('__pycache__'))
        device = self.root / 'devices/nx30pro/device.yml'
        device.write_text(device.read_text().replace('  driver: device-specific',
                          '  firmware_lock: devices/nx30pro/override.json\n  driver: device-specific'))
        self.lock = json.loads((self.root / 'devices/nx30pro/source-lock.json').read_text())
        self.lock['feeds'][0]['revision'] = 'c' * 40
        self.save()
        self.env = dict(os.environ, PYTHON=sys.executable)

    def save(self):
        (self.root / 'devices/nx30pro/override.json').write_text(json.dumps(self.lock))

    def run_plan(self):
        return subprocess.run(['bash', str(self.root / 'common/scripts/build-firmware.sh'),
            '--device', 'nx30pro', '--source', 'immortalwrt-mt798x', '--variant', 'full',
            '--check-only'], text=True, capture_output=True, env=self.env)

    def run_matrix(self, target='firmware'):
        return subprocess.run([sys.executable, str(self.root / 'common/scripts/matrix.py'),
            '--device', 'nx30pro', '--source', 'immortalwrt-mt798x', '--variant', 'full',
            '--target', target], text=True, capture_output=True, env=self.env)

    def test_candidate_descriptor_and_probe_plan_are_explicit(self):
        original = self.root / 'devices/nx30pro/device.yml'
        candidate = original.with_name('firmware-candidate.yml')
        candidate.write_text(original.read_text())
        result = subprocess.run(['bash', str(self.root / 'common/scripts/build-firmware.sh'),
            '--device', 'nx30pro', '--descriptor', 'devices/nx30pro/firmware-candidate.yml',
            '--source', 'immortalwrt-mt798x', '--variant', 'full', '--probe-defconfig', '--check-only'],
            text=True, capture_output=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertTrue(plan['probe_defconfig'])
        self.assertEqual(plan['feeds'][0]['revision'], 'c' * 40)

    def test_plan_consumes_override_without_mutating_source_catalog(self):
        result = self.run_plan()
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan['feeds'][0]['revision'], 'c' * 40)
        self.assertRegex(plan['input_digest'], '^[a-f0-9]{64}$')
        original = json.loads((self.root / 'devices/nx30pro/source-lock.json').read_text())
        self.assertNotEqual(original['feeds'][0]['revision'], 'c' * 40)

    def test_feed_pin_changes_firmware_cache_but_not_uboot_cache(self):
        first = self.run_matrix('firmware-and-uboot')
        self.assertEqual(first.returncode, 0, first.stderr)
        first = json.loads(first.stdout)['include']
        self.lock['feeds'][0]['revision'] = 'd' * 40
        self.save()
        second = self.run_matrix('firmware-and-uboot')
        self.assertEqual(second.returncode, 0, second.stderr)
        second = json.loads(second.stdout)['include']
        self.assertNotEqual(first[0]['cache_key'], second[0]['cache_key'])
        self.assertEqual(first[1]['cache_key'], second[1]['cache_key'])

    def test_actual_feed_checkouts_use_override_commits(self):
        # Map HTTPS identities to temporary local Git repositories. Git itself
        # still performs every clone/fetch/checkout; nothing contacts the web.
        config = self.root / 'isolated-gitconfig'
        config.write_text('')
        self.env['GIT_CONFIG_GLOBAL'] = str(config)
        self.env['GIT_CONFIG_NOSYSTEM'] = '1'
        self.env['GIT_ALLOW_PROTOCOL'] = 'file'

        def git(*args):
            return subprocess.check_output(['git', *args], text=True, env=self.env,
                                           stderr=subprocess.DEVNULL).strip()

        def repository(name, url):
            path = self.root / ('local-' + name)
            path.mkdir()
            git('-C', str(path), 'init', '--quiet')
            (path / 'marker').write_text('old')
            git('-C', str(path), 'add', '.')
            git('-C', str(path), '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                'commit', '--quiet', '-m', 'old')
            old = git('-C', str(path), 'rev-parse', 'HEAD')
            (path / 'marker').write_text('new')
            git('-C', str(path), 'add', '.')
            git('-C', str(path), '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                'commit', '--quiet', '-m', 'new')
            new = git('-C', str(path), 'rev-parse', 'HEAD')
            git('config', '--file', str(config), f'url.{path}.insteadOf', url)
            return old, new

        source_lock = self.root / 'devices/nx30pro/source-lock.json'
        original = json.loads(source_lock.read_text())
        _, revision = repository('source', self.lock['source']['repository'])
        original['source']['revision'] = revision
        self.lock['source']['revision'] = revision
        for old_feed, new_feed in zip(original['feeds'], self.lock['feeds']):
            old, new = repository(new_feed['id'], new_feed['repository'])
            old_feed['revision'] = old
            new_feed['revision'] = new
        source_lock.write_text(json.dumps(original))
        self.save()
        artifact = self.root / 'artifact'
        feeds = self.root / 'feed-checkouts'
        source = self.root / 'source-checkout'
        result = subprocess.run(['bash', str(self.root / 'common/scripts/build-firmware.sh'),
            '--device', 'nx30pro', '--source', 'immortalwrt-mt798x', '--variant', 'full',
            '--source-dir', str(source), '--feed-dir', str(feeds), '--artifact-dir', str(artifact)],
            text=True, capture_output=True, env=self.env, timeout=30)
        # The fixture deliberately lacks real OpenWrt patch targets; compilation
        # must not start, but stage 2 must have resolved every real Git HEAD.
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('does not apply', result.stderr)
        for feed in self.lock['feeds']:
            self.assertEqual(git('-C', str(feeds / feed['id']), 'rev-parse', 'HEAD'), feed['revision'])
            self.assertIn(f"src-link {feed['id']} {feeds / feed['id']}", (source / 'feeds.conf').read_text())
        plan = json.loads((artifact / 'logs/build-plan.json').read_text())
        self.assertEqual([f['revision'] for f in plan['feeds']],
                         [f['revision'] for f in self.lock['feeds']])

    def test_catalog_rejects_missing_override_file(self):
        (self.root / 'devices/nx30pro/override.json').unlink()
        result = subprocess.run([sys.executable, str(self.root / 'tools/device_catalog.py'),
            '--root', str(self.root), 'validate'], text=True, capture_output=True, env=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('firmware_lock', result.stdout + result.stderr)

    def test_bad_override_blocks_plan_and_matrix_before_any_fetch(self):
        self.lock['feeds'][0]['revision'] = 'UNRESOLVED'
        self.save()
        for result in (self.run_plan(), self.run_matrix()):
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertEqual(result.stdout, '')
            self.assertIn('full resolved commit SHA', result.stderr)
