# -*- coding: utf-8 -*-
"""pdf_ipc.py — 把 PDFium 关进独立子进程（第 525 项）。

**为什么**：2026-12-08 18:10:42 装机版在 `pdfium.dll 8149.0.0.0` 里硬崩
（异常码 `0x80000003`，WER APPCRASH）。`pdf_engine.py` 走的是 pypdfium2 ——
PDFium 是进程内 C++，它内部一句断言失败就是整个 Memex 一起消失。用户那边表现
就是「打开某份 PDF 时程序直接没了」，而且不留任何 Python 栈。

**怎么做**：所有 PDFium 调用挪进一个同二进制的小工作进程（`Memex.exe --pdf-worker`）。
父进程只发 JSON 请求、收结果；工作进程崩了，最多这一次预览失败（调用方本来就有
`except Exception` 兜底），主程序照常活着，下次调用自动再起一个。

**为什么不用 stdin/stdout 而是 loopback TCP**：打包后的 GUI 程序（windowed）没有
控制台，`sys.stdin/stdout` 可能被 PyInstaller 置成 None，管道的另一端拿不到有效句柄。
改成「父进程先 listen 一个随机端口 → 子进程带着端口和一次性 token 连回来」，父子
谁都不用碰标准流，也不用监听入站（不会被防火墙问）。

协议：4 字节大端长度 + UTF-8 JSON；一条请求一条响应，`id` 对齐。
降级开关：`MEMEX_PDF_INPROC=1` 强制进程内（排查用）。
"""
from __future__ import annotations

import base64
import io
import itertools
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time

BANNER = b'MEMEX_PDF_WORKER/1\n'
MAX_WORKERS = int(os.environ.get('MEMEX_PDF_WORKERS') or 3)
OP_TIMEOUT = float(os.environ.get('MEMEX_PDF_TIMEOUT') or 60.0)
OPEN_TIMEOUT = float(os.environ.get('MEMEX_PDF_OPEN_TIMEOUT') or 30.0)
SPAWN_TIMEOUT = float(os.environ.get('MEMEX_PDF_SPAWN_TIMEOUT') or 25.0)
MAX_FRAME = 256 * 1024 * 1024


class PdfWorkerDown(RuntimeError):
    """工作进程没了 / 起不来。调用方按普通异常处理即可。"""


class PdfRemoteError(RuntimeError):
    """工作进程正常应答，但这一条操作失败（文件损坏、密码错…）。"""


# ── 分帧 ────────────────────────────────────────────────────────────────
def send_obj(sock, obj):
    data = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if len(data) > MAX_FRAME:
        raise PdfRemoteError('request too large')
    sock.sendall(struct.pack('>I', len(data)) + data)


def _recvn(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError('peer closed')
        buf += chunk
    return bytes(buf)


def recv_obj(sock):
    (ln,) = struct.unpack('>I', _recvn(sock, 4))
    if ln > MAX_FRAME:
        raise ConnectionError('frame too large: %d' % ln)
    return json.loads(_recvn(sock, ln).decode('utf-8'))


# ── 工作进程 ────────────────────────────────────────────────────────────
class Worker:
    """一个小工作进程。所有请求在 `lock` 里串行，PDFium 本来也不是线程安全的。"""

    def __init__(self, spawn_timeout=SPAWN_TIMEOUT):
        self.lock = threading.Lock()
        self.dead = False
        self.reason = ''
        self.proc = None
        self.sock = None
        self._seq = 0
        self.doc_count = 0
        self._docs_lock = threading.Lock()
        self._start(spawn_timeout)

    # -- 启动 --
    def _start(self, spawn_timeout):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            srv.bind(('127.0.0.1', 0))
            srv.listen(1)
            srv.settimeout(spawn_timeout)
            port = srv.getsockname()[1]
            token = '%d.%d.%d' % (os.getpid(), int(time.time() * 1000) % 100000, next(_COUNTER))
            cmd = _worker_cmd(port, token)
            creationflags = 0x08000000 if os.name == 'nt' else 0   # CREATE_NO_WINDOW
            self.proc = subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, close_fds=True, creationflags=creationflags)
            try:
                conn, _addr = srv.accept()
            except socket.timeout:
                self._kill()
                raise PdfWorkerDown('pdf worker 启动超时（%.0fs）' % spawn_timeout)
        finally:
            try:
                srv.close()
            except Exception:
                pass
        conn.settimeout(spawn_timeout)
        try:
            got = b''
            while len(got) < len(BANNER) + 64 and not got.endswith(b'\n'):
                chunk = conn.recv(128)
                if not chunk:
                    break
                got += chunk
            head, _, rest = got.partition(b'\n')
            if head.strip() != BANNER.strip() or rest.decode('utf-8', 'replace').strip() != token:
                conn.close()
                self._kill()
                raise PdfWorkerDown('pdf worker 握手失败')
        finally:
            try:
                conn.settimeout(None)
            except Exception:
                pass
        self.sock = conn

    def _kill(self):
        self.dead = True
        try:
            if self.sock is not None:
                self.sock.close()
        except Exception:
            pass
        self.sock = None
        try:
            if self.proc is not None and self.proc.poll() is None:
                self.proc.kill()
                try:
                    self.proc.wait(timeout=5)
                except Exception:
                    pass
        except Exception:
            pass

    # -- 调用 --
    def call(self, op, timeout=None, **kw):
        with self.lock:
            if self.dead or self.sock is None:
                raise PdfWorkerDown(self.reason or 'pdf worker 已退出')
            self._seq += 1
            req = dict(kw)
            req['op'] = op
            req['id'] = self._seq
            try:
                self.sock.settimeout(timeout or OP_TIMEOUT)
                send_obj(self.sock, req)
                resp = recv_obj(self.sock)
            except Exception as e:
                self.reason = 'pdf worker 通信中断：%r' % (e,)
                self._kill()
                raise PdfWorkerDown(self.reason) from None
            finally:
                try:
                    self.sock.settimeout(None)
                except Exception:
                    pass
            if not isinstance(resp, dict) or resp.get('id') != req['id']:
                self.reason = 'pdf worker 应答错位'
                self._kill()
                raise PdfWorkerDown(self.reason)
            if not resp.get('ok'):
                raise PdfRemoteError(resp.get('err') or 'pdf worker 操作失败')
            return resp

    def close(self):
        try:
            if not self.dead:
                self.call('quit', timeout=2.0)
        except Exception:
            pass
        self._kill()


