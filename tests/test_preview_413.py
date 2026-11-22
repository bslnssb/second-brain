# -*- coding: utf-8 -*-
"""第 413 项：预览失败分级、诊断编号、清空缓存。

以前的坑：一次 PDFium 临时打不开被按 300 秒缓存，点「重新加载」也直接 204；
前端又只藏图不给原因。这里钉死：

1. `Failed to load document` 是临时错误，只记 15 秒，不按损坏处理；
2. 加密/格式损坏才记 300 秒；
3. 用户重试 `force=True` 必须真的再打开一次；
4. 诊断编号能查到可读原因；
5. 设置页清缓存能清掉内存失败记录与磁盘图。
"""
import os
import tempfile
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


def _key_prefix(path):
    return os.path.normcase(path)


@unittest.skipUnless(HAS_BRAIN, 'brain.py 起不来（缺依赖）')
class Preview413(unittest.TestCase):

    def setUp(self):
        with brain.THUMB_LOCK:
            brain.THUMB_CACHE.clear()
            brain.THUMB_FAIL.clear()
        with brain.PREVIEW_LOCK:
            brain.PREVIEW_DIAG.clear()
        self.tmp = tempfile.mkdtemp(prefix='memex413_')

    def tearDown(self):
        with brain.THUMB_LOCK:
            brain.THUMB_CACHE.clear()
            brain.THUMB_FAIL.clear()

    def _record(self, path):
        prefix = _key_prefix(path)
        for k, v in brain.THUMB_FAIL.items():
            if k.startswith(prefix):
                return v
        return None

    def test_transient_pdf_open_is_15s_not_300(self):
        p = os.path.join(self.tmp, 'a.pdf')
        with open(p, 'wb') as f:
            f.write(b'%PDF-1.4')
        pid = 'pv-test-open01'
        with mock.patch.object(pdf_engine, 'open', side_effect=RuntimeError('Failed to load document')):
            self.assertIsNone(brain.make_thumb(p, 64, 64, pid=pid))
        rec = self._record(p)
        self.assertIsInstance(rec, dict)
        self.assertEqual('PDF_OPEN', rec['code'])
        self.assertEqual(brain.PREVIEW_TTL_TRANSIENT, rec['ttl'])
        self.assertFalse(rec['permanent'])
        diag = brain.preview_diag_get(pid)
        self.assertTrue(diag)
        self.assertEqual('PDF_OPEN', diag['code'])
        self.assertEqual('failed', diag['status'])

    def test_encrypted_pdf_is_permanent(self):
        p = os.path.join(self.tmp, 'b.pdf')
        with open(p, 'wb') as f:
            f.write(b'%PDF-1.4')
        with mock.patch.object(pdf_engine, 'open', side_effect=RuntimeError('encrypted pdf: password required')):
            self.assertIsNone(brain.make_thumb(p, 64, 64))
        rec = self._record(p)
        self.assertEqual('ENCRYPTED', rec['code'])
        self.assertEqual(brain.PREVIEW_TTL_PERMANENT, rec['ttl'])
        self.assertTrue(rec['permanent'])

    def test_broken_image_is_permanent(self):
        p = os.path.join(self.tmp, 'bad.png')
        with open(p, 'wb') as f:
            f.write(b'not a png')
        self.assertIsNone(brain.make_thumb(p, 64, 64))
        rec = self._record(p)
        self.assertEqual('IMAGE_DECODE', rec['code'])
        self.assertEqual(brain.PREVIEW_TTL_PERMANENT, rec['ttl'])

    def test_force_really_reopens(self):
        p = os.path.join(self.tmp, 'c.pdf')
        with open(p, 'wb') as f:
            f.write(b'%PDF-1.4')
        calls = []

        def boom(*_a, **_k):
            calls.append(1)
            raise RuntimeError('Failed to load document')

        with mock.patch.object(pdf_engine, 'open', side_effect=boom):
            self.assertIsNone(brain.make_thumb(p, 64, 64))
            self.assertIsNone(brain.make_thumb(p, 64, 64))       # 15 秒冷却内：不重开
            self.assertEqual(1, len(calls))
            self.assertIsNone(brain.make_thumb(p, 64, 64, force=True))
            self.assertEqual(2, len(calls))

    def test_pdf_success_diag_survives_page_object(self):
        """PDF 分支会把 page 变量换成 PdfPage 对象，诊断页码不能因此丢失。"""
        from PIL import Image
        p = os.path.join(self.tmp, 'ok.pdf')
        Image.new('RGB', (32, 32), (255, 255, 255)).save(p, 'PDF')
        pid = 'pv-test-pdf0001'
        self.assertTrue(brain.make_thumb(p, 64, 64, pid=pid))
        diag = brain.preview_diag_get(pid)
        self.assertEqual('ok', diag['status'])
        self.assertEqual(1, diag['page'])

    def test_cache_hit_also_records_ok_diag(self):
        from PIL import Image
        p = os.path.join(self.tmp, 'ok.png')
        Image.new('RGB', (8, 8), (255, 255, 255)).save(p)
        pid1 = 'pv-test-hit0001'
        pid2 = 'pv-test-hit0002'
        self.assertTrue(brain.make_thumb(p, 64, 64, pid=pid1))
        self.assertTrue(brain.make_thumb(p, 64, 64, pid=pid2))   # 第二次走内存正缓存
        self.assertEqual('ok', brain.preview_diag_get(pid2)['status'])

    def test_clear_cache_removes_failures_and_disk(self):
        td = tempfile.mkdtemp(prefix='memex413thumb_')
        with open(os.path.join(td, 'a.png'), 'wb') as f:
            f.write(b'x')
        with open(os.path.join(td, 'b.tmp'), 'wb') as f:
            f.write(b'x')
        with mock.patch.object(brain, 'THUMB_DIR', td):
            with brain.THUMB_LOCK:
                brain.THUMB_CACHE['k'] = b'x'
                brain.THUMB_FAIL['k'] = {'at': 1, 'ttl': 15}
            out = brain.preview_cache_clear()
            self.assertTrue(out['ok'])
            self.assertEqual(2, out['files'])
            self.assertEqual(1, out['memory'])
            self.assertEqual(1, out['failures'])
            self.assertEqual({}, brain.THUMB_CACHE)
            self.assertEqual({}, brain.THUMB_FAIL)
            self.assertEqual([], os.listdir(td))


if __name__ == '__main__':
    unittest.main()
