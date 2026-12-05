# -*- coding: utf-8 -*-
"""第 450 项：14 个 AI 卡挨个实测时发现的两个坑。

1) Claude Desktop 的 args 是 --mcp-stdio，cli 以前只认 mcp-stdio（不带横线），
   客户端一起来就被当成未知命令、打一行 __doc__ 就退出。
2) 安装探测把「配置文件存在」当成「装了」，会导致连完一次之后永远显示已安装。
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestStdioFlag(unittest.TestCase):
    def test_dash_flag_speaks_jsonrpc(self):
        env = dict(os.environ)
        env.update({
            'MEMEX_URL': 'http://127.0.0.1:9/mcp',   # 故意连不上，只要它能回 JSON-RPC 错误
            'MEMEX_KEY': 'sk-test',
            'PYTHONIOENCODING': 'utf-8',
        })
        req = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                          "clientInfo": {"name": "t", "version": "1"}}}
        p = subprocess.run([sys.executable, str(ROOT / 'brain.py'), '--mcp-stdio'],
                           input=(json.dumps(req) + '\n').encode(),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env=env, timeout=60)
        lines = [x for x in p.stdout.decode('utf-8', 'replace').splitlines() if x.strip()]
        self.assertTrue(lines, 'stdio 桥一行都没输出')
        first = json.loads(lines[0])          # 不是 JSON 就会抛，正好卡住「打 __doc__ 就退出」
        self.assertEqual('2.0', first.get('jsonrpc'))
        self.assertIn('error', first)


class TestStdioUtf8(unittest.TestCase):
    def test_chinese_query_survives_cp936_stdin(self):
        """窗口化 exe 的 stdin 是 cp936，中文 JSON 必须按 UTF-8 解，不然搜 0 条。"""
        import urllib.request
        try:
            req = urllib.request.Request(
                'http://127.0.0.1:8765/api/ai_integrations',
                headers={'Sec-Fetch-Site': 'same-origin'})
            data = json.loads(urllib.request.urlopen(req, timeout=5).read())
        except Exception:
            self.skipTest('本机 8765 没在跑，跳过')
        items = data.get('items') or []
        if not items:
            self.skipTest('没有可用密钥')
        key = str(items[0].get('key') or '')
        env = dict(os.environ)
        env.update({'MEMEX_URL': 'http://127.0.0.1:8765/mcp',
                    'MEMEX_KEY': key})
        env.pop('PYTHONIOENCODING', None)
        msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "SearchLocalFiles",
                          "arguments": {"query": "交接文档", "limit": 2}}}
        p = subprocess.run([sys.executable, str(ROOT / 'brain.py'), '--mcp-stdio'],
                           input=(json.dumps(msg, ensure_ascii=False) + '\n').encode('utf-8'),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env=env, timeout=60)
        d = json.loads(p.stdout.decode('utf-8'))
        body = json.loads(d['result']['content'][0]['text'])
        self.assertEqual('交接文档', body.get('query'))


class TestDshRoundtrip(unittest.TestCase):
    def test_write_then_remove_restores_file(self):
        sys.path.insert(0, str(ROOT))
        import brain
        with tempfile.TemporaryDirectory() as td:
            prof = Path(td, 'profiles', 'desktop')
            prof.mkdir(parents=True)
            f = prof / 'cordis.patch.yml'
            base = "- id: something\n  name: 'x'\n"
            f.write_text(base, encoding='utf-8')
            old = os.environ.get('DSH_HOME')
            os.environ['DSH_HOME'] = td
            try:
                self.assertEqual(str(f), str(brain._ai_dsh_patch_path()))
                w = brain._ai_write_dsh('sk-test', 'http://127.0.0.1:8765/mcp')
                self.assertTrue(w.get('ok'), w)
                self.assertIn('mcp-memex', f.read_text(encoding='utf-8'))
                self.assertTrue(brain._ai_app_connected('dsh'))
                d = brain._ai_remove_dsh(f)
                self.assertTrue(d.get('ok'), d)
                self.assertNotIn('mcp-memex', f.read_text(encoding='utf-8'))
                self.assertFalse(brain._ai_app_connected('dsh'))
            finally:
                if old is None:
                    os.environ.pop('DSH_HOME', None)
                else:
                    os.environ['DSH_HOME'] = old


class TestInstallProbe(unittest.TestCase):
    def test_config_file_alone_is_not_installed(self):
        sys.path.insert(0, str(ROOT))
        import brain
        with tempfile.TemporaryDirectory() as td:
            old = os.environ.get('USERPROFILE'), os.environ.get('APPDATA')
            os.environ['USERPROFILE'] = td
            os.environ['APPDATA'] = td
            try:
                Path(td, '.claude.json').write_text('{}', encoding='utf-8')
                Path(td, '.codex').mkdir()
                self.assertFalse(brain._ai_app_installed('claude_code'))
                self.assertFalse(brain._ai_app_installed('codex'))
            finally:
                for k, v in zip(('USERPROFILE', 'APPDATA'), old):
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v


if __name__ == '__main__':
    unittest.main()
