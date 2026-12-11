#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Memex · macOS 薄壳入口（P6b 第一步）。

这里**不是**把 Windows 的 app_window.py 搬过来：
- Windows 窗口层有 6000+ 行、4 个 WinForms 覆盖窗、托盘/热键/Win32 消息循环；
- macOS 第一版只做「一个 pywebview 主窗 + 现有 brain HTTP 服务 + 现有 React UI」；
- 托盘、全局热键、截图浮层、悬浮球、快速切换按 P5 另做，不在这个文件里假装有。

用法：
    python app_mac.py                 # 打开主窗
    python app_mac.py --serve         # 只起后端（CI / 排障）
    python app_mac.py --port 8877 --data-dir /tmp/memex-data
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

APP_NAME = 'Memex'
BASE_PORT = 8765
PORT_TRIES = 12


def _log(msg: str) -> None:
    line = '[memex-mac] %s' % msg
    print(line, flush=True)
    try:
        d = Path(os.environ.get('SB_DATA_DIR') or Path.home() / 'Library' / 'Application Support' / 'Memex')
        d.mkdir(parents=True, exist_ok=True)
        with open(d / 'memex-mac.log', 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), line))
    except Exception:
        pass


def _port_free(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.4)
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


def _pick_port(start: int = BASE_PORT) -> int:
    for p in range(start, start + PORT_TRIES):
        if _port_free(p):
            return p
    raise RuntimeError('端口 %d~%d 都被占用' % (start, start + PORT_TRIES - 1))


def _single_instance_lock():
    """mac 用 flock 做单实例；失败返回 None（不阻止启动，第一版宁可多开也别打不开）。"""
    try:
        import fcntl
        d = Path(os.environ.get('SB_DATA_DIR') or Path.home() / 'Library' / 'Application Support' / 'Memex')
        d.mkdir(parents=True, exist_ok=True)
        fh = open(d / 'memex-mac.lock', 'a+')
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            return None
        return fh
    except Exception:
        return None


def _start_backend(port: int):
    import brain
    srv = brain.make_server(port)
    t = threading.Thread(target=srv.serve_forever, daemon=True, name='memex-http')
    t.start()
    # 桌面进程里不弹 AI 确认小窗；mac 第一版没有对应窗口。
    try:
        brain.AI_POPUP = False
    except Exception:
        pass
    return srv


def _open_window(url: str) -> None:
    import webview
    webview.create_window(
        APP_NAME,
        url,
        width=1280,
        height=850,
        min_size=(900, 600),
        resizable=True,
        text_select=True,
    )
    webview.start(debug=False)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog='Memex')
    ap.add_argument('--serve', action='store_true', help='只起后端，不开窗口')
    ap.add_argument('--port', type=int, default=BASE_PORT)
    ap.add_argument('--data-dir', default='')
    ap.add_argument('--no-browser', action='store_true')
    args = ap.parse_args(argv)

    if args.data_dir:
        os.environ['SB_DATA_DIR'] = str(Path(args.data_dir).expanduser().resolve())
    # 第一版不做 Windows USN 那种实时监听；手动更新/启动建索引仍可用。
    os.environ.setdefault('SB_NO_WATCH', '1')

    port = _pick_port(args.port)
    url = 'http://127.0.0.1:%d/web/' % port
    lock = None if args.serve else _single_instance_lock()
    if lock is None and not args.serve:
        _log('已有实例或无法加锁，直接打开浏览器：%s' % url)
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    srv = None
    try:
        srv = _start_backend(port)
        _log('backend ready: %s' % url)
        if args.serve:
            # CI 用它判断“后端真的起来了”，不要依赖窗口。
            print('READY %s' % url, flush=True)
            while True:
                time.sleep(3600)
        if args.no_browser:
            _log('no-browser: %s' % url)
            while True:
                time.sleep(3600)
        try:
            _open_window(url)
        except Exception as e:
            _log('pywebview 启动失败，降级浏览器：%r' % (e,))
            _log(traceback.format_exc())
            webbrowser.open(url)
            while True:
                time.sleep(3600)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        if lock is not None:
            try:
                lock.close()
            except Exception:
                pass


if __name__ == '__main__':
    raise SystemExit(main())
