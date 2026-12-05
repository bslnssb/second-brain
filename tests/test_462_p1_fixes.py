# -*- coding: utf-8 -*-
"""第 462 项 P1 修复的回归锁：最近打开排除、热键失败提示、位置恢复辅助函数。"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import brain  # noqa: E402
import app_window as aw  # noqa: E402


class RecentExcludeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='sb-recent-462-')
        self.dir = Path(self.tmp.name)
        self.con = sqlite3.connect(':memory:')
        self.con.execute(
            'CREATE TABLE recent(path TEXT PRIMARY KEY, name TEXT, '
            'isdir INTEGER DEFAULT 0, hits INTEGER DEFAULT 1, last REAL)')

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def _add(self, name, ts, isdir=0):
        p = self.dir / name
        if isdir:
            p.mkdir(parents=True, exist_ok=True)
        else:
            p.write_text('x', encoding='utf-8')
        self.con.execute(
            'INSERT INTO recent(path,name,isdir,hits,last) VALUES(?,?,?,1,?)',
            (str(p), name, isdir, ts))
        return str(p)

    def test_excluded_rows_are_hidden_but_keep_rows_survive(self):
        self._add('keep-a.txt', 100)
        self._add('excluded_marker-1.txt', 300)
        self._add('keep-b.txt', 200)
        with mock.patch.object(brain, '_scope_excludes',
                               return_value=['excluded_marker']):
            rows = brain.recent_rows(self.con, limit=6)
        paths = [r['p'] for r in rows]
        self.assertEqual(2, len(paths))
        self.assertTrue(paths[0].endswith('keep-b.txt'))
        self.assertTrue(paths[1].endswith('keep-a.txt'))

    def test_excluded_rows_do_not_starve_small_limit(self):
        for i in range(70):
            self._add('excluded_marker-%02d.txt' % i, 1000 + i)
        self._add('keep-only.txt', 1)
        with mock.patch.object(brain, '_scope_excludes',
                               return_value=['excluded_marker']):
            rows = brain.recent_rows(self.con, limit=1)
        self.assertEqual(1, len(rows))
        self.assertTrue(rows[0]['p'].endswith('keep-only.txt'))

    def test_backup_rows_are_still_deduped(self):
        p = self._add('same.txt', 100)
        self.con.execute(
            'INSERT INTO recent(path,name,isdir,hits,last) VALUES(?,?,?,1,?)',
            (str(self.dir / 'same2.txt'), 'same.txt', 0, 200))
        (self.dir / 'same2.txt').write_text('x', encoding='utf-8')
        with mock.patch.object(brain, '_scope_excludes', return_value=[]):
            rows = brain.recent_rows(self.con, limit=6)
        self.assertEqual(2, len(rows))


class HotkeyNotifyTest(unittest.TestCase):
    def test_display_hotkey(self):
        self.assertEqual('双击 Ctrl', aw.App._display_hotkey('double_ctrl'))
        self.assertEqual('双击 Alt', aw.App._display_hotkey('double_alt'))
        self.assertIn('Ctrl', aw.App._display_hotkey('chord:Ctrl+Alt+Z'))

    def test_error_text(self):
        self.assertIn('占用', aw.App._hotkey_error_text('1409'))
        self.assertIn('占用', aw.App._hotkey_error_text('conflict'))
        self.assertIn('不合法', aw.App._hotkey_error_text('bad-chord'))
        self.assertIn('拒绝', aw.App._hotkey_error_text('register-failed'))

    def test_notify_sends_balloon_and_clears(self):
        app = object.__new__(aw.App)
        app._hotkey_install_errors = [
            ('快搜窗唤出', 'double_ctrl', '1409'),
            ('详细搜索唤出', 'double_alt', 'register-failed'),
        ]
        app.tray = mock.MagicMock()
        app._notify_hotkey_errors()
        self.assertTrue(app.tray.balloon.called)
        args = app.tray.balloon.call_args[0]
        self.assertIn('快搜窗唤出', args[1])
        self.assertIn('占用', args[1])
        self.assertEqual([], app._hotkey_install_errors)

    def test_notify_without_tray_does_not_raise(self):
        app = object.__new__(aw.App)
        app._hotkey_install_errors = [('快搜窗唤出', 'double_ctrl', '1409')]
        app.tray = None
        app._notify_hotkey_errors()
        self.assertEqual([], app._hotkey_install_errors)


if __name__ == '__main__':
    unittest.main()
