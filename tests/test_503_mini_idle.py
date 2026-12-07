# -*- coding: utf-8 -*-
"""503：闲置后第一次搜索卡住的回归。

根因有三层，测试各钉一条：
1. WebView2 隐藏窗口被后台节流 —— 启动参数必须带 disable-background-timer-throttling；
2. 快搜窗 fetch 没有超时/取消 —— 模板里必须是 mfetch + AbortController，且收起时 abort；
3. 语义缓存冷读 —— 没预热时 semantic_search_fast 必须立刻回空并踢预热，不能等 500 MB 落内存。
"""
import os
import re
import unittest
from unittest import mock

import app_window
import brain
import semantic


HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


class WebViewFlagsTest(unittest.TestCase):
    def test_background_throttling_off(self):
        old = os.environ.get('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS')
        try:
            os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--disable-component-update'
            app_window._component_update_off()
            args = os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']
            self.assertIn('--disable-background-timer-throttling', args)
            self.assertIn('--disable-backgrounding-occluded-windows', args)
            self.assertIn('--disable-renderer-backgrounding', args)
            # 幂等：再跑一次不能重复追加
            app_window._component_update_off()
            again = os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']
            self.assertEqual(args, again)
        finally:
            if old is None:
                os.environ.pop('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', None)
            else:
                os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = old


class MiniTemplateTest(unittest.TestCase):
    def test_timeout_and_abort(self):
        tpl = brain.MINI_TPL
        self.assertIn('function mfetch(', tpl)
        self.assertIn("window.__onHide=function(){ abortMiniReq(); };", tpl)
        self.assertIn("mfetch('/api/mini?q='+encodeURIComponent(v)+'&scope=", tpl)
        self.assertIn("mfetch(u,12000)", tpl)
        self.assertIn('new AbortController()', tpl)
        # 旧的裸 fetch 搜索不能再回来（不能误伤 mfetch）
        self.assertIsNone(re.search(r"(?<!m)fetch\('/api/mini\?q='", tpl))

    def test_page_watchdog_and_ready_flag(self):
        tpl = brain.MINI_TPL
        # 大页面只收到半截时，主脚本整体不执行：先跑的小看门狗必须能自动重载
        self.assertIn('window.__miniReady = true;', tpl)
        self.assertIn("if (window.__miniReady) return;", tpl)
        self.assertIn('location.reload()', tpl)

    def test_html_response_has_length_and_closes(self):
        with open(os.path.join(ROOT, 'brain.py'), encoding='utf-8') as f:
            src = f.read()
        self.assertIn("self.send_header('Content-Length', str(len(body)))", src)
        self.assertIn("self.send_header('Connection', 'close')", src)

    def test_hide_aborts(self):
        with open(os.path.join(ROOT, 'app_window.py'), encoding='utf-8') as f:
            src = f.read()
        i = src.index('def hide_mini(self):')
        block = src[i:i + 600]
        self.assertIn('__onHide', block)


class SemanticWarmTest(unittest.TestCase):
    def test_not_warm_is_fast_and_pokes(self):
        old_cache = semantic._CACHE
        try:
            semantic._CACHE = None
            with mock.patch.object(semantic, 'warm_async') as warm, \
                    mock.patch.object(semantic, 'search') as search:
                got = brain.semantic_search_fast('简历', limit=6)
            self.assertEqual(got, [])
            search.assert_not_called()
            warm.assert_called_once()
        finally:
            semantic._CACHE = old_cache

    def test_warm_flag(self):
        old = semantic._CACHE
        try:
            semantic._CACHE = None
            self.assertFalse(semantic.is_warm())
            semantic._CACHE = (None, None, None)
            self.assertTrue(semantic.is_warm())
        finally:
            semantic._CACHE = old


if __name__ == '__main__':
    unittest.main()
