# -*- coding: utf-8 -*-
"""第 432 项：AI 接入（MCP + 本地 REST）。"""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import brain


class TestAiAccess(unittest.TestCase):
    def test_doc_id_roundtrip_unicode(self):
        for p in (r'C:\Users\Public\Desktop\交接文档.md',
                  r'D:\工作\Memex\brain.py',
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
                         ['SearchLocalFiles', 'GetDoc', 'SearchSources', 'ListConnectors'])
        search = tl['result']['tools'][0]
        self.assertEqual(search['inputSchema']['required'], ['query'])
        self.assertTrue(search['annotations']['readOnlyHint'])
        self.assertIn('recent_days', search['inputSchema']['properties'])
        self.assertIn('Everything', search['description'])

    def test_recent_days_and_old_alias(self):
        f, err = brain._ai_filters({'query': '报价单', 'recent_days': 30,
                                    'sort_by': 'update_time', 'sort_order': 'desc',
                                    'limit': 10})
        self.assertIsNone(err)
        self.assertEqual(f['query'], '报价单')
        self.assertEqual(f['limit'], 10)
        self.assertGreater(f['from'], 0)
        self.assertGreater(f['to'], f['from'])
        # 老客户端缓存里仍可能是 Search，服务端继续接受。
        self.assertIsNotNone(brain.ai_search({'query': '报价单', 'recent_days': 30}))

    def test_time_filter_stats_when_item_has_no_mtime(self):
        import tempfile
        fd, path = tempfile.mkstemp(suffix='.txt')
        os.close(fd)
        try:
            f, err = brain._ai_filters({'query': 'x', 'recent_days': 30})
            self.assertIsNone(err)
            # mini_search 的一部分 item 只带路径，不带 m；过滤时要能 stat 补上。
            out = brain._ai_filter_items([{'p': path}], f, [])
            self.assertEqual(len(out), 1)
            self.assertGreater(out[0]['m'], 0)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def test_mcp_tools_call_logs_metadata(self):
        got = []
        old = brain._ai_call_add
        brain._ai_call_add = lambda e: got.append(e)
        try:
            r = brain.ai_mcp_handle(
                {'jsonrpc': '2.0', 'id': 9, 'method': 'tools/call',
                 'params': {'name': 'ListConnectors', 'arguments': {}}},
                key_item={'id': 'kid', 'name': '测试'}, client='pytest/1.0')
            self.assertFalse(r['result'].get('isError'))
            self.assertEqual(len(got), 1)
            self.assertEqual(got[0]['tool'], 'ListConnectors')
            self.assertEqual(got[0]['key_name'], '测试')
            self.assertEqual(got[0]['client'], 'pytest/1.0')
            self.assertTrue(got[0]['ok'])
            self.assertGreaterEqual(got[0]['count'], 1)
        finally:
            brain._ai_call_add = old

    def test_search_sources_flattens_and_filters(self):
        old = brain.search_data_sources
        try:
            brain.search_data_sources = lambda q, limit=8: {
                'ok': True, 'q': q, 'total': 3, 'errors': [],
                'groups': [
                    {'kind': 'browser', 'name': '', 'items': [
                        {'title': '报销制度 - 内网', 'url': 'http://intra/baoxiao',
                         'snippet': '费用审批流程', 'last_visit': 1700000000}]},
                    {'kind': 'custom', 'name': '合同库', 'items': [
                        {'title': '解除协议模板', 'url': 'http://c/1',
                         'snippet': '合同终止条款', 'mtime': 1700000001}]},
                ],
            }
            out = brain.ai_search_sources({'query': '报销', 'sources': ['browser'], 'limit': 5})
            self.assertTrue(out['ok'])
            self.assertEqual(out['total'], 1)
            self.assertEqual(out['results'][0]['source'], 'browser')
            self.assertIn('url', out['results'][0])
            out2 = brain.ai_search_sources({'query': '合同'})
            self.assertEqual(out2['total'], 2)
            # 新工具必须在 MCP tools/list 里，并且只读
            tl = brain.ai_mcp_handle({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'})
            tool = [x for x in tl['result']['tools'] if x['name'] == 'SearchSources'][0]
            self.assertTrue(tool['annotations']['readOnlyHint'])
            self.assertIn('sources', tool['inputSchema']['properties'])
        finally:
            brain.search_data_sources = old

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

    def test_auth_reason_tells_what_to_fix(self):
        old = brain._ai_items_read
        try:
            brain._ai_items_read = lambda: [{'id': 'a', 'name': 'n',
                                             'key': 'sk-memex-api-good',
                                             'created': 0}]
            self.assertEqual(brain._ai_auth_reason(
                {'Authorization': 'Bearer sk-memex-api-good'}), 'ok')
            self.assertEqual(brain._ai_auth_reason({}), 'no_auth')
            # 截图里的典型错法：Header 名填成了 REST 地址
            self.assertEqual(brain._ai_auth_reason(
                {'http://127.0.0.1:8765/api/v1': 'Bearer sk-memex-api-good'}), 'wrong_header')
            self.assertEqual(brain._ai_auth_reason(
                {'Authorization': 'sk-memex-api-good'}), 'no_bearer')
            self.assertEqual(brain._ai_auth_reason(
                {'Authorization': 'Bearer sk-memex-api-nope'}), 'bad_token')
            for k in ('no_auth', 'wrong_header', 'no_bearer', 'bad_token'):
                hint = brain.AI_AUTH_HINT[k]
                self.assertTrue(any(w in hint for w in ('Authorization', 'Bearer', 'Key')),
                                k)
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

    def test_mcp_ask_approves_and_runs(self):
        import threading
        import time
        got = []
        old_add = brain._ai_call_add
        brain._ai_call_add = lambda e: got.append(e)
        box = {}

        def run():
            box['r'] = brain.ai_mcp_handle(
                {'jsonrpc': '2.0', 'id': 11, 'method': 'tools/call',
                 'params': {'name': 'ListConnectors', 'arguments': {}}},
                key_item={'id': 'ask-key', 'name': '确认测试', 'approval': 'ask'},
                client='pytest/ask')
        th = threading.Thread(target=run)
        th.start()
        try:
            pid = None
            for _ in range(5):
                time.sleep(0.05)
                items = brain._ai_pending_list()
                if items:
                    pid = items[0]['id']
                    break
            self.assertIsNotNone(pid, 'pending was not created')
            self.assertTrue(brain._ai_pending_decide(pid, True))
            th.join(timeout=3)
            self.assertFalse(th.is_alive())
            self.assertFalse(box['r']['result'].get('isError'))
            self.assertEqual(got[-1]['tool'], 'ListConnectors')
            self.assertEqual(got[-1]['key_name'], '确认测试')
        finally:
            brain._ai_call_add = old_add
            brain._ai_pending_clear()
            th.join(timeout=1)

    def test_mcp_ask_deny_returns_error(self):
        import threading
        import time
        old_add = brain._ai_call_add
        old_wait = brain._AI_APPROVAL_WAIT
        brain._ai_call_add = lambda e: None
        brain._AI_APPROVAL_WAIT = 2.0
        box = {}

        def run():
            box['r'] = brain.ai_mcp_handle(
                {'jsonrpc': '2.0', 'id': 12, 'method': 'tools/call',
                 'params': {'name': 'ListConnectors', 'arguments': {}}},
                key_item={'id': 'ask-key2', 'name': '拒绝测试', 'approval': 'ask'},
                client='pytest/deny')
        th = threading.Thread(target=run)
        th.start()
        try:
            pid = None
            for _ in range(30):
                time.sleep(0.05)
                items = brain._ai_pending_list()
                if items:
                    pid = items[0]['id']
                    break
            self.assertIsNotNone(pid)
            self.assertTrue(brain._ai_pending_decide(pid, False))
            th.join(timeout=2)
            self.assertFalse(th.is_alive())
            self.assertEqual(box['r']['error']['code'], -32001)
            self.assertIn('denied', box['r']['error']['message'])
        finally:
            brain._ai_call_add = old_add
            brain._AI_APPROVAL_WAIT = old_wait
            brain._ai_pending_clear()
            th.join(timeout=1)

    def test_pending_clear_only_target_key(self):
        p1, ev1, i1 = brain._ai_pending_new({'id': 'a', 'name': 'A'}, 'SearchLocalFiles',
                                            {'query': 'x'}, 'pytest')
        p2, ev2, i2 = brain._ai_pending_new({'id': 'b', 'name': 'B'}, 'SearchLocalFiles',
                                            {'query': 'y'}, 'pytest')
        try:
            self.assertEqual(brain._ai_pending_clear('a'), 1)
            self.assertTrue(ev1.is_set())
            self.assertEqual(i1['decision'], 'deny')
            self.assertFalse(ev2.is_set())
            self.assertEqual(len(brain._ai_pending_list()), 1)
        finally:
            brain._ai_pending_clear()
            ev2.set()

    def test_write_client_merges_and_backups(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td, patch(
                'os.path.expanduser', side_effect=lambda p: p.replace('~', td)):
            first = brain._ai_write_client('workbuddy', 'sk-memex-api-test',
                                           'http://127.0.0.1:8765/mcp')
            self.assertTrue(first['ok'], first)
            path = first['path']
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.assertIn('memex', data['mcpServers'])
            self.assertEqual(data['mcpServers']['memex']['type'], 'http')
            # 第二次写入：保留其他 server，并生成备份。
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            data['mcpServers']['other'] = {'url': 'http://other'}
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f)
            second = brain._ai_write_client('workbuddy', 'sk-memex-api-test2',
                                            'http://127.0.0.1:8765/mcp')
            self.assertTrue(second['ok'], second)
            self.assertTrue(os.path.isfile(second['backup']))
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.assertIn('other', data['mcpServers'])
            self.assertIn('memex', data['mcpServers'])
            self.assertIn('sk-memex-api-test2',
                          data['mcpServers']['memex']['headers']['Authorization'])

    def test_write_client_refuses_broken_json(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td, patch(
                'os.path.expanduser', side_effect=lambda p: p.replace('~', td)):
            path = os.path.join(td, '.workbuddy', 'mcp.json')
            os.makedirs(os.path.dirname(path))
            with open(path, 'w', encoding='utf-8') as f:
                f.write('{broken')
            out = brain._ai_write_client('workbuddy', 'sk-memex-api-x',
                                         'http://127.0.0.1:8765/mcp')
            self.assertFalse(out['ok'])
            with open(path, 'r', encoding='utf-8') as f:
                self.assertEqual(f.read(), '{broken')

    def test_write_dsh_inserts_and_replaces(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td, patch.dict(
                os.environ, {'DSH_HOME': td}):
            prof = os.path.join(td, 'profiles', 'desktop')
            os.makedirs(prof)
            path = os.path.join(prof, 'cordis.patch.yml')
            with open(path, 'w', encoding='utf-8') as f:
                f.write("- id: x\n  name: '@x/y'\n  config:\n"
                        "    token: !!js process.env.X\n")
            first = brain._ai_write_client('deepseek', 'sk-memex-api-dsh1',
                                           'http://127.0.0.1:8765/mcp')
            self.assertTrue(first['ok'], first)
            with open(path, 'r', encoding='utf-8') as f:
                text = f.read()
            self.assertIn('- insert:', text)
            self.assertEqual(text.count('- id: mcp-memex'), 1)
            self.assertIn('@deepseek-ai/dsh-mcp-client', text)
            self.assertIn('Bearer sk-memex-api-dsh1', text)
            self.assertTrue(brain._ai_dsh_yaml_ok(text))
            # 第二次写入必须替换旧条目，不能重复插入，并保留原条目。
            second = brain._ai_write_client('deepseek', 'sk-memex-api-dsh2',
                                            'http://127.0.0.1:8765/mcp')
            self.assertTrue(second['ok'], second)
            self.assertTrue(os.path.isfile(second['backup']))
            with open(path, 'r', encoding='utf-8') as f:
                text = f.read()
            self.assertEqual(text.count('- id: mcp-memex'), 1)
            self.assertIn('Bearer sk-memex-api-dsh2', text)
            self.assertIn("id: x", text)

    def test_write_dsh_refuses_broken_yaml(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td, patch.dict(
                os.environ, {'DSH_HOME': td}):
            prof = os.path.join(td, 'profiles', 'desktop')
            os.makedirs(prof)
            path = os.path.join(prof, 'cordis.patch.yml')
            with open(path, 'w', encoding='utf-8') as f:
                f.write('- id: [broken\n')
            out = brain._ai_write_client('deepseek', 'sk-memex-api-x',
                                         'http://127.0.0.1:8765/mcp')
            self.assertFalse(out['ok'])
            with open(path, 'r', encoding='utf-8') as f:
                self.assertEqual(f.read(), '- id: [broken\n')

    def test_write_vscode_uses_servers_and_preserves_others(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            first = brain._ai_write_vscode(td, 'sk-memex-api-vs1',
                                           'http://127.0.0.1:8765/mcp')
            self.assertTrue(first['ok'], first)
            path = first['path']
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.assertIn('memex', data['servers'])
            self.assertEqual(data['servers']['memex']['type'], 'http')
            data['servers']['other'] = {'type': 'http', 'url': 'http://other'}
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f)
            second = brain._ai_write_vscode(td, 'sk-memex-api-vs2',
                                            'http://127.0.0.1:8765/mcp')
            self.assertTrue(second['ok'], second)
            self.assertTrue(os.path.isfile(second['backup']))
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.assertIn('other', data['servers'])
            self.assertIn('Bearer sk-memex-api-vs2',
                          data['servers']['memex']['headers']['Authorization'])
            self.assertFalse(brain._ai_write_vscode(
                os.path.join(td, 'missing'), 'k', 'http://x/mcp')['ok'])

    def test_write_claude_merges_user_scope(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td, patch.dict(
                os.environ, {'CLAUDE_CONFIG_DIR': td}):
            path = os.path.join(td, '.claude.json')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump({'mcpServers': {'other': {'type': 'http',
                                                    'url': 'http://other'}}}, f)
            out = brain._ai_write_client('claude', 'sk-memex-api-cl',
                                         'http://127.0.0.1:8765/mcp')
            self.assertTrue(out['ok'], out)
            self.assertTrue(os.path.isfile(out['backup']))
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.assertIn('other', data['mcpServers'])
            self.assertEqual(data['mcpServers']['memex']['type'], 'http')
            self.assertIn('Bearer sk-memex-api-cl',
                          data['mcpServers']['memex']['headers']['Authorization'])


if __name__ == '__main__':
    unittest.main()
