# -*- coding: utf-8 -*-
"""第 494 项：匿名使用统计（默认关闭、只发计数、24h 节流）。"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import error_report
import feature_metrics as M
import usage_report as U


class UsageReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.old_er = dict(error_report._CTX)
        self.old_m = M._CTX['dir']
        error_report.configure(self.d, 'v0.9.84')
        M.reset()
        M.configure(self.d)
        M.add('translate', 'ok', ms=50)
        M.add('translate', 'fail', ms=900, err='timeout')
        U.configure(self.d, 'v0.9.84')
        U._save({**U.DEFAULTS})

    def tearDown(self):
        error_report._CTX.update(self.old_er)
        M.reset()
        M.configure(self.old_m)
        self.tmp.cleanup()

    def test_default_on_and_preview_shape(self):
        st = U.status()
        self.assertTrue(st['share'])
        self.assertFalse(st['pending'])
        text = U.preview()['text']
        data = json.loads(text)
        self.assertEqual('usage', data['kind'])
        self.assertEqual('v0.9.84', data['version'])
        self.assertEqual('SecondBrain', data['app'])
        self.assertTrue(data['features'])
        self.assertNotIn(str(self.d), text)
        self.assertNotIn('C:\\\\', text)
        self.assertNotIn('timeout', text)       # 最近错误文本不随统计外发
        self.assertIn('p95', text)

    def test_off_never_posts(self):
        U._save({**U.DEFAULTS, 'share': False})
        with mock.patch.object(error_report, 'endpoints', return_value=['https://x']), \
                mock.patch.object(error_report, 'post_anonymous') as post:
            U.maybe_send(True)
        post.assert_not_called()

    def test_on_sends_once_then_cooldown(self):
        U._save({**U.load_conf(), 'share': True})
        with mock.patch.object(error_report, 'endpoints', return_value=['https://x']), \
                mock.patch.object(error_report, 'post_anonymous', return_value=(True, '')) as post:
            st = U.maybe_send(True)
            self.assertEqual(1, st['sent'])
            self.assertTrue(st['last_sent'])
            # 24h 内普通调用不再发
            st2 = U.maybe_send(False)
            self.assertEqual(1, st2['sent'])
            self.assertEqual(1, post.call_count)
            # 强制发送仍可再发一次
            st3 = U.maybe_send(True)
            self.assertEqual(2, st3['sent'])

    def test_failure_keeps_switch_on(self):
        U._save({**U.load_conf(), 'share': True})
        with mock.patch.object(error_report, 'endpoints', return_value=['https://x']), \
                mock.patch.object(error_report, 'post_anonymous', return_value=(False, 'boom')):
            st = U.maybe_send(True)
        self.assertTrue(st['share'])
        self.assertEqual(1, st['fail'])
        self.assertIn('boom', st['last_error'])
        self.assertEqual(0, st['sent'])

    def test_missing_endpoint_does_not_post(self):
        U._save({**U.load_conf(), 'share': True})
        with mock.patch.object(error_report, 'endpoints', return_value=[]), \
                mock.patch.object(error_report, 'post_anonymous') as post:
            st = U.maybe_send(True)
        post.assert_not_called()
        self.assertEqual('', st['last_sent'])
        self.assertIn('接收端', st['last_error'])

    def test_status_never_leaks_endpoint_url(self):
        with mock.patch.object(error_report, 'endpoints', return_value=['https://secret.example/x?token=t']):
            st = U.status()
        self.assertTrue(st['endpoint'])
        self.assertNotIn('secret', json.dumps(st, ensure_ascii=False))

    def test_last_error_scrubs_endpoint_url(self):
        U._save({**U.DEFAULTS, 'last_error': 'URLError: https://secret.example/x?token=t'})
        st = U.status()
        self.assertNotIn('secret', json.dumps(st, ensure_ascii=False))
        self.assertIn('[endpoint]', st['last_error'])


    def test_http_usage_get_and_preview(self):
        """真 HTTP：GET 状态要能返回 JSON，POST 预览不能空响应（第 494 项实际踩过）。"""
        import brain

        srv = brain.make_server(0)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d' % port
        hdr = {'Sec-Fetch-Site': 'same-origin', 'Content-Type': 'application/json'}

        def req(path, data=None):
            r = urllib.request.Request(
                base + path,
                data=json.dumps(data).encode() if data is not None else None,
                headers=hdr,
                method='POST' if data is not None else 'GET')
            with urllib.request.urlopen(r, timeout=8) as resp:
                return resp.status, resp.read()

        old_dir, old_ver = U._CTX['dir'], U._CTX['version']
        try:
            code, raw = req('/api/usage')
            self.assertEqual(200, code)
            d = json.loads(raw)
            self.assertIsInstance(d.get('share'), bool)

            code, raw = req('/api/usage', {'op': 'preview'})
            self.assertEqual(200, code)
            d = json.loads(raw)
            self.assertTrue(d.get('ok'))
            self.assertIn('"kind": "usage"', d.get('text') or '')
        finally:
            srv.shutdown()
            srv.server_close()
            U.configure(old_dir, old_ver)


if __name__ == '__main__':
    unittest.main()