_COUNTER = itertools.count(1)


def _worker_cmd(port, token):
    """用同一份二进制起工作进程：打包后是 `Memex.exe --pdf-worker`，
    源码态是 `python pdf_worker.py`。"""
    addr = '%s:%d' % ('127.0.0.1', port)
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--pdf-worker', addr, token]
    here = os.path.dirname(os.path.abspath(__file__))
    return [sys.executable, os.path.join(here, 'pdf_worker.py'), addr, token]


class _Pool:
    def __init__(self):
        self._lock = threading.Lock()
        self._workers = []
        self.broken = ''

    def acquire(self):
        with self._lock:
            if self.broken:
                raise PdfWorkerDown(self.broken)
            live = [w for w in self._workers if not w.dead]
            self._workers[:] = live
            for w in live:
                if not w.lock.locked():
                    return w
            if len(live) < MAX_WORKERS:
                try:
                    w = Worker()
                except Exception as e:
                    self.broken = 'pdf worker 起不来：%s' % (e,)
                    _log(self.broken)
                    raise PdfWorkerDown(self.broken) from None
                self._workers.append(w)
                _log('pdf worker 已启动 pid=%s（共 %d 个）'
                     % (getattr(w.proc, 'pid', '?'), len(self._workers)))
                return w
            if live:
                return min(live, key=lambda w: w.doc_count)
            raise PdfWorkerDown('没有可用的 pdf worker')

    def shutdown(self):
        with self._lock:
            workers, self._workers = list(self._workers), []
        for w in workers:
            w.close()


_POOL = _Pool()
_LOG_SINK = None


def set_logger(fn):
    global _LOG_SINK
    _LOG_SINK = fn


def _log(msg):
    try:
        if _LOG_SINK:
            _LOG_SINK(msg)
    except Exception:
        pass


def disabled():
    return bool(_POOL.broken)


def shutdown():
    _POOL.shutdown()


import atexit  # noqa: E402  （放在这里：上面对 _POOL 的定义必须先存在）

atexit.register(shutdown)


# ── 结果垫片（跟 pdf_engine 里那几个属性同名，调用方无感）──────────────
class Rect:
    __slots__ = ('x0', 'y0', 'x1', 'y1')

    def __init__(self, x0=0.0, y0=0.0, x1=0.0, y1=0.0):
        self.x0, self.y0, self.x1, self.y1 = float(x0), float(y0), float(x1), float(y1)

    @property
    def width(self):
        return self.x1 - self.x0

    @property
    def height(self):
        return self.y1 - self.y0

    def __repr__(self):
        return 'Rect(%.2f, %.2f, %.2f, %.2f)' % (self.x0, self.y0, self.x1, self.y1)


