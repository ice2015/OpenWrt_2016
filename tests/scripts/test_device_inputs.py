"""Device-local feed overrides must not change the catalog source or other devices."""
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DeviceInputsTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / 'common/scripts/device_inputs.py'
        self.assertTrue(path.exists(), 'device input resolver not implemented')
        spec = importlib.util.spec_from_file_location('device_inputs_test', path)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.feeds = [dict(id=name, repository=f'https://github.com/example/{name}.git',
                           revision='a' * 40, branch='openwrt-24.10')
                      for name in ('packages', 'luci', 'routing', 'telephony')]
        self.source = SimpleNamespace(repository='https://github.com/immortalwrt/immortalwrt.git',
                                      revision='b' * 40, kernel='6.6',
                                      feeds=[SimpleNamespace(as_dict=lambda f=f: dict(f)) for f in self.feeds])
        self.device = SimpleNamespace(build={})

    def override(self):
        self.device.build = {'firmware_lock': 'device-lock.json'}
        self.lock = {'source': {'repository': self.source.repository,
                                'revision': self.source.revision, 'kernel': '6.6'},
                     'feeds': [dict(f, revision='c' * 40) for f in self.feeds]}
        self.save()

    def save(self):
        (self.root / 'device-lock.json').write_text(json.dumps(self.lock))

    def resolve(self):
        return self.module.resolve_inputs(self.root, self.device, self.source)

    def test_no_override_preserves_catalog(self):
        self.assertEqual(self.resolve()['feeds'], self.feeds)
        self.assertEqual(self.resolve()['revision'], 'b' * 40)

    def test_override_uses_exact_four_feeds(self):
        self.override()
        result = self.resolve()
        self.assertEqual(len(result['feeds']), 4)
        self.assertTrue(all(f['revision'] == 'c' * 40 for f in result['feeds']))
        self.assertEqual(self.feeds[0]['revision'], 'a' * 40)
        first = result['input_digest']
        self.lock['feeds'][0]['revision'] = 'd' * 40
        self.save()
        self.assertNotEqual(first, self.resolve()['input_digest'])

    def test_wrong_source_or_unresolved_blocks(self):
        self.override()
        self.lock['source']['revision'] = 'd' * 40
        self.save()
        with self.assertRaises(ValueError): self.resolve()
        self.lock['source']['revision'] = self.source.revision
        self.lock['feeds'][0]['revision'] = 'UNRESOLVED'
        self.save()
        with self.assertRaises(ValueError): self.resolve()

    def test_duplicate_missing_or_changed_repository_rejected(self):
        self.override()
        for feeds in [self.lock['feeds'] + [self.lock['feeds'][0]], self.lock['feeds'][:-1],
                      [dict(f, repository='https://github.com/other/repo.git') for f in self.lock['feeds']]]:
            original = self.lock['feeds']
            self.lock['feeds'] = feeds
            self.save()
            with self.assertRaises(ValueError): self.resolve()
            self.lock['feeds'] = original

    def test_path_escape_and_missing_lock_rejected(self):
        for name in ('../outside.json', 'missing.json'):
            self.device.build = {'firmware_lock': name}
            with self.assertRaises(ValueError): self.resolve()

    def test_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as external:
            (self.root / 'escape.json').symlink_to(Path(external) / 'lock.json')
            self.device.build = {'firmware_lock': 'escape.json'}
            with self.assertRaises(ValueError): self.resolve()
