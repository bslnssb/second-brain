# -*- coding: utf-8 -*-
"""第 432 项：AI 接入（MCP + 本地 REST）。"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import brain


class TestAiAccess(unittest.TestCase):
    def test_doc_id_roundtrip_unicode(self):
        for p in (r'C:\Users\27807\Desktop\交接文档.md',
                  r'D:\1\ai工作\Memex\开发测试版\brain.py',
                  '/tmp/日本語 ファイル.pdf'):
            did = brain._ai_doc_id(p)
            self.assertNotIn('/', did)
            self.assertEqual(brain._ai_doc_path(did), p)

    def test_bad_doc_id(self):
        for bad in ('', 'not-base64!!', 'a' * 9000):
            self.assertEqual(brain._ai_doc_path(bad), '')

    def test_filters_and_limit(self):
        f, err = brain._ai_filters({'query': ' 交接文档 ', 'limit': 999})
        self.assertIsNone(err)
        self.assertEqual(f['query'], '交接文档')
        self.assertEqual(f['limit'], 50)
        f, err = brain._ai_filters({'query': ''})
        self.assertIsNotNone(err)
        self.assertEqual(err['code'], 'REQUEST_VALIDATION_FAILED')
        f, _ = brain._ai_filters({'query': 'x', 'limit': 0})
        self.assertEqual(f['limit'], 1)

    def test_iso_filter(self):
        f, _ = brain._ai_filters({'query': 'x', 'update_time_filter': {
            'from': '2026-01-01T00:00:00Z', 'to': '2026-12-31T23:59:59+08:00'}})
        self.assertGreater(f['from'], 0)
        self.assertGreater(f['to'], f['from'])

    def test_mcp_initialize_and_tools(self):
        r = brain.ai_mcp_handle({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                                 'params': {'protocolVersion': '2025-03-26'}})
        self.assertEqual(r['result']['protocolVersion'], '2025-03-26')
        self.assertEqual(r['result']['serverInfo']['name'], 'memex')
        self.assertIn('tools', r['result']['capabilities'])

        tl = brain.ai_mcp_handle({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'})
        self.assertEqual([x['name'] for x in tl['result']['tools']],
                         ['Search', 'GetDoc', 'ListConnectors'])
        search = tl['result']['tools'][0]
        self.assertEqual(search['inputSchema']['required'], ['query'])

    def test_mcp_notification_and_unknown(self):
        self.assertIsNone(brain.ai_mcp_handle(
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'}))
        r = brain.ai_mcp_handle({'jsonrpc': '2.0', 'id': 3, 'method': 'nope'})
        self.assertEqual(r['error']['code'], -32601)

    def test_auth_accepts_only_exact_key(self):
        old = brain._ai_items_read
        try:
            brain._ai_items_read = lambda: [{'id': 'a', 'name': 'n',
                                             'key': 'sk-memex-api-good',
                                             'created': 0}]
            self.assertIsNotNone(brain._ai_auth({'Authorization': 'Bearer sk-memex-api-good'}))
            self.assertIsNone(brain._ai_auth({'Authorization': 'Bearer sk-memex-api-bad'}))
            self.assertIsNone(brain._ai_auth({}))
        finally:
            brain._ai_items_read = old

    def test_connectors_include_all_fallback(self):
        cs = brain.ai_list_connectors()['connectors']
        self.assertTrue(any(c['id'] == 'folder:all' for c in cs))
        self.assertTrue(all(c.get('id') and c.get('name') for c in cs))

    def test_public_mask_never_exposes_middle(self):
        view = brain._ai_public({'id': 'x', 'name': 'n', 'created': 1,
                                 'key': 'sk-memex-api-abcdef0123456789'})
        self.assertIn('…', view['key_masked'])
        self.assertNotIn('abcdef012345', view['key_masked'])


if __name__ == '__main__':
    unittest.main()
