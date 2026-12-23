# -*- coding: utf-8 -*-
"""隐式不变量回归：把“代码没写、但实现依赖”的契约钉死。

对应审计报告 mac版/文档/INVARIANTS.md 中已修复的反例：
1. parse_qsyn 非全函数（size 超长数字 OverflowError）与畸形 size 被吞；
2. syn_ok 的巨大 days 溢出；
3. _csv_text 引号字段被逗号拆坏；
4. _quick_names 返回值必须等于真正新增条数；
5. _settings_update 校验失败必须保持旧配置不变；
6. _quick_ns_rect 默认位置也必须落在可见区。
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hypothesis import HealthCheck, given, settings, strategies as st  # noqa: E402

import app_mac  # noqa: E402
import brain  # noqa: E402

PBT = settings(max_examples=35, deadline=None, database=None,
               suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much])


class SearchSyntaxTotalityTest(unittest.TestCase):
    def test_malformed_size_is_not_silently_eaten(self):
        for raw in ('size:.', 'size:1.2.3', 'size:1..2..3', 'size:...', 'size:1..'):
            syn = brain.parse_qsyn(raw)
            self.assertEqual(syn['q'], raw, raw)
            self.assertEqual(syn['size'], (None, None), raw)

    def test_huge_size_number_does_not_raise(self):
        for raw in ('size:' + '9' * 400, 'size:' + '9' * 400 + 'm',
                    'size:1..' + '9' * 400, 'size:>' + '9' * 400 + 'g'):
            syn = brain.parse_qsyn(raw)
            self.assertIsInstance(syn, dict)
            self.assertEqual(syn['size'], (None, None))

    def test_valid_size_still_works(self):
        self.assertEqual(brain.parse_qsyn('size:1..2')['size'], (1, 2))
        self.assertEqual(brain.parse_qsyn('size:>10m')['size'], (10 * 1024 * 1024, None))
        self.assertEqual(brain.parse_qsyn('size:<3k')['size'], (None, 3 * 1024))
        syn = brain.parse_qsyn('size:' + '9' * 400 + 'd')
        self.assertIsInstance(syn, dict)

    def test_syn_ok_huge_days_does_not_overflow(self):
        syn = {'size': (None, None), 'days': int('9' * 400), 'since': None,
               'until': None, 'excl': []}
        self.assertTrue(brain.syn_ok('/tmp/a.txt', 10, 1_700_000_000, syn))


class CsvQuotingInvariantTest(unittest.TestCase):
    def test_quoted_comma_and_quotes_survive(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'q.csv'
            p.write_text('"a,b",tail\n",",x\n"he said ""hi""",z\n', encoding='utf-8')
            got = brain._csv_text(p)
        self.assertIsNotNone(got)
        lines = got.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn('a,b', lines[0])
        self.assertIn('tail', lines[0])
        self.assertIn('|', lines[0])
        self.assertIn(',', lines[1])
        self.assertIn('"hi"', lines[2])


class QuickNamesCountInvariantTest(unittest.TestCase):
    def test_return_value_equals_distinct_rows_inserted(self):
        class FakeDb:
            def __init__(self):
                self._c = sqlite3.connect(':memory:')
                self._c.execute('CREATE TABLE files(path TEXT PRIMARY KEY,name TEXT,'
                                'dir TEXT,ext TEXT,size INTEGER,mtime REAL)')
                self._c.execute('CREATE TABLE dirs(path TEXT PRIMARY KEY,name TEXT,parent TEXT)')

            def execute(self, *a):
                return self._c.execute(*a)

            def executemany(self, *a):
                return self._c.executemany(*a)

            def commit(self):
                return self._c.commit()

            def rollback(self):
                return self._c.rollback()

            @property
            def total_changes(self):
                return self._c.total_changes

        db = FakeDb()
        saved = dict(brain.FIRST_RUN)
        try:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                (root / 'a.txt').write_text('a', encoding='utf-8')
                (root / 'b.md').write_text('b', encoding='utf-8')
                brain.FIRST_RUN.update(cancel=False, paused=False)
                with mock.patch.object(brain, 'init_db', lambda *a, **k: db):
                    n = brain._quick_names([str(root), str(root)], budget=10 ** 6,
                                           max_files=10 ** 6)
                count = db.execute('SELECT count(*) FROM files').fetchone()[0]
                self.assertEqual(count, 2)
                self.assertEqual(n, 2)
        finally:
            brain.FIRST_RUN.clear()
            brain.FIRST_RUN.update(saved)


class SettingsTransactionInvariantTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='sb-test-inv-')
        self.dir = Path(self.tmp.name)
        self._old_dir = list(brain._DATA_DIR)
        brain._DATA_DIR[:] = [self.dir]

    def tearDown(self):
        brain._DATA_DIR[:] = self._old_dir
        self.tmp.cleanup()

    def test_rejected_patch_leaves_file_byte_identical(self):
        sp = self.dir / 'settings.json'
        ok, _ = brain._settings_update({'keep': 1})
        self.assertTrue(ok)
        before = sp.read_bytes()
        for bad in ({'t': (1, 2)}, {'n': float('nan')}):
            ok, _ = brain._settings_update(bad)
            self.assertFalse(ok, bad)
            self.assertEqual(sp.read_bytes(), before, bad)
            data = brain._settings_read()
            self.assertEqual(data.get('keep'), 1)
            self.assertNotIn(list(bad)[0], data)


class QuickRectInvariantTest(unittest.TestCase):
    @PBT
    @given(sw=st.integers(400, 2400), sh=st.integers(300, 1600),
           wf=st.floats(0.1, 0.9), hf=st.floats(0.1, 0.9),
           oy=st.floats(-1000, 1000))
    def test_default_position_stays_inside(self, sw, sh, wf, hf, oy):
        w, h = int(sw * wf), int(sh * hf)
        frame = types.SimpleNamespace(
            origin=types.SimpleNamespace(x=0.0, y=oy),
            size=types.SimpleNamespace(width=sw, height=sh))

        class FakeScreen:
            @staticmethod
            def visibleFrame():
                return frame

        class FakeNSScreen:
            @staticmethod
            def mainScreen():
                return FakeScreen()

        fake_appkit = types.ModuleType('AppKit')
        fake_appkit.NSScreen = FakeNSScreen
        fake_foundation = types.ModuleType('Foundation')
        fake_foundation.NSMakeRect = lambda x, y, ww, hh: (x, y, ww, hh)
        with mock.patch.dict(sys.modules, {'AppKit': fake_appkit, 'Foundation': fake_foundation}):
            x, y, rw, rh = app_mac._quick_ns_rect(w, h, pos=None)
        self.assertGreaterEqual(y, oy - 1e-6)
        self.assertLessEqual(y + rh, oy + sh + 1e-6)
        self.assertGreaterEqual(x, -1e-6)
        self.assertLessEqual(x + rw, sw + 1e-6)


if __name__ == '__main__':
    unittest.main()