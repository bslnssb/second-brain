# -*- coding: utf-8 -*-
"""Windows 文件剪贴板：Ctrl+C / Ctrl+X 把真实文件放进剪贴板。

浏览器里 navigator.clipboard 只能写文本，粘到资源管理器里是一串字；要让
「粘贴」真的搬文件，必须写 CF_HDROP + Preferred DropEffect。这里只做这一件事，
路径一律先经过调用方白名单（快搜窗只认索引里的文件）。
"""
import os
import struct
import sys


CF_HDROP = 15
GMEM_MOVEABLE = 0x0002
DROPEFFECT_COPY = 1
DROPEFFECT_MOVE = 2


def _win():
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    u.OpenClipboard.argtypes = [wintypes.HWND]
    u.OpenClipboard.restype = wintypes.BOOL
    u.EmptyClipboard.restype = wintypes.BOOL
    u.CloseClipboard.restype = wintypes.BOOL
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u.SetClipboardData.restype = wintypes.HANDLE
    k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalLock.restype = wintypes.LPVOID
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k.GlobalFree.argtypes = [wintypes.HGLOBAL]
    u.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    u.RegisterClipboardFormatW.restype = wintypes.UINT
    return ctypes, u, k


def _hglobal(k, ctypes, blob):
    h = k.GlobalAlloc(GMEM_MOVEABLE, len(blob))
    if not h:
        return None
    p = k.GlobalLock(h)
    if not p:
        k.GlobalFree(h)
        return None
    ctypes.memmove(p, blob, len(blob))
    k.GlobalUnlock(h)
    return h


def set_files(paths, move=False):
    """把 paths 写进剪贴板；move=True 时资源管理器粘贴是「剪切」。

    返回实际放进剪贴板的条数（0 = 失败/没有有效路径）。
    """
    if sys.platform != 'win32':
        return 0
    seen, vals = set(), []
    for p in paths or []:
        try:
            p = os.path.normpath(str(p))
        except Exception:
            continue
        if not p or p in seen or not os.path.exists(p):
            continue
        seen.add(p)
        vals.append(p)
    if not vals:
        return 0

    ctypes, u, k = _win()
    # DROPFILES: pFiles(DWORD) + pt(POINT) + fNC(BOOL) + fWide(BOOL) = 20 字节
    listing = b''.join(v.encode('utf-16le') + b'\x00\x00' for v in vals) + b'\x00\x00'
    head = struct.pack('<IiiII', 20, 0, 0, 0, 1)
    files = head + listing
    effect = struct.pack('<I', DROPEFFECT_MOVE if move else DROPEFFECT_COPY)

    ok = False
    for _ in range(8):
        if u.OpenClipboard(None):
            ok = True
            break
        import time
        time.sleep(0.03)
    if not ok:
        return 0
    try:
        u.EmptyClipboard()
        h = _hglobal(k, ctypes, files)
        if not h:
            return 0
        if not u.SetClipboardData(CF_HDROP, h):
            k.GlobalFree(h)
            return 0
        # 所有权已交给系统，不能再 GlobalFree
        fmt = u.RegisterClipboardFormatW('Preferred DropEffect')
        if fmt:
            h2 = _hglobal(k, ctypes, effect)
            if h2 and not u.SetClipboardData(fmt, h2):
                k.GlobalFree(h2)
        return len(vals)
    finally:
        u.CloseClipboard()
