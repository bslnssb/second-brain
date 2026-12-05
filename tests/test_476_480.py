# -*- coding: utf-8 -*-
"""第 476–480 项：预览命中导航 / AI 审批审计 / 连接器 / 为什么搜不到。"""
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import brain  # noqa: E402


class TestPreviewHitPages(unittest.TestCase):
    def test_non_pdf_returns_empty(self):
        self.assertEqual(brain.pdf_hit_pages('C:/nope.txt', '合同'), [])

    def test_empty_query_returns_empty(self):
        self.assertEqual(brain.pdf_hit_pages('C:/nope.pdf', ''), [])


class TestAiApprovalGate(unittest.TestCase):
    def test_auto_key_passes(self):
        self.assertIsNone(brain._ai_approve_gate({'id': 'x', 'approval': 'auto'},
                                                 'SearchLocalFiles', {'query': 'q'}, ''))

    def test_no_key_passes(self):
        self.assertIsNone(brain._ai_approve_gate(None, 'SearchLocalFiles', {}, ''))

    def test_ask_denied_returns_reason_and_audits(self):
        old_new = brain._ai_pending_new
        old_add = brain._ai_call_add
        added = []

        def fake_new(key_item, tool, args, client):
            ev = threading.Event()
            item = {'id': 'p1', 'decision': 'deny'}
            ev.set()
            return 'p1', ev, item

        brain._ai_pending_new = fake_new
        brain._ai_call_add = lambda e: added.append(e)
        try:
            err = brain._ai_approve_gate({'id': 'k', 'name': 'K', 'approval': 'ask'},
                                         'SearchLocalFiles', {'query': '合同'}, 'cursor')
        finally:
            brain._ai_pending_new = old_new
            brain._ai_call_add = old_add
        self.assertIn('denied', err)
        self.assertEqual(added[0]['decision'], 'deny')
        self.assertFalse(added[0]['ok'])


class TestAuditDetail(unittest.TestCase):
    def test_search_detail_has_titles_and_paths(self):
        payload = {'results': [
            {'title': '报价单.xlsx', 'path': 'D:/a/报价单.xlsx'},
            {'title': '合同.pdf', 'path': 'D:/b/合同.pdf'},
            {'title': 'c', 'path': 'D:/c'},
            {'title': 'd', 'path': 'D:/d'},
        ]}
        d = brain._ai_payload_detail(payload)
        self.assertIn('报价单.xlsx', d)
        self.assertIn('合同.pdf', d)
        self.assertNotIn('D:/d', d)


class TestWhyNotFound(unittest.TestCase):
    def test_empty_query_flags_query_check(self):
        out = brain.why_not_found('')
        rows = {c['id']: c for c in out['checks']}
        self.assertEqual(rows['query']['status'], 'fail')
        self.assertIn('index', rows)
        self.assertIn('cloud', rows)

    def test_shape(self):
        out = brain.why_not_found('合同 ext:pdf')
        self.assertTrue(out['ok'])
        self.assertIsInstance(out['checks'], list)
        self.assertGreaterEqual(len(out['checks']), 4)


class TestConnectorPresets(unittest.TestCase):
    def test_shape(self):
        out = brain.connector_presets()
        self.assertTrue(out['ok'])
        ids = {p['id'] for p in out['presets']}
        self.assertEqual(ids, {'wechat', 'codex'})
        for p in out['presets']:
            self.assertTrue(p['readonly'])
            self.assertIn('found', p)
            self.assertIn('indexed', p)

    def test_unknown_add_fails(self):
        out = brain.connector_preset_add('nope')
        self.assertFalse(out['ok'])


if __name__ == '__main__':
    unittest.main()
