# -*- coding: utf-8 -*-
"""第 435 项：设置 → 文件搜索 →「文件类型」表。

三件事必须成立：
1. 15 组类型的扩展名互不重叠（同一后缀归两类会让开关互相打架）；
2. settings 里的坏值回落默认，别让一个手改的 null 把索引整死；
3. PATCH 只带一类时合并已有配置，不能把别的类的开关冲回默认。
"""
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import brain  # noqa: E402


def fresh_cache():
    brain._FT_CACHE.update(key=None, cfg=None)


class TypesTest(unittest.TestCase):
    def test_groups_unique(self):
        self.assertEqual(15, len(brain.FILE_TYPES))
        self.assertEqual(15, len(set(brain.FILE_TYPE_IDS)))
        seen = {}
        for g in brain.FILE_TYPES:
            for e in g['exts']:
                self.assertTrue(e.startswith('.'), e)
                self.assertEqual(e, e.lower(), e)
                self.assertNotIn(e, seen, '%s 同时出现在 %s 和 %s' % (e, seen.get(e), g['id']))
                seen[e] = g['id']

    def test_defaults(self):
        d = brain.FILE_TYPE_DEFAULTS
        self.assertTrue(d['pdf']['ocr'])
        self.assertTrue(d['excel']['body'])      # csv 在 BODY_EXTS
        self.assertTrue(d['word']['body'])
        self.assertFalse(d['image']['body'])     # 图片没有正文
        self.assertTrue(d['pdf']['body'])        # pdf 在 BODY_EXTS 里；无文字层再走 OCR
        self.assertFalse(d['image']['ocr'])
        for k in brain.FILE_TYPE_IDS:
            self.assertTrue(d[k]['on'], k)


class CfgTest(unittest.TestCase):
    def setUp(self):
        fresh_cache()
        self._td = tempfile.TemporaryDirectory()
        self.sp = os.path.join(self._td.name, 'settings.json')

    def tearDown(self):
        fresh_cache()
        self._td.cleanup()

    def _cfg(self, raw):
        with mock.patch.object(brain, '_settings_path', return_value=brain.Path(self.sp)), \
                mock.patch.object(brain, '_settings_read', return_value=raw):
            return brain._file_types_cfg()

    def test_defaults_when_empty(self):
        with mock.patch.object(brain, '_settings_read', return_value={}):
            self.assertEqual(brain.FILE_TYPE_DEFAULTS, brain._file_types_cfg())

    def test_bad_values_fall_back(self):
        cfg = self._cfg({'file_types': {'pdf': {'ocr': 'no', 'on': None},
                                        'word': 'nope',
                                        'unknown': {'on': False}}})
        self.assertTrue(cfg['pdf']['ocr'])
        self.assertTrue(cfg['pdf']['on'])
        self.assertTrue(cfg['word']['on'])

    def test_gate_by_type(self):
        with mock.patch.object(brain, '_settings_path', return_value=brain.Path(self.sp)), \
                mock.patch.object(brain, '_settings_read',
                                  return_value={'file_types': {'image': {'on': False}}}):
            off = brain._type_off_exts('on')
            self.assertIn('.png', off)
            self.assertNotIn('.pdf', off)
            self.assertFalse(brain._type_allows('on', '.PNG'))
            self.assertTrue(brain._type_allows('on', '.pdf'))
            self.assertTrue(brain._type_allows('on', '.weird'))   # 表外类型不受管

    def test_unknown_ext_allowed(self):
        self.assertTrue(brain._type_allows('body', '.weird'))


class PayloadTest(unittest.TestCase):
    def setUp(self):
        fresh_cache()
        self._td = tempfile.TemporaryDirectory()
        self.db = os.path.join(self._td.name, 'idx.db')
        con = sqlite3.connect(self.db)
        con.execute('CREATE TABLE files(path TEXT, name TEXT, dir TEXT, ext TEXT, '
                    'size REAL, mtime REAL)')
        rows = [('D:/a/报告.pdf', '.pdf'), ('D:/a/合同.pdf', '.PDF'),
                ('D:/a/表.xlsx', '.xlsx'), ('D:/a/图.png', '.png'),
                ('D:/a/野.xyz', '.xyz')]
        for p, e in rows:
            con.execute('INSERT INTO files VALUES(?,?,?,?,1,1)',
                        (p, os.path.basename(p).lower(), 'D:/a', e))
        con.commit()
        con.close()

    def tearDown(self):
        fresh_cache()
        self._td.cleanup()

    def test_counts_and_shape(self):
        with mock.patch.object(brain, 'DB', self.db), \
                mock.patch.object(brain, '_settings_read', return_value={}):
            out = brain._file_types_payload()
        self.assertTrue(out['ok'])
        self.assertEqual(5, out['total'])
        self.assertEqual(15, len(out['groups']))
        by = {g['id']: g for g in out['groups']}
        self.assertEqual(2, by['pdf']['count'])      # .PDF 大小写合并
        self.assertEqual(1, by['excel']['count'])
        self.assertEqual(1, by['image']['count'])
        self.assertTrue(by['pdf']['ocr_ok'])
        self.assertTrue(by['image']['ocr_ok'])      # 第 440 项：图片可 OCR（默认关）
        self.assertTrue(by['pdf']['body_ok'])
        self.assertTrue(by['excel']['body_ok'])

    def test_missing_db_is_empty_not_error(self):
        with mock.patch.object(brain, 'DB', os.path.join(self._td.name, 'nope.db')), \
                mock.patch.object(brain, '_settings_read', return_value={}):
            out = brain._file_types_payload()
        self.assertEqual(0, out['total'])
        self.assertEqual(15, len(out['groups']))


class PatchMergeTest(unittest.TestCase):
    """handler 里的合并逻辑靠读现有 file_types —— 用源码契约盯住，
    顺便防「整包替换」这个坑再回来。"""
    def test_merge_not_replace(self):
        s = open(os.path.join(ROOT, 'brain.py'), encoding='utf-8').read()
        self.assertIn("_ft_prev = (_settings_read() or {}).get('file_types')", s)
        self.assertIn("_item = dict(_ft_clean.get(_k) or {})", s)


if __name__ == '__main__':
    unittest.main()
