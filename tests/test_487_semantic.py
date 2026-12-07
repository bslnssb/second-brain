# -*- coding: utf-8 -*-
"""第 487 项：本地语义检索的最小闭环。"""
import os
import tempfile
import time
import unittest
from pathlib import Path

import semantic


@unittest.skipUnless(semantic.available(), 'semantic model not bundled')
class TestSemantic(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.docs = {
            str(self.root / '费用审批SOP.txt'): '费用审批 SOP：差旅报销流程、发票要求、审批人和财务打款节点。',
            str(self.root / '解除协议条款.txt'): '合同终止与解除协议条款：提前三十日书面通知，违约金按未履行部分计算。',
            str(self.root / '天气.txt'): '今天天气很好，适合出门散步。',
        }
        for p, text in self.docs.items():
            Path(p).write_text(text, encoding='utf-8')
        semantic._STOP.clear()
        semantic._THREAD = None
        semantic._CACHE = None
        semantic._CACHE_KEY = None
        semantic.configure(
            str(self.root / 'brain.db'),
            lambda p: self.docs.get(p, ''),
            lambda: [(p, os.stat(p).st_mtime, os.stat(p).st_size) for p in self.docs],
        )

    def tearDown(self):
        semantic.stop()
        self.tmp.cleanup()

    def test_build_and_search_by_meaning(self):
        semantic.start()
        deadline = time.time() + 30
        while time.time() < deadline:
            st = semantic.status()
            if st['status'] in ('ready', 'error'):
                break
            time.sleep(0.2)
        self.assertEqual(semantic.status()['status'], 'ready', semantic.status())
        hits = semantic.search('报销要走什么流程', 3)
        self.assertTrue(hits)
        self.assertIn('费用审批SOP.txt', hits[0]['p'])
        hits2 = semantic.search('合同提前解除怎么赔', 3)
        self.assertTrue(hits2)
        self.assertIn('解除协议条款.txt', hits2[0]['p'])

    def test_chunks_cap_long_text(self):
        spans = semantic._chunks('合同条款。' * 10000)
        self.assertTrue(spans)
        self.assertLessEqual(spans[-1][0] + spans[-1][1], semantic.MAX_DOC_CHARS)


if __name__ == '__main__':
    unittest.main()