class Pixmap:
    """远端渲染结果：PNG 原样留着，`.tobytes('png')` 直接返回，不白解码一遍；
    只有真要 `.samples` / `.to_pil()` 时才解一次。"""

    __slots__ = ('_png', '_im', 'width', 'height', 'n')

    def __init__(self, png_bytes, width, height, n):
        self._png = png_bytes
        self._im = None
        self.width, self.height, self.n = int(width), int(height), int(n)

    def _pil(self):
        if self._im is None:
            from PIL import Image
            self._im = Image.open(io.BytesIO(self._png))
            self._im.load()
        return self._im

    @property
    def samples(self):
        im = self._pil()
        return im.tobytes()

    def tobytes(self, fmt='png'):
        if str(fmt).lower() == 'png':
            return self._png
        buf = io.BytesIO()
        self._pil().save(buf, format=str(fmt).upper())
        return buf.getvalue()

    def save(self, path):
        with open(str(path), 'wb') as f:
            f.write(self._png)

    def to_pil(self):
        return self._pil()


class Page:
    def __init__(self, doc, index):
        self._doc = doc
        self._i = int(index)
        self._rect = None

    @property
    def rect(self):
        if self._rect is None:
            r = self._doc._w.call('rect', id_doc=self._doc._id, page=self._i)
            self._rect = Rect(*r['rect'])
        return self._rect

    def get_text(self, mode='text'):
        try:
            return self._doc._w.call('text', id_doc=self._doc._id, page=self._i).get('text') or ''
        except PdfWorkerDown:
            raise
        except Exception:
            return ''

    def search_for(self, text, quads=False):
        needle = str(text or '').strip()
        if not needle:
            return []
        try:
            r = self._doc._w.call('search', id_doc=self._doc._id, page=self._i, needle=needle)
        except PdfWorkerDown:
            raise
        except Exception:
            return []
        return [Rect(*q) for q in (r.get('rects') or [])]

    def get_pixmap(self, matrix=None, alpha=False, clip=None, dpi=None, **_kw):
        scale = 1.0
        if matrix is not None:
            scale = getattr(matrix, 'scale', 1.0) or 1.0
        elif dpi:
            scale = float(dpi) / 72.0
        r = self._doc._w.call('render', id_doc=self._doc._id, page=self._i,
                              scale=float(scale), alpha=bool(alpha))
        return Pixmap(base64.b64decode(r['png']), r['w'], r['h'], r['n'])

    def close(self):
        pass


class Doc:
    """`pdf_engine.Doc` 的远端版：方法名、属性名保持一致。"""

    def __init__(self, path, password=None):
        self.path = str(path)
        self._w = _POOL.acquire()
        try:
            r = self._w.call('open', timeout=OPEN_TIMEOUT, path=self.path, password=password)
        except PdfWorkerDown:
            raise
        except Exception as e:
            raise PdfRemoteError(str(e)) from None
        self._id = int(r['doc'])
        self.needs_pass = bool(r.get('needs_pass'))
        self._pages = int(r.get('pages') or 0)
        self._closed = False
        with self._w._docs_lock:
            self._w.doc_count += 1

    # ---- 加密 ----
    def authenticate(self, password):
        if not self.needs_pass:
            return True
        try:
            r = self._w.call('auth', id_doc=self._id, password=str(password or ''))
        except (PdfWorkerDown, Exception):
            return False
        if r.get('authed'):
            self.needs_pass = False
            self._pages = int(r.get('pages') or self._pages)
            return True
        return False

    # ---- 页数 / 取页 ----
    @property
    def page_count(self):
        return self._pages

    def __len__(self):
        return self._pages

    def __getitem__(self, i):
        i = int(i)
        if i < 0:
            i += self._pages
        if i < 0 or i >= self._pages:
            raise IndexError('page out of range')
        return Page(self, i)

    def __iter__(self):
        for i in range(self._pages):
            yield Page(self, i)

    def get_page_pixmap(self, i, matrix=None, alpha=False):
        return self[i].get_pixmap(matrix=matrix, alpha=alpha)

    # ---- 生命周期 ----
    def close(self):
        if self._closed:
            return
        self._closed = True
        with self._w._docs_lock:
            self._w.doc_count = max(0, self._w.doc_count - 1)
        try:
            if not self._w.dead:
                self._w.call('close', timeout=5.0, id_doc=self._id)
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        self.close()
        return False

    def __repr__(self):
        return '<pdf_ipc.Doc %r pages=%d>' % (self.path, self._pages)


def open(path, password=None):        # noqa: A001  （刻意跟 pdf_engine.open 同名）
    """打开 PDF。工作进程刚刚崩过时，第一次调用会撞上「已死的 worker」——
    这里换一个新的再试一次，别把这一次操作推回进程内（那正是我们要隔离的路径）。"""
    last = None
    for _ in (1, 2):
        try:
            return Doc(path, password=password)
        except PdfWorkerDown as e:
            last = e
            if _POOL.broken:
                break
        except PdfRemoteError:
            raise
    raise last if last is not None else PdfWorkerDown('pdf worker 不可用')
