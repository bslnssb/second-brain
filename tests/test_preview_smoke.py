# -*- coding: utf-8 -*-
"""第 415 项（P2）：发布前预览 smoke。

为什么不能只跑单测：
    单测用 `fireEvent.error` 模拟 204，能证明状态机会转失败卡，但证明不了
    真实 PDF / Word / PPT / 扫描件能被装出来的 exe 渲染成 PNG。

这个测试**默认跳过**（会起一个独立 brain 实例、真的调 WPS/Office 转 PDF，
约 1~2 分钟）。发版前显式开：

    set MEMEX_PREVIEW_SMOKE=1
    python -m unittest tests.test_preview_smoke

它会：
    1. 临时目录里现造 4 份虚构文档（不碰用户文件）；
    2. `SB_DATA_DIR` / `LOCALAPPDATA` 都指到临时目录，索引和缓存不落到装机库；
    3. 跑 `brain.py index` 建临时库，再起 `brain.py serve`；
    4. 对每份文档请求 `/api/thumb?big=1`，要求 200、真 PNG、页数≥1。
"""
import csv
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
RUN = os.environ.get('MEMEX_PREVIEW_SMOKE') == '1'


def _free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


@unittest.skipUnless(RUN, '发布前 smoke：设 MEMEX_PREVIEW_SMOKE=1 才跑')
class PreviewSmoke(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        try:
            import docx
            import fitz
            import pptx
            from PIL import Image, ImageDraw
        except Exception as e:          # pragma: no cover
            raise unittest.SkipTest('缺文档生成依赖：%s' % e)

        cls.tmp = tempfile.mkdtemp(prefix='memex-smoke-')
        cls.docs = Path(cls.tmp) / 'docs'
        cls.data = Path(cls.tmp) / 'data'
        cls.local = Path(cls.tmp) / 'localappdata'
        for d in (cls.docs, cls.data, cls.local):
            d.mkdir(parents=True, exist_ok=True)

        # 1) 有文字的 PDF
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 90), 'Preview smoke: PDF', fontsize=24)
        page.insert_text((72, 130), 'Quarterly goals and product roadmap.', fontsize=12)
        pdf = cls.docs / 'smoke.pdf'
        doc.save(str(pdf))
        doc.close()

        # 2) Word
        d = docx.Document()
        d.add_heading('Preview smoke: Word', level=1)
        d.add_paragraph('Quarterly goals and product roadmap.')
        d.add_paragraph('Second paragraph for the page preview.')
        docx_path = cls.docs / 'smoke.docx'
        d.save(str(docx_path))

        # 3) PPT
        prs = pptx.Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = 'Preview smoke: PPT'
        slide.placeholders[1].text = 'Quarterly goals and product roadmap.'
        pptx_path = cls.docs / 'smoke.pptx'
        prs.save(str(pptx_path))

        # 4) 扫描件（纯图片 PDF，没有文字层）
        img = Image.new('RGB', (1240, 1754), 'white')
        dr = ImageDraw.Draw(img)
        dr.rectangle((120, 160, 1120, 520), outline=(40, 40, 40), width=6)
        for i in range(6):
            y = 220 + i * 46
            dr.rectangle((180, y, 780 - i * 40, y + 14), fill=(70, 70, 70))
        scan = cls.docs / 'scan.pdf'
        img.save(str(scan), 'PDF', resolution=150)

        scan_csv = Path(cls.tmp) / 'scan_raw.csv'
        with scan_csv.open('w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['path', 'size'])
            for p in (pdf, docx_path, pptx_path, scan):
                w.writerow([str(p), p.stat().st_size])

        scope = Path(cls.tmp) / 'scope.json'
        scope.write_text(json.dumps({
            'scan_csv': str(scan_csv),
            'include_dirs': [str(cls.docs)],
            'exclude_dirs': [],
        }, ensure_ascii=False), encoding='utf-8')
        cls.env = os.environ.copy()
        cls.env['SB_DATA_DIR'] = str(cls.data)
        cls.env['LOCALAPPDATA'] = str(cls.local)

        idx = subprocess.run(
            [PY, 'brain.py', 'index', str(scope)],
            cwd=str(ROOT), env=cls.env, capture_output=True, text=True,
            encoding='utf-8', timeout=240,
        )
        if idx.returncode != 0:
            raise RuntimeError('临时库索引失败：\n%s\n%s' % (idx.stdout[-2000:], idx.stderr[-2000:]))
        # 四份文档都必须真的进库，否则 /api/thumb 会按「路径不在索引里」直接 204，
        # 这时测到的不是渲染失败，而是测试夹具没索引进去。
        import sqlite3
        c = sqlite3.connect(str(cls.data / 'brain.db'))
        # `/api/pdfmeta` 只查 files 表；index 命令只写 meta。真实装机库两处都有，
        # smoke 里补上 files 行，才和前端真实链路一致。
        c.executemany(
            'insert or replace into files(path, name, dir, ext, size, mtime) '
            'values(?,?,?,?,?,?)',
            [(str(p), p.name, str(p.parent), p.suffix.lower(), p.stat().st_size,
              p.stat().st_mtime) for p in (pdf, docx_path, pptx_path, scan)],
        )
        c.commit()
        got = {os.path.normcase(r[0]) for r in c.execute('select path from files')}
        c.close()
        missing = [str(p) for p in (pdf, docx_path, pptx_path, scan)
                   if os.path.normcase(str(p)) not in got]
        if missing:
            raise RuntimeError('临时库缺文件：%s\n索引输出：%s' % (missing, idx.stdout[-2000:]))

        cls.port = _free_port()
        cls.proc = subprocess.Popen(
            [PY, 'brain.py', 'serve', str(cls.port)],
            cwd=str(ROOT), env=cls.env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding='utf-8',
        )
        base = 'http://127.0.0.1:%d' % cls.port
        cls.headers = {'Sec-Fetch-Site': 'same-origin', 'Origin': base}
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                req = urllib.request.Request(base + '/api/settings', headers=cls.headers)
                urllib.request.urlopen(req, timeout=2).read()
                cls.base = base
                return
            except Exception:
                if cls.proc.poll() is not None:
                    out = cls.proc.stdout.read() if cls.proc.stdout else ''
                    raise RuntimeError('brain serve 起不来：\n%s' % out[-2000:])
                time.sleep(0.5)
        raise RuntimeError('brain serve 60 秒内没就绪')

    @classmethod
    def tearDownClass(cls):
        proc = getattr(cls, 'proc', None)
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        tmp = getattr(cls, 'tmp', None)
        if tmp:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)

    def _thumb(self, name, pid):
        p = str(self.docs / name)
        r = None
        body = b''
        # Office 第一次请求只是「排队转换」——真实前端会每 2 秒重发一次，最多 30 次。
        # smoke 也必须按真实链路轮询，不能把第一次 204 当成渲染失败。
        for i in range(90):
            url = self.base + '/api/thumb?' + urllib.parse.urlencode(
                {'p': p, 'big': '1', 'pid': pid, 'force': '1', 't': str(i)})
            r = urllib.request.urlopen(
                urllib.request.Request(url, headers=self.headers), timeout=120)
            body = r.read()
            if r.status == 200:
                break
            if r.status != 204:
                self.fail('%s 预览返回异常状态 %s' % (name, r.status))
            time.sleep(1)
        if r is None or r.status != 200:
            code = (r.headers.get('X-Preview-Code') or '') if r is not None else ''
            try:
                d = urllib.request.urlopen(urllib.request.Request(
                    self.base + '/api/preview_diag?pid=' + urllib.parse.quote(pid),
                    headers=self.headers), timeout=5).read().decode('utf-8')
            except Exception as e:
                d = str(e)
            try:
                m = urllib.request.urlopen(urllib.request.Request(
                    self.base + '/api/pdfmeta?p=' + urllib.parse.quote(p),
                    headers=self.headers), timeout=5).read().decode('utf-8')
            except Exception as e:
                m = str(e)
            self.fail('%s 预览 90 秒没出来：status=%s code=%s diag=%s meta=%s' % (
                name, r.status if r is not None else '-', code, d, m))
        self.assertEqual('ok', r.headers.get('X-Preview-Status'), name)
        self.assertTrue(body.startswith(b'\x89PNG\r\n\x1a\n'), '%s 不是 PNG' % name)
        self.assertGreater(len(body), 8000, '%s 预览图太小：%d B' % (name, len(body)))
        # Office 页数是在转换完成时才写进 meta 的：首个 200 可能比 meta 早一拍。
        # 再问一次 pdfmeta，确认「页数 + 页图」都齐了。
        pages = int(r.headers.get('X-Pages') or 0)
        for _ in range(10):
            if pages >= 1:
                break
            try:
                m = json.load(urllib.request.urlopen(urllib.request.Request(
                    self.base + '/api/pdfmeta?' + urllib.parse.urlencode({'p': p}),
                    headers=self.headers), timeout=10))
                pages = int(m.get('pages') or 0)
            except Exception:
                pages = 0
            if pages < 1:
                time.sleep(0.5)
        self.assertGreaterEqual(pages, 1, '%s 页数' % name)
        return len(body)

    def test_pdf(self):
        self.assertGreater(self._thumb('smoke.pdf', 'pv-smoke-pdf'), 8000)

    def test_word(self):
        self.assertGreater(self._thumb('smoke.docx', 'pv-smoke-docx'), 8000)

    def test_ppt(self):
        self.assertGreater(self._thumb('smoke.pptx', 'pv-smoke-pptx'), 8000)

    def test_scanned_pdf(self):
        self.assertGreater(self._thumb('scan.pdf', 'pv-smoke-scan'), 8000)


if __name__ == '__main__':
    unittest.main()
