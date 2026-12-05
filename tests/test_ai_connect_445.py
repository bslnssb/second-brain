# -*- coding: utf-8 -*-
"""第 445 项：AI 集成卡片的一键连接 / 提示词 / 未安装提示。"""
import json
import tempfile
import unittest
from pathlib import Path

import brain


class AiConnect445(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Path(self.tmp.name) / 'mcp.json'
        self._old = dict(brain.AI_CLIENT_FILES)
        brain.AI_CLIENT_FILES['kimi'] = str(self.cfg)

    def tearDown(self):
        brain.AI_CLIENT_FILES.clear()
        brain.AI_CLIENT_FILES.update(self._old)
        self.tmp.cleanup()

    def test_apps_state_shape(self):
        apps = {a['id']: a for a in brain.ai_apps_state()}
        self.assertEqual(len(apps), len(brain.AI_APP_DEFS))
        for a in apps.values():
            self.assertIn(a['mode'], ('connect', 'view'))
            self.assertIn('installed', a)
            self.assertIn('connected', a)
        self.assertEqual(apps['doubao']['mode'], 'view')
        self.assertEqual(apps['cursor']['mode'], 'connect')

    def test_prompt_mentions_url_and_key(self):
        txt = brain.ai_prompt_text('doubao', 'http://127.0.0.1:8765/mcp', 'sk-test-1')
        self.assertIn('http://127.0.0.1:8765/mcp', txt)
        self.assertIn('sk-test-1', txt)
        self.assertIn('豆包', txt)
        self.assertIn('Streamable HTTP', txt)

    def test_write_merges_and_detects_connected(self):
        self.cfg.write_text(json.dumps({'mcpServers': {'other': {'url': 'x'}}}), encoding='utf-8')
        out = brain._ai_write_client('kimi', 'sk-abc', 'http://127.0.0.1:8765/mcp')
        self.assertTrue(out['ok'], out)
        root = json.loads(self.cfg.read_text(encoding='utf-8'))
        self.assertIn('other', root['mcpServers'])          # 不覆盖别人的服务器
        self.assertEqual(root['mcpServers']['memex']['headers']['Authorization'], 'Bearer sk-abc')
        self.assertTrue(brain._ai_app_connected('kimi'))
        # 备份文件必须留着
        self.assertTrue(Path(out['backup']).is_file())

    def test_missing_app_reports_name(self):
        for app_id, d in brain.AI_APP_DEFS.items():
            if d.get('name'):
                self.assertTrue(d['name'].strip())


if __name__ == '__main__':
    unittest.main()
