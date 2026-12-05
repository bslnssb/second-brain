# -*- coding: utf-8 -*-
"""第 447 项：局域网开关的边界 —— 只开 MCP/REST，界面接口不给外面。"""
import unittest

import brain


class Lan447(unittest.TestCase):
    def test_loopback_detect(self):
        self.assertTrue(brain._peer_loopback('127.0.0.1'))
        self.assertTrue(brain._peer_loopback('::1'))
        self.assertFalse(brain._peer_loopback('192.168.31.44'))
        self.assertFalse(brain._peer_loopback(''))

    def test_only_ai_paths(self):
        self.assertTrue(brain._lan_ai_path('/mcp'))
        self.assertTrue(brain._lan_ai_path('/mcp/'))
        self.assertTrue(brain._lan_ai_path('/api/v1/search'))
        self.assertTrue(brain._lan_ai_path('/api/v1/search?q=x'))
        for bad in ('/api/files', '/api/shell_open', '/api/ai_connect', '/', '/api/ping'):
            self.assertFalse(brain._lan_ai_path(bad), bad)

    def test_urls_shape(self):
        urls = brain._lan_urls(8765)
        self.assertIsInstance(urls, list)
        for u in urls:
            self.assertTrue(u.startswith('http://'))
            self.assertTrue(u.endswith(':8765/mcp'))
            self.assertNotIn('127.0.0.1', u)


if __name__ == '__main__':
    unittest.main()
