# -*- coding: utf-8 -*-
"""第 446 项：Claude Desktop / Codex 接入、stdio 桥、确认弹窗的兜底行为。"""
import io
import json
import os
import sys
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import brain


class AiDesktop446(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_claude_desktop_merges_stdio_entry(self):
        cfg = self.dir / 'claude_desktop_config.json'
        cfg.write_text(json.dumps({'mcpServers': {'gety': {'command': 'x'}},
                                   'preferences': {'coworkWebSearchEnabled': True}}),
                       encoding='utf-8')
        out = brain._ai_write_claude_desktop('sk-a', 'http://127.0.0.1:8765/mcp', path=cfg)
        self.assertTrue(out['ok'], out)
        root = json.loads(cfg.read_text(encoding='utf-8'))
        self.assertTrue(root['preferences']['coworkWebSearchEnabled'])
        self.assertEqual(root['mcpServers']['gety']['command'], 'x')
        memex = root['mcpServers']['memex']
        self.assertIn('mcp-stdio', memex['args'])
        self.assertEqual(memex['env']['MEMEX_KEY'], 'sk-a')
        self.assertEqual(memex['env']['MEMEX_URL'], 'http://127.0.0.1:8765/mcp')
        self.assertTrue(list(self.dir.glob('claude_desktop_config.json.bak-*')), '应留备份')

    def test_codex_block_replace_keeps_other_keys(self):
        cfg = self.dir / 'config.toml'
        cfg.write_text('model = "gpt-5"\n\n[mcp_servers.memex]\ncommand = "old"\n\n'
                       '[mcp_servers.other]\ncommand = "keep"\n', encoding='utf-8')
        out = brain._ai_write_codex('sk-b', 'http://127.0.0.1:8765/mcp', path=cfg)
        self.assertTrue(out['ok'], out)
        txt = cfg.read_text(encoding='utf-8')
        self.assertIn('model = "gpt-5"', txt)
        self.assertIn('[mcp_servers.other]', txt)
        self.assertEqual(txt.count('[mcp_servers.memex]'), 1)
        self.assertNotIn('"old"', txt)
        self.assertIn('MEMEX_KEY = "sk-b"', txt)

    def test_stdio_bridge_relays_response(self):
        seen = {}

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(n) or b'{}')
                seen['auth'] = self.headers.get('Authorization')
                seen['method'] = body.get('method')
                payload = json.dumps({'jsonrpc': '2.0', 'id': body.get('id'),
                                      'result': {'ok': True}}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass

        srv = HTTPServer(('127.0.0.1', 0), H)
        import threading
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = 'http://127.0.0.1:%d/mcp' % srv.server_address[1]
        old_in, old_out, old_env = sys.stdin, sys.stdout, dict(os.environ)
        try:
            sys.stdin = io.StringIO('{"jsonrpc":"2.0","id":7,"method":"ping"}\n')
            sys.stdout = io.StringIO()
            rc = brain.ai_stdio_bridge(url, 'sk-c')
            out = sys.stdout.getvalue()
        finally:
            sys.stdin, sys.stdout = old_in, old_out
            os.environ.clear()
            os.environ.update(old_env)
            srv.shutdown()
        self.assertEqual(rc, 0)
        self.assertEqual(seen['method'], 'ping')
        self.assertEqual(seen['auth'], 'Bearer sk-c')
        self.assertIn('"id": 7', out)

    def test_popup_disabled_by_default(self):
        self.assertFalse(brain.AI_POPUP)
        if brain.ai_approve is not None:
            self.assertTrue(brain.ai_approve.available() in (True, False))


if __name__ == '__main__':
    unittest.main()
