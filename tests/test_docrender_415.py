# -*- coding: utf-8 -*-
"""第 415 项（P2）：Office 转换线程必须自己初始化 COM。

真机 smoke 抓到的 bug：`_loop` 线程 `_co()` 过，但看门狗把实际转换放到
`doc-conv` 新线程里，新线程没 CoInitialize → DispatchEx 全失败 →
Word/PPT 永远只显示「没有可用的 Office/WPS 引擎」。
"""
import threading
import unittest
from unittest import mock

import doc_render


class DocRenderCom415(unittest.TestCase):

    def test_convert_thread_calls_co(self):
        calls = []

        def fake_co():
            calls.append(threading.current_thread().name)
            return True

        with mock.patch.object(doc_render, '_co', side_effect=fake_co), \
                mock.patch.object(doc_render, '_convert_one', return_value=True):
            ok = doc_render._run_convert('word', 'dummy.docx', 'dummy.pdf', {})

        self.assertTrue(ok)
        self.assertTrue(calls, '转换线程没调用 _co()')
        self.assertTrue(any(n != 'MainThread' for n in calls),
                        'COM 初始化只发生在主线程，work 线程没有初始化：%s' % calls)


if __name__ == '__main__':
    unittest.main()
