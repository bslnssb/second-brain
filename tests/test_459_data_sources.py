# -*- coding: utf-8 -*-
"""第 459 项：任意来源 / 自定义连接器 的纯逻辑测试。"""
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import data_sources as ds


class Handler(BaseHTTPRequestHandler):
    last_auth = ''

    def do_GET(self):  # noqa: N802
        Handler.last_auth = self.headers.get('Authorization') or ''
        if self.path.startswith('/bad'):
            self.send_response(500)
            self.end_headers()
            return
        payload = {
            'data': {
                'items': [
                    {'name': 'Alpha', 'href': 'https://example.com/a',
                     'desc': 'first', 'file': '/tmp/a'},
                    {'name': 'Beta', 'href': '', 'desc': '', 'file': '\\\\nas\\b'},
                    {'name': '', 'href': '', 'desc': '', 'file': ''},
                ]
            }
        }
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class TestDataSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.th.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def test_defaults_public_hides_token(self):
        cfg = ds.normalize({})
        self.assertTrue(cfg['on'] and cfg['browser'] and cfg['nas'])
        cfg = ds.normalize({'custom': [{
            'id': 'c1', 'name': 'Work', 'url': 'https://x/{query}',
            'token': 'secret'}]})
        pub = ds.public_config(cfg)
        self.assertNotIn('token', pub['custom'][0])
        self.assertTrue(pub['custom'][0]['token_set'])

    def test_normalize_preserves_token_and_validates(self):
        prev = {'custom': [{'id': 'c1', 'name': 'Work',
                            'url': 'https://x/{query}', 'token': 'old'}]}
        cfg = ds.normalize({'custom': [{'id': 'c1', 'name': 'Work',
                                         'url': 'https://x/{query}', 'token': ''}]}, prev)
        self.assertEqual('old', cfg['custom'][0]['token'])
        for bad in (
            {'custom': [{'name': 'x', 'url': 'https://x/no-placeholder'}]},
            {'custom': [{'name': 'x', 'url': 'file:///x/{query}'}]},
            {'custom': [{'name': 'x', 'url': 'https://x/{query}', 'id': 'bad id!'}]},
        ):
            # id 不合法会重新生成，不算错误；真正该拒的是 URL
            if bad['custom'][0]['url'].startswith('https://x/{query}'):
                ds.normalize(bad)
            else:
                with self.assertRaises(ValueError):
                    ds.normalize(bad)

    def test_browser_history(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'History'
            con = sqlite3.connect(str(p))
            con.execute('CREATE TABLE urls(url TEXT,title TEXT,last_visit_time INTEGER,visit_count INTEGER)')
            now = int((time.time() + 11644473600) * 1_000_000)
            con.execute('INSERT INTO urls VALUES(?,?,?,?)',
                        ('https://example.com/memex', 'Memex docs', now, 3))
            con.execute('INSERT INTO urls VALUES(?,?,?,?)',
                        ('https://other.com/x', 'Other', now - 10_000_000, 1))
            con.commit()
            con.close()
            rows = ds.search_browser('memex', 8, [{'browser': 'Chrome', 'profile': 'Default',
                                                   'path': str(p)}])
            self.assertEqual(1, len(rows))
            self.assertEqual('Memex docs', rows[0]['title'])
            self.assertEqual('Chrome', rows[0]['browser'])

    def test_custom_mapping_and_bearer(self):
        conn = {'name': 'Local', 'url': 'http://127.0.0.1:%d/search?q={query}' % self.port,
                'token': 'abc', 'items_path': 'data.items',
                'title_field': 'name', 'url_field': 'href',
                'snippet_field': 'desc', 'path_field': 'file'}
        rows = ds.query_custom(conn, 'abc', 8)
        self.assertEqual('Bearer abc', Handler.last_auth)
        self.assertEqual(2, len(rows))
        self.assertEqual('Alpha', rows[0]['title'])
        self.assertEqual('https://example.com/a', rows[0]['url'])
        self.assertEqual('first', rows[0]['snippet'])
        self.assertEqual('\\\\nas\\b', rows[1]['path'])

    def test_custom_http_error(self):
        conn = {'name': 'Bad', 'url': 'http://127.0.0.1:%d/bad?q={query}' % self.port}
        with self.assertRaises(RuntimeError):
            ds.query_custom(conn, 'x', 8)

    def test_nas_roots(self):
        roots = ds.nas_roots(['\\\\NAS\\share', '//nas2/share/', 'C:\\local', '\\\\NAS\\share\\'])
        self.assertEqual(['\\\\NAS\\share', '\\\\nas2\\share'], roots)

    def test_like_pattern(self):
        self.assertEqual('%a\\%b%', ds.like_pattern('a%b'))
        self.assertEqual('%a\\\\b%', ds.like_pattern('a\\b'))

    def test_file_url_becomes_path(self):
        link, path = ds._safe_link('file:///D:/x/%E6%8A%A5%E5%91%8A.pdf')
        self.assertEqual('', link)
        self.assertTrue(path.endswith('报告.pdf'))
        link2, path2 = ds._safe_link('chrome://settings')
        self.assertEqual(('', ''), (link2, path2))


if __name__ == '__main__':
    unittest.main()
