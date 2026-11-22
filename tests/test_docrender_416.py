# -*- coding: utf-8 -*-
"""第 416 项：孤儿 WPS/Office 自动化实例回收 + Office 失败原因翻译。"""
import os
import time
import unittest
from types import SimpleNamespace
from unittest import mock

import doc_render


def proc(pid, ppid, name='wpp.exe', age=60, cmd=('/Automation', '-Embedding')):
    return {'pid': pid, 'ppid': ppid, 'name': name,
            'create_time': time.time() - age, 'cmdline': ('wpp.exe',) + tuple(cmd)}


class OrphanEngine416(unittest.TestCase):

    def test_only_dead_parent_automation_is_orphan(self):
        me = os.getpid()
        procs = [
            proc(100, 900),                        # 父进程 900 不在表里 → 孤儿
            proc(101, 901),                        # 父进程还活着 → 不碰
            proc(902, 900),                        # 引擎自身还活着，但父进程也没了 → 同样回收
            proc(103, 900, name='chrome.exe'),     # 不是 Office/WPS 引擎 → 不碰
            proc(104, 900, age=5),                 # 刚起不到 20 秒 → 先放过
            proc(me, 900),                         # 自己 → 不碰
        ]
        procs.append(proc(901, 4, name='explorer.exe', cmd=()))
        got = doc_render._orphan_engine_pids(procs, min_age=20)
        self.assertEqual([100, 902], got)

    def test_reap_kills_tree_of_candidates(self):
        me = os.getpid()
        rows = [SimpleNamespace(info=proc(111, 777)),
                SimpleNamespace(info=proc(112, me)),
                SimpleNamespace(info={'pid': me, 'ppid': 4, 'name': 'python.exe',
                                      'create_time': time.time(), 'cmdline': ()}),
                SimpleNamespace(info=proc(778, 4, name='explorer.exe', cmd=()))]
        with mock.patch('psutil.process_iter', return_value=rows), \
                mock.patch.object(doc_render, '_REAP_LAST', 0), \
                mock.patch.object(doc_render.subprocess, 'run') as run:
            killed = doc_render.reap_orphan_engines(min_age=20, every=0)
        self.assertEqual([111], killed)
        self.assertEqual(1, run.call_count)
        self.assertIn('/T', run.call_args[0][0])
        self.assertIn('111', run.call_args[0][0])


class OfficeFailure416(unittest.TestCase):

    def setUp(self):
        doc_render._FAILED.clear()

    def tearDown(self):
        doc_render._FAILED.clear()

    def _put(self, reason, cool=60):
        p = os.path.abspath('dummy-office-416.docx')
        doc_render._FAILED[doc_render._norm(p)] = (time.time(), reason, cool)
        return doc_render.failure_for(p)

    def test_export_failure_code(self):
        self.assertEqual('OFFICE_EXPORT', self._put('Open.ExportAsFixedFormat')['code'])

    def test_engine_busy_code(self):
        for s in ('没有可用的 Office/WPS 引擎', '(-2147023170, 远程过程调用失败)',
                  '消息筛选器显示应用程序正在使用中'):
            self.assertEqual('OFFICE_ENGINE', self._put(s)['code'], s)

    def test_timeout_and_protected(self):
        self.assertEqual('TIMEOUT', self._put('转换超时（>25 秒，引擎卡住，已回收）')['code'])
        self.assertEqual('ENCRYPTED', self._put('页数异常(101560)，疑似受保护/加密文档')['code'])

    def test_expired_failure_is_not_reported(self):
        p = os.path.abspath('dummy-office-416-old.docx')
        doc_render._FAILED[doc_render._norm(p)] = (time.time() - 120, 'x', 60)
        self.assertIsNone(doc_render.failure_for(p))


if __name__ == '__main__':
    unittest.main()
