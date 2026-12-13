# -*- coding: utf-8 -*-
"""pdf_worker.py — PDF 子进程（第 525 项）。

被 `pdf_ipc.Worker` 拉起来：`Memex.exe --pdf-worker 127.0.0.1:<port> <token>`。
连回父进程的环回端口、交 token，然后一条一条执行 PDFium 操作。

**这个进程允许崩**：它存在的意义就是把 pypdfium2 / pdfium.dll 的段错误关在门外。
崩了父进程只丢一次预览，下次调用自动再起一个。

本进程内 `MEMEX_PDF_INPROC=1`，保证 `pdf_engine.open()` 走进程内实现而不是再套一层 IPC。
"""
from __future__ import annotations

import base64
import itertools
import os
import socket
import sys
import threading
import time

os.environ['MEMEX_PDF_INPROC'] = '1'      # 必须在 import pdf_engine 之前

BANNER = b'MEMEX_PDF_WORKER/1\n'
IDLE_TIMEOUT = 900.0          # 15 分钟没有请求就退出，别白占 50MB


def _log(msg):
    try:
        import app_window
        app_window._log('pdf-worker[%d]: %s' % (os.getpid(), msg))
    except Exception:
        pass


def watch_parent(parent_pid):
    """父进程一死就跟着退，别在用户机器上留孤儿。"""
    if os.name != 'nt':
        # macOS/Linux 没有 OpenProcess/WaitForSingleObject；轮询 getppid 就够。
        try:
            ppid = int(parent_pid)
            while os.getppid() == ppid:
                time.sleep(2)
            os._exit(0)
        except Exception:
            return
    try:
        import ctypes
        SYNCHRONIZE = 0x00100000
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(SYNCHRONIZE, False, int(parent_pid))
        if not h:
            os._exit(0)
        while True:
            r = k32.WaitForSingleObject(ctypes.c_void_p(h), 2000)
            if r == 0:                    # 父进程已退出
                os._exit(0)
    except Exception:
        return


def serve(sock):
    import pdf_ipc
    import pdf_engine

    docs = {}
    ids = itertools.count(1)
    # 闲太久就自己退：一个 worker 常驻约 50MB，用户一天不预览 PDF 就没必要占着。
    # 父进程那边下次要用时撞到死 worker，会按 pdf_ipc.open 的重试逻辑换一个新的。
    try:
        sock.settimeout(IDLE_TIMEOUT)
    except Exception:
        pass

    def handle(req):
        op = req.get('op')
        if op == 'quit':
            return {'ok': True}
        if op == 'ping':
            return {'ok': True, 'pid': os.getpid()}
        if op == 'open':
            doc = pdf_engine.open(req.get('path'), password=req.get('password'))
            did = next(ids)
            docs[did] = doc
            return {'ok': True, 'doc': did, 'pages': doc.page_count,
                    'needs_pass': bool(getattr(doc, 'needs_pass', False))}
        did = req.get('id_doc')
        doc = docs.get(did)
        if doc is None:
            raise RuntimeError('unknown doc %r' % (did,))
        if op == 'close':
            try:
                doc.close()
            finally:
                docs.pop(did, None)
            return {'ok': True}
        if op == 'auth':
            ok = bool(doc.authenticate(req.get('password') or ''))
            return {'ok': True, 'authed': ok, 'pages': doc.page_count}
        if op == 'pages':
            return {'ok': True, 'pages': doc.page_count}
        page = int(req.get('page') or 0)
        if op == 'rect':
            r = doc[page].rect
            return {'ok': True, 'rect': [r.x0, r.y0, r.x1, r.y1]}
        if op == 'text':
            return {'ok': True, 'text': doc[page].get_text() or ''}
        if op == 'search':
            rects = doc[page].search_for(req.get('needle') or '')
            return {'ok': True, 'rects': [[q.x0, q.y0, q.x1, q.y1] for q in rects]}
        if op == 'render':
            z = float(req.get('scale') or 1.0)
            pix = doc[page].get_pixmap(matrix=pdf_engine.Matrix(z, z),
                                       alpha=bool(req.get('alpha')))
            png = pix.tobytes('png')
            return {'ok': True, 'png': base64.b64encode(png).decode('ascii'),
                    'w': pix.width, 'h': pix.height, 'n': pix.n}
        raise RuntimeError('unknown op %r' % (op,))

    while True:
        try:
            req = pdf_ipc.recv_obj(sock)
        except Exception:
            break                       # 父进程走了 / 闲太久自己退
        rid = req.get('id')
        try:
            data = handle(req)
        except Exception as e:
            try:
                pdf_ipc.send_obj(sock, {'id': rid, 'ok': False,
                                        'err': '%s: %s' % (type(e).__name__, e)})
            except Exception:
                break
            if req.get('op') == 'quit':
                break
            continue
        try:
            resp = {'id': rid}
            resp.update(data)
            pdf_ipc.send_obj(sock, resp)
        except Exception:
            break
        if req.get('op') == 'quit':
            break
    try:
        sock.close()
    except Exception:
        pass


def main(argv):
    """argv 形如 ['127.0.0.1:52341', '<token>']。返回进程退出码。"""
    if len(argv) < 2:
        return 2
    addr, token = argv[0], argv[1]
    try:
        host, port = addr.rsplit(':', 1)
        port = int(port)
    except Exception:
        return 2
    threading.Thread(target=watch_parent, args=(os.getppid(),), daemon=True).start()
    sock = None
    for _ in range(300):                # 最多等 30 秒
        try:
            sock = socket.create_connection((host, port), timeout=3)
            break
        except OSError:
            time.sleep(0.1)
    if sock is None:
        return 3
    try:
        sock.sendall(BANNER + token.encode('utf-8') + b'\n')
        sock.settimeout(None)
        serve(sock)
    except Exception:
        return 4
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
