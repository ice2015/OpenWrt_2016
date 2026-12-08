"""The staged 24.10 feed lock can be consumed without changing legacy builds."""
import tempfile
import unittest
from pathlib import Path

from tools import source_catalog

ROOT = Path(__file__).resolve().parents[2]


class Nx30pro24FeedsTests(unittest.TestCase):
    def test_staged_feeds_resolve_as_pinned_24_catalog(self):
        lock = ROOT / "devices/nx30pro/feeds-24.10.lock"
        self.assertTrue(lock.is_file(), "Separate 24.10 feeds lock is missing")
        # Exercise the existing catalog consumer, not a second test-only parser.
        with tempfile.TemporaryDirectory(dir=ROOT / ".superpowers") as directory:
            path = Path(directory) / "source.yml"
            path.write_text(
                "id: nx30pro-feeds-probe\n"
                "distribution: immortalwrt\n"
                "status: pinned\n"
                "repository: https://github.com/immortalwrt/immortalwrt.git\n"
                "branch: openwrt-24.10\n"
                "revision: 2e13223aaa378a2cfcd01b9739aef6fa3cc645e1\n"
                'kernel: "6.6"\n'
                "feeds_lock: devices/nx30pro/feeds-24.10.lock\n",
                encoding="utf-8",
            )
            source = source_catalog.load_source(path, ROOT)
            self.assertEqual(source_catalog.validate_catalog((source,), ROOT), [])
            feeds = {feed.id: feed for feed in source.feeds}
            self.assertEqual(set(feeds), {"packages", "luci", "routing", "telephony"})
            self.assertEqual(feeds["packages"].repository, "https://github.com/immortalwrt/packages.git")
            self.assertEqual(feeds["luci"].repository, "https://github.com/immortalwrt/luci.git")
            self.assertEqual(feeds["routing"].repository, "https://github.com/openwrt/routing.git")
            self.assertEqual(feeds["telephony"].repository, "https://github.com/openwrt/telephony.git")
            for feed in feeds.values():
                self.assertRegex(feed.revision, r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
