# -*- coding: utf-8 -*-
"""第 414 项：预览并发闸门 / single-flight / 诊断失败列表。

P0 解决了「一次失败被 5 分钟锁死」；P1 继续解决两个放大源：
  1. 8 个 HTTP 线程可以同时打开 8 个 PDF，OCR 与详情预览还重复打开同一页；
  2. 失败卡只能一条一条查，设置页看不到最近失败的集中视图。

这里钉死：
  - 同文件同页同参数并发请求，只真正打开一次 PDF；
  - PDF/Office 页图并发不超过 PREVIEW_RENDER_LIMIT；
  - 失败列表保留 attempts / dur_ms / retry_status，重试成功后仍可看到历史失败。
"""
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

try:
    import brain
    import pdf_engine
    HAS_BRAIN = True
except Exception:            # pragma: no cover
    brain = None
    pdf_engine = None
    HAS_BRAIN = False


@unittest.skipUnless(HAS_BRAIN, 'brain.py 起不来（缺依赖）')
class Preview414(unittest.TestCase):

    def setUp(self):
        with brain.THUMB_LOCK:
            brain.THUMB_CACHE.clear()
            brain.THUMB_FAIL.clear()
            brain.THUMB_FLIGHT_LOCKS.clear()
        with brain.PREVIEW_LOCK:
            brain.PREVIEW_DIAG.clear()
            brain.PREVIEW_FAIL_LOG.clear()
            brain.PDF_PAGES_CACHE.clear()
            brain.PREVIEW_RENDER_STATS['active'] = 0
            brain.PREVIEW_RENDER_STATS['peak'] = 0
        self.tmp = tempfile.mkdtemp(prefix='memex414_')

    def tearDown(self):
        with brain.THUMB_LOCK:
            brain.THUMB_CACHE.clear()
            brain.THUMB_FAIL.clear()
            brain.THUMB_FLIGHT_LOCKS.clear()

    def test_same_key_only_opens_pdf_once(self):
        from PIL import Image
        p = os.path.join(self.tmp, 'same.pdf')
        Image.new('RGB', (32, 32), (255, 255, 255)).save(p, 'PDF')
        real_open = pdf_engine.open
        calls = []

        def counted(*a, **k):
            calls.append(1)
            time.sleep(0.15)
            return real_open(*a, **k)

        results = []

        def one(i):
            results.append(bool(brain.make_thumb_gated(p, 64, 64, pid='pv-flight%03d' % i)))

        with mock.patch.object(pdf_engine, 'open', side_effect=counted):
            ts = [threading.Thread(target=one, args=(i,)) for i in range(4)]
            for t in ts:
                t.start()
            for t in ts:
                t.join(5)
        self.assertEqual([True] * 4, results)
        self.assertEqual(1, len(calls), '同 key 的 4 个请求只该真正打开一次 PDF')

    def test_pdf_pages_cached_and_single_flight(self):
        from PIL import Image
        p = os.path.join(self.tmp, 'pages.pdf')
        Image.new('RGB', (32, 32), (255, 255, 255)).save(p, 'PDF')
        real_open = pdf_engine.open
        calls = []

        def counted(*a, **k):
            calls.append(1)
            time.sleep(0.15)
            return real_open(*a, **k)

        got = []

        def one():
            got.append(brain.pdf_pages(p))

        with mock.patch.object(pdf_engine, 'open', side_effect=counted):
            ts = [threading.Thread(target=one) for _ in range(4)]
            for t in ts:
                t.start()
            for t in ts:
                t.join(5)
        self.assertEqual([1] * 4, got)
        self.assertEqual(1, len(calls), '同文件只该为页数打开一次 PDF')

    def test_render_slot_caps_concurrency(self):
        p = os.path.join(self.tmp, 'slot.pdf')
        with open(p, 'wb') as f:
            f.write(b'%PDF-1.4')

        def one():
            with brain.preview_render_slot(p) as ok:
                self.assertTrue(ok)
                time.sleep(0.12)

        ts = [threading.Thread(target=one) for _ in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(5)
        with brain.PREVIEW_LOCK:
            peak = brain.PREVIEW_RENDER_STATS['peak']
            active = brain.PREVIEW_RENDER_STATS['active']
        self.assertLessEqual(peak, brain.PREVIEW_RENDER_LIMIT)
        self.assertEqual(0, active)

    def test_queue_budget_matches_frontend_watchdog(self):
        """前端 30s/45s 转失败卡；后端排队预算不能再是 90+45，否则白占 HTTP 线程。"""
        self.assertEqual(45.0, brain.preview_timeout_for(os.path.join(self.tmp, 'a.docx')))
        self.assertEqual(30.0, brain.preview_timeout_for(os.path.join(self.tmp, 'a.pdf')))
        self.assertEqual(30.0, brain.preview_timeout_for(os.path.join(self.tmp, 'a.png')))
        src = brain.make_thumb_gated.__code__.co_consts
        self.assertTrue(any('轮到它时已经超过预算' in str(c) for c in src))

    def test_fail_log_keeps_history_and_retry_result(self):
        pid = 'pv-log000001'
        brain._preview_note(pid, 'D:/x/a.pdf', 0, 'PDF_OPEN', '暂时打不开', False, 15, dur_ms=120)
        brain._preview_note(pid, 'D:/x/a.pdf', 0, 'PDF_OPEN', '还是打不开', False, 15, dur_ms=80)
        items = brain.preview_diag_list(20)
        self.assertEqual(1, len(items))
        self.assertEqual(2, items[0]['attempts'])
        self.assertEqual(80, items[0]['dur_ms'])
        self.assertEqual('failed', items[0]['retry_status'])

        brain._preview_note(pid, 'D:/x/a.pdf', 0, '', '', ok=True, dur_ms=40)
        items = brain.preview_diag_list(20)
        self.assertEqual(1, len(items), '重试成功后仍保留失败历史')
        self.assertEqual('ok', items[0]['retry_status'])
        self.assertEqual('ok', brain.preview_diag_get(pid)['status'])

    def test_ocr_yield_waits_only_while_preview_active(self):
        t0 = time.monotonic()
        brain.preview_ocr_yield(0.2)
        self.assertLess(time.monotonic() - t0, 0.05, '没有预览时 OCR 不该等')
        with brain.PREVIEW_LOCK:
            brain.PREVIEW_RENDER_STATS['active'] = 1
        try:
            t0 = time.monotonic()
            brain.preview_ocr_yield(0.2)
            self.assertGreaterEqual(time.monotonic() - t0, 0.15, '预览在渲染时 OCR 要让路')
        finally:
            with brain.PREVIEW_LOCK:
                brain.PREVIEW_RENDER_STATS['active'] = 0

    def test_diag_list_is_newest_first_and_limited(self):
        for i in range(5):
            brain._preview_note('pv-order%04d' % i, 'D:/x/%d.pdf' % i, 0,
                                'PDF_RENDER', '失败 %d' % i, False, 15)
            time.sleep(0.01)
        items = brain.preview_diag_list(3)
        self.assertEqual(3, len(items))
        self.assertEqual('pv-order0004', items[0]['pid'])


if __name__ == '__main__':
    unittest.main()
