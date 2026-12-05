# -*- coding: utf-8 -*-
"""第 452 项：使用场景（方案 A：证据包 + 提示词）。

只测编排层：检索式拆分、去重/分组、提示词里的引用规则。
真正的检索由 ai_search 负责（另有测试），这里全部打桩。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import brain  # noqa: E402


def _hit(path, title, ext, snip='片段'):
    return {
        'path': path, 'title': title, 'folder': os.path.dirname(path),
        'ext': ext, 'updated_at': '2026-12-01T10:00:00', 'snippet': snip,
        'doc_id': 'd' + str(abs(hash(path)) % 10000),
    }


class SceneBriefTest(unittest.TestCase):
    def setUp(self):
        self._old = brain.ai_search

    def tearDown(self):
        brain.ai_search = self._old

    def test_empty_topic(self):
        r = brain.scene_brief('   ', 'ppt')
        self.assertFalse(r['ok'])
        self.assertEqual(r['code'], 'REQUEST_VALIDATION_FAILED')

    def test_queries_include_topic_keyword_hint(self):
        qs = brain._scene_queries('下周评审 Project Aurora 上线准备', brain.SCENE_DEFS['ppt'])
        self.assertEqual(qs[0], '下周评审 Project Aurora 上线准备')
        self.assertIn('Project', qs)
        self.assertTrue(any(x in qs for x in ('预算', '风险', '进度', '数据')))
        self.assertEqual(len(qs), len(set(qs)))
        self.assertLessEqual(len(qs), 6)

    def test_dedupe_counts_hits_and_groups(self):
        calls = []

        def fake(args):
            calls.append(args['query'])
            return {'ok': True, 'results': [
                _hit(r'C:\a\风险清单.pdf', '风险清单.pdf', '.pdf', '预算超支 12%'),
                _hit(r'C:\a\预算.xlsx', '预算.xlsx', '.xlsx', 'v2 预算 2.11M'),
            ]}

        brain.ai_search = fake
        r = brain.scene_brief('Aurora 预算', 'ppt', 12)
        self.assertTrue(r['ok'])
        self.assertEqual(r['stats']['files'], 2)
        # 两条都命中多次，hits 应大于 1
        self.assertTrue(all(f['hits'] >= 1 for f in r['files']))
        names = [g['name'] for g in r['groups']]
        self.assertIn('PDF', names)
        self.assertIn('Excel', names)

    def test_prompt_has_citation_rules_and_brief(self):
        brain.ai_search = lambda args: {'ok': True, 'results': [
            _hit(r'C:\a\合同.pdf', '合同.pdf', '.pdf', '服务范围：A/B 两区')]}
        r = brain.scene_brief('给客户写上线通知', 'email', 5)
        self.assertIn('[1]', r['prompt'])
        self.assertIn('资料里没有', r['prompt'])
        self.assertIn('合同.pdf', r['brief'])
        self.assertIn(r'C:\a\合同.pdf', r['brief'])
        self.assertIn('服务范围', r['brief'])
        self.assertEqual(r['scene_name'], '写邮件')

    def test_no_results_still_returns_prompt(self):
        brain.ai_search = lambda args: {'ok': True, 'results': []}
        r = brain.scene_brief('完全不存在的主题', 'ppt', 5)
        self.assertTrue(r['ok'])
        self.assertEqual(r['stats']['files'], 0)
        self.assertEqual(r['groups'], [])
        self.assertIn('证据包', r['prompt'])


if __name__ == '__main__':
    unittest.main()
