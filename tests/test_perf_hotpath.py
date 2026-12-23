"""性能热路径回归测试。

锁定三处优化后的行为等价性：
- trigram MATCH 无结果时不再退化为全库解压扫描；
- 短词扫描快照在写入后失效；
- search_rows 结果缓存随数据版本失效，且返回列表是副本。
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault('SB_NO_MAINT', '1')
os.environ.setdefault('SB_NO_WATCH', '1')

import brain  # noqa: E402


class SearchHotPathTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = brain.DB
        self.old_dirs = list(brain._DATA_DIR)
        self.old_bigram = brain._BIGRAM_READY[0] if hasattr(brain, '_BIGRAM_READY') else None
        brain.DB = Path(self.tmp.name) / 'brain.db'
        brain._DATA_DIR[:] = [Path(self.tmp.name)]
        if hasattr(brain, '_BIGRAM_READY'):
            brain._BIGRAM_READY[0] = False
        self.con = brain.init_db()

    def tearDown(self):
        try:
            self.con.close()
        except Exception:
            pass
        brain.DB = self.old_db
        brain._DATA_DIR[:] = self.old_dirs
        if self.old_bigram is not None:
            brain._BIGRAM_READY[0] = self.old_bigram
        self.tmp.cleanup()

    def _add(self, name, body, con=None):
        con = con or self.con
        brain.doc_insert(con, f'D:\\bench\\{name}.md', '.md', body)
        con.commit()

    def test_trigram_no_hit_returns_empty_and_new_doc_visible(self):
        self._add('a', '项目周报：本周完成接口联调。')
        self.assertEqual(brain.search_rows(self.con, '利润增长', limit=10), [])
        self._add('b', '财务报告：季度利润增长达到预期。')
        hits = brain.search_rows(self.con, '利润增长', limit=10)
        self.assertEqual(len(hits), 1)

    def test_other_connection_write_invalidates_result_cache(self):
        self._add('a', 'alpha beta gamma')
        self.assertEqual(brain.search_rows(self.con, 'delta', limit=10), [])
        import sqlite3
        con2 = sqlite3.connect(brain.DB, check_same_thread=False)
        try:
            brain.doc_insert(con2, 'D:\\bench\\other.md', '.md', 'delta beta gamma')
            con2.commit()
        finally:
            con2.close()
        hits = brain.search_rows(self.con, 'delta', limit=10)
        self.assertEqual(len(hits), 1)

    def test_short_query_snapshot_not_stale_after_insert(self):
        self._add('a', 'AI alpha beta gamma')
        first = brain.search_rows(self.con, 'AI', limit=10)
        self.assertEqual(len(first), 1)
        self._add('b', 'AI delta epsilon')
        second = brain.search_rows(self.con, 'AI', limit=10)
        self.assertEqual(len(second), 2)

    def test_cached_result_is_returned_as_copy(self):
        self._add('a', 'AI alpha beta gamma')
        first = brain.search_rows(self.con, 'AI', limit=10)
        first.append(('bogus', 'x'))
        second = brain.search_rows(self.con, 'AI', limit=10)
        self.assertEqual(len(second), 1)
        self.assertNotEqual(second[0][0], 'bogus')

    def test_v2_snip_accepts_prefetched_body(self):
        self._add('a', '项目周报：本周完成接口联调，下周计划上线灰度发布。')
        rid = self.con.execute('SELECT id FROM doc_rec LIMIT 1').fetchone()[0]
        body = brain.doc_body_get(self.con, rid)
        snip = brain._v2_snip(self.con, rid, ['周报'], body=body, low=body.lower())
        self.assertIn('周报', snip)
        self.assertEqual(snip, brain._v2_snip(self.con, rid, ['周报']))


if __name__ == '__main__':
    unittest.main()