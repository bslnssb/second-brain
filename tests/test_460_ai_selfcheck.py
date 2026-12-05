# -*- coding: utf-8 -*-
"""第 460 项：Claude Desktop 免登录自检。

不启 Claude Desktop、不登录账号：只验配置文件结构 + 真正拉起 --mcp-stdio 桥。
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class TestClaudeSelfcheck(unittest.TestCase):
    def test_missing_config(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            r = brain._ai_selfcheck_claude(Path(td) / 'nope.json')
        self.assertFalse(r['ok'])
        self.assertEqual('config', r['checks'][0]['id'])
        self.assertIn('not found', r['hint'])

    def test_invalid_json(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'claude_desktop_config.json'
            p.write_text('{oops', encoding='utf-8')
            r = brain._ai_selfcheck_claude(p)
        self.assertFalse(r['ok'])
        self.assertIn('invalid JSON', r['hint'])

    def test_missing_entry(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'claude_desktop_config.json'
            p.write_text('{"mcpServers": {"gety": {}}}', encoding='utf-8')
            r = brain._ai_selfcheck_claude(p)
        self.assertFalse(r['ok'])
        self.assertIn('mcpServers.memex', r['hint'])

    def test_bad_command(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'claude_desktop_config.json'
            p.write_text(json.dumps({'mcpServers': {'memex': {
                'command': str(Path(td) / 'missing.exe'),
                'args': ['--mcp-stdio'],
                'env': {'MEMEX_URL': 'http://127.0.0.1:8765/mcp', 'MEMEX_KEY': 'sk-x'},
            }}}), encoding='utf-8')
            r = brain._ai_selfcheck_claude(p)
        self.assertFalse(r['ok'])
        self.assertTrue(any(c['id'] == 'command' and not c['ok'] for c in r['checks']))

    def test_valid_config_launches_fake_stdio_bridge(self):
        import brain
        stub = (
            "import sys, json\n"
            "for line in sys.stdin:\n"
            "    try: req=json.loads(line)\n"
            "    except Exception: continue\n"
            "    m=req.get('method')\n"
            "    if m=='initialize':\n"
            "        out={'jsonrpc':'2.0','id':req.get('id'),'result':"
            "{'protocolVersion':'2025-06-18','serverInfo':{'name':'memex'},'capabilities':{}}}\n"
            "    elif m=='tools/list':\n"
            "        out={'jsonrpc':'2.0','id':req.get('id'),'result':{'tools':"
            "[{'name':'SearchLocalFiles'},{'name':'GetDoc'},{'name':'ListConnectors'}]}}\n"
            "    else: continue\n"
            "    print(json.dumps(out, ensure_ascii=False), flush=True)\n"
        )
        with tempfile.TemporaryDirectory() as td:
            script = Path(td) / 'stub_bridge.py'
            script.write_text(stub, encoding='utf-8')
            p = Path(td) / 'claude_desktop_config.json'
            p.write_text(json.dumps({'mcpServers': {'memex': {
                'command': sys.executable,
                'args': [str(script), '--mcp-stdio'],
                'env': {'MEMEX_URL': 'http://127.0.0.1:8765/mcp', 'MEMEX_KEY': 'sk-test'},
            }}}), encoding='utf-8')
            r = brain._ai_selfcheck_claude(p)
        self.assertTrue(r['ok'], r)
        self.assertEqual(3, len(r['tools']))
        self.assertIn('SearchLocalFiles', r['tools'])
        self.assertNotIn('sk-test', json.dumps(r, ensure_ascii=False))


class TestCodexSelfcheck(unittest.TestCase):
    def test_missing_config(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            r = brain._ai_selfcheck_codex(Path(td) / 'nope.toml')
        self.assertFalse(r['ok'])
        self.assertEqual('config', r['checks'][0]['id'])
        self.assertIn('not found', r['hint'])

    def test_invalid_toml(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'config.toml'
            p.write_text('[mcp_servers.memex\n', encoding='utf-8')
            r = brain._ai_selfcheck_codex(p)
        self.assertFalse(r['ok'])
        self.assertIn('invalid TOML', r['hint'])

    def test_valid_config_launches_fake_stdio_bridge(self):
        import brain
        stub = (
            "import sys, json\n"
            "for line in sys.stdin:\n"
            "    try: req=json.loads(line)\n"
            "    except Exception: continue\n"
            "    m=req.get('method')\n"
            "    if m=='initialize':\n"
            "        out={'jsonrpc':'2.0','id':req.get('id'),'result':"
            "{'protocolVersion':'2025-06-18','serverInfo':{'name':'memex'},'capabilities':{}}}\n"
            "    elif m=='tools/list':\n"
            "        out={'jsonrpc':'2.0','id':req.get('id'),'result':{'tools':"
            "[{'name':'SearchLocalFiles'},{'name':'GetDoc'},{'name':'ListConnectors'}]}}\n"
            "    else: continue\n"
            "    print(json.dumps(out, ensure_ascii=False), flush=True)\n"
        )
        with tempfile.TemporaryDirectory() as td:
            script = Path(td) / 'stub_bridge.py'
            script.write_text(stub, encoding='utf-8')
            p = Path(td) / 'config.toml'
            p.write_text(
                '[mcp_servers.memex]\n'
                'command = ' + json.dumps(sys.executable) + '\n'
                'args = [' + ', '.join(json.dumps(a) for a in (str(script), '--mcp-stdio')) + ']\n'
                'env = { MEMEX_URL = "http://127.0.0.1:8765/mcp", MEMEX_KEY = "sk-test" }\n',
                encoding='utf-8',
            )
            r = brain._ai_selfcheck_codex(p)
        self.assertTrue(r['ok'], r)
        self.assertEqual('codex', r['app'])
        self.assertEqual(3, len(r['tools']))
        self.assertNotIn('sk-test', json.dumps(r, ensure_ascii=False))

    def test_dispatch(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            r = brain.ai_selfcheck('codex', Path(td) / 'nope.toml')
        self.assertEqual('codex', r['app'])
        self.assertFalse(r['ok'])


if __name__ == '__main__':
    unittest.main()
