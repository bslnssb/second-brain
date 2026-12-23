"""自动安装到 /Applications 的路径判定与版本比较回归测试。"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app_mac  # noqa: E402


class AutoInstallPathTest(unittest.TestCase):
    def test_bundle_root_from_frozen_executable(self):
        p = '/Volumes/Memex 0.9.99/Memex.app/Contents/MacOS/Memex'
        self.assertEqual(app_mac._bundle_root_from_executable(p),
                         '/Volumes/Memex 0.9.99/Memex.app')

    def test_bundle_root_for_source_run_is_empty(self):
        p = '/Users/ly/memex-venv/bin/python'
        self.assertEqual(app_mac._bundle_root_from_executable(p), '')

    def test_needs_install_for_volumes_and_translocation(self):
        self.assertTrue(app_mac._needs_install_bundle(
            '/Volumes/Memex 0.9.99/Memex.app'))
        self.assertTrue(app_mac._needs_install_bundle(
            '/private/var/folders/ab/cd/AppTranslocation/123/d/Memex.app'))
        self.assertFalse(app_mac._needs_install_bundle(
            '/Applications/Memex.app'))
        self.assertFalse(app_mac._needs_install_bundle(''))

    def test_bundle_version_reads_plist(self):
        with tempfile.TemporaryDirectory() as td:
            app = Path(td) / 'Memex.app' / 'Contents'
            app.mkdir(parents=True)
            (app / 'Info.plist').write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                '<plist version="1.0"><dict>'
                '<key>CFBundleShortVersionString</key><string>0.9.99</string>'
                '</dict></plist>', encoding='utf-8')
            self.assertEqual(app_mac._bundle_version(str(Path(td) / 'Memex.app')), '0.9.99')
            self.assertEqual(app_mac._bundle_version(str(Path(td) / 'nope.app')), '')


if __name__ == '__main__':
    unittest.main()