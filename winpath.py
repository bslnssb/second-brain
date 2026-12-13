# -*- coding: utf-8 -*-
"""第 571 项：Windows 长路径兜底。

背景：Windows 的 Win32 文件 API 默认把路径卡在 260 个字符（MAX_PATH）。
超过之后的表现特别难查 —— 目录在资源管理器里看得见，但索引扫不到、预览打不开，
错误码还只是笼统的「找不到路径」。深层项目目录（node_modules、备份链、
中文名套几层）很容易撞上。

两层解法：
1. 打包时在 exe 清单里声明 `longPathAware`（memex.manifest）。
   Win10 1607+ 认这条声明，之后 Python 的 open/os.stat 就不用再受限。
2. 对仍然可能超长的路径，用 `lp()` 加 `\\\\?\\` 前缀直接走 Unicode 版 API。
   `lp()` 只给**文件 IO** 用：不要拿它去拼给人看的路径，也不要传给
   ShellExecute / Explorer（那边不认这个前缀）。
"""
from __future__ import annotations

import os
import shutil
import tempfile

MAX_SAFE = 240          # 超过这个长度就先加前缀，别等 260 才炸
PREFIX = '\\\\?\\'


def is_long(path):
    try:
        return len(str(path)) > MAX_SAFE
    except Exception:
        return False


def lp(path):
    """需要时给绝对路径加长路径前缀；非绝对路径/已经加过则原样返回。"""
    p = str(path or '')
    if not p or p.startswith(PREFIX):
        return p
    if len(p) <= MAX_SAFE:
        return p
    # 只处理盘符绝对路径与 UNC；相对路径加前缀是非法的
    if len(p) >= 3 and p[1] == ':' and p[2] in ('\\', '/'):
        return PREFIX + p.replace('/', '\\')
    if p.startswith('\\\\'):
        # \\server\share\... -> \\?\UNC\server\share\...
        return PREFIX + 'UNC' + p[1:].replace('/', '\\')
    return p


def exists(path):
    return os.path.exists(lp(path))


def stat(path):
    return os.stat(lp(path))


def read_bytes(path, limit=None):
    with open(lp(path), 'rb') as f:
        return f.read(limit) if limit else f.read()


def open_text(path, encoding='utf-8', errors='replace', limit=None):
    with open(lp(path), 'r', encoding=encoding, errors=errors) as f:
        return f.read(limit) if limit else f.read()


def probe(root=None, depth=12, seg=24):
    """自检：真建一条超过 300 字符的路径，写进去再读回来。

    返回 {'ok', 'len', 'err'}。启动时把结论写进 debug.log ——
    以后用户说「深层目录搜不到」，第一眼就能看出是长路径被系统挡住了。
    """
    base = root or tempfile.gettempdir()
    cur = os.path.join(str(base), 'memex_lp_probe')
    made = []
    try:
        for i in range(depth):
            cur = os.path.join(cur, ('d%02d' % i) + 'x' * seg)
            os.makedirs(lp(cur), exist_ok=True)
            made.append(cur)
            if len(cur) > 320:
                break
        target = os.path.join(cur, 'probe.txt')
        with open(lp(target), 'wb') as f:
            f.write(b'memex-long-path-ok')
        got = read_bytes(target)
        return {'ok': got == b'memex-long-path-ok', 'len': len(target), 'err': ''}
    except Exception as e:
        return {'ok': False, 'len': len(cur), 'err': '%s: %s' % (type(e).__name__, str(e)[:120])}
    finally:
        # ignore_errors=True 已经吞掉所有失败（临时目录被占用也不该影响启动）
        shutil.rmtree(lp(os.path.join(str(base), 'memex_lp_probe')), ignore_errors=True)
