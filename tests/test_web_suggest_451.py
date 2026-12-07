# -*- coding: utf-8 -*-
"""第 451 项：网络搜索联想词。

对标 Listary：输关键词直接出一列候选，Ctrl+1..9 直选。这里只测后端：
provider 映射、三家解析、失败降级、缓存。
"""
import io
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import brain  # noqa: E402


class _Resp:
    def __init__(self, raw):
        self._raw = raw
        self.status = 200

    def read(self, n=0):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class SuggestTest(unittest.TestCase):
    def setUp(self):
        self._old_urlopen = brain.netproxy.urlopen
        self._old_fetch = brain._web_sug_fetch
        brain._WEB_SUG_CACHE.clear()

    def tearDown(self):
        brain.netproxy.urlopen = self._old_urlopen
        brain._web_sug_fetch = self._old_fetch
        brain._WEB_SUG_CACHE.clear()

    def _feed(self, raw):
        brain.netproxy.urlopen = lambda req, timeout=0: _Resp(raw)

    def test_provider_map_and_unknown(self):
        self.assertEqual(brain._WEB_SUG_DS.get('g'), 'google')
        self.assertEqual(brain._WEB_SUG_DS.get('b'), 'baidu')
        # 没有公开 suggest 的引擎：不请求、不报错，回空表
        r = brain.web_suggest('gh', 'listary')
        self.assertFalse(r['ok'])
        self.assertEqual(r['items'], [])

    def test_empty_query_does_not_request(self):
        called = []
        brain._web_sug_fetch = lambda p, q: called.append((p, q)) or []
        r = brain.web_suggest('g', '   ')
        self.assertEqual(called, [])
        self.assertEqual(r['items'], [])

    def test_single_char_still_requests_suggestions(self):
        """第 490 项：中文单字（“大”“猫”）也要出联想，不能只在 >=2 字时请求。"""
        self.assertIn('if(q) sugFetch(q);', brain.MINI_TPL)
        self.assertNotIn('if(q.length>=2) sugFetch(q);', brain.MINI_TPL)

    def test_google_parse(self):
        self._feed(json.dumps(['listary', ['listary', 'listary pro']]).encode())
        r = brain.web_suggest('g', 'listary')
        self.assertTrue(r['ok'])
        self.assertEqual(r['items'], ['listary', 'listary pro'])

    def test_baidu_parse_g_objects(self):
        raw = json.dumps({'q': 'listary', 'g': [{'type': 'sug', 'q': 'listary下载'},
                                                {'type': 'sug', 'q': 'listary pro'}]},
                         ensure_ascii=False).encode('utf-8')
        self._feed(raw)
        r = brain.web_suggest('b', 'listary')
        self.assertEqual(r['items'], ['listary下载', 'listary pro'])

    def test_wikipedia_parse(self):
        raw = json.dumps(['listary', ['Listary', 'Listeria']], ensure_ascii=False).encode()
        self._feed(raw)
        r = brain.web_suggest('wiki', 'listary')
        self.assertEqual(r['items'], ['Listary', 'Listeria'])

    def test_broken_response_degrades(self):
        self._feed(b'<html>blocked</html>')
        r = brain.web_suggest('bing', 'listary')
        self.assertFalse(r['ok'])
        self.assertEqual(r['items'], [])

    def test_cache_hits_do_not_refetch(self):
        calls = []
        brain._web_sug_fetch = lambda p, q: calls.append(q) or ['a', 'b']
        brain.web_suggest('g', 'cache-me')
        brain.web_suggest('g', 'cache-me')
        self.assertEqual(len(calls), 1)
        # 大小写不同也算同一次（缓存 key 统一小写）
        brain.web_suggest('g', 'CACHE-ME')
        self.assertEqual(len(calls), 1)

    def test_empty_results_are_not_cached(self):
        # 第 471 项：一次超时返回空表后，下一次必须重新请求，不能锁死 120 秒。
        calls = []

        def fake(p, q):
            calls.append(q)
            return [] if len(calls) == 1 else ['后来才有']

        brain._web_sug_fetch = fake
        self.assertEqual(brain.web_suggest('wiki', 'xxxx论文')['items'], [])
        self.assertEqual(brain.web_suggest('wiki', 'xxxx论文')['items'], ['后来才有'])
        self.assertEqual(len(calls), 2)

    def test_wikipedia_empty_prefix_falls_back_to_fulltext(self):
        # 第 471 项：前缀没命中时用全文搜索补标题，不再只剩「原词」一行。
        self._feed(json.dumps(['相对论', []], ensure_ascii=False).encode())
        old = brain._wiki_search_titles
        brain._wiki_search_titles = lambda q, limit=9: ['相对论', '广义相对论']
        try:
            r = brain.web_suggest('wiki', '爱因斯坦相对论')
        finally:
            brain._wiki_search_titles = old
        self.assertEqual(r['items'], ['相对论', '广义相对论'])

    def test_wikipedia_gets_longer_timeout(self):
        seen = {}

        def fake(req, timeout=0):
            seen['timeout'] = timeout
            return _Resp(json.dumps(['x', ['X']], ensure_ascii=False).encode())

        brain.netproxy.urlopen = fake
        brain.web_suggest('wiki', '早上好')
        self.assertGreaterEqual(seen['timeout'], 4.5)

    def test_delete_exits_web_mode_when_input_is_empty(self):
        # 第 472 项：引擎模式里输入框已空时，删除/退格键要退出网搜状态。
        src = open(os.path.join(ROOT, 'brain.py'), encoding='utf-8').read()
        self.assertIn("(k==='Backspace'||k==='Delete') && WEB_MODE && !Q.value", src)
        self.assertIn('leaveWeb();\n    schedule();', src)

    def test_limit_caps_items(self):
        brain._web_sug_fetch = lambda p, q: ['x%d' % i for i in range(30)]
        r = brain.web_suggest('g', 'many', 9)
        self.assertEqual(len(r['items']), 9)


if __name__ == '__main__':
    unittest.main()
