#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""容量看门狗：长跑不发胖（复盘第 3 条）。

为什么要有它：

    Memex 是常驻进程 + 一个 800 MB 的 SQLite + 一个截图临时目录。以前只有
    一个 WAL keeper 在收 WAL，其它会长的东西（进程 RSS、brain.db 本体、
    %TEMP%\\MemexSnip、debug.log、磁盘剩余）**没有任何阈值**。表现出来就是
    「用了一整天，内存 1.4 GB、临时目录两个 G，重启才好」——用户能感觉到，
    日志里却一条记录都没有，没法归因。

设计原则（对着复盘第 1、3 条）：

    · 只观测 + 有限自动处置，**绝不弹窗**（弹窗本身就是打扰）；
    · 每个阈值都要写得出为什么是这个数（见 THRESHOLDS 的注释）；
    · 处置动作都是幂等的、可重复的：轮转日志、清过期临时文件、触发 checkpoint；
    · `sample()` 不启动线程、不碰 UI —— 测试可以直接断言。

阈值来源：本机实测（12 核 / 31.6 GB / brain.db 812 MB / 118,727 条文件记录）
以及「普通用户机器只会更小」的保守折减。
"""
from __future__ import annotations

import ctypes
import os
import shutil
import threading
import time
from pathlib import Path

# 采样间隔（秒）。60 秒足够，且对长跑进程几乎零开销。
INTERVAL_SECS = 60

# 阈值表 —— 每一项都必须能回答「为什么是这个数」
THRESHOLDS = {
    # 常驻内存。基线实测 600~840 MB（含 WebView2 宿主）；1.5 GB 是「明显不对」的线，
    # 2.5 GB 是「必须让用户重启」的线。超过只记录，不杀进程。
    'rss_warn_mb': 1536,
    'rss_high_mb': 2560,
    # brain.db。812 MB @ 118,727 条。2 GB 说明 gone 清理失效或有目录被反复重扫。
    'db_warn_mb': 2048,
    # -wal。WAL keeper 每次 checkpoint 后会归零；长期 > 256 MB 说明 keeper 没跑起来。
    'wal_warn_mb': 256,
    # 截图临时目录。正常使用 100~300 MB；500 MB 或 3000 个文件说明 DeleteOnClose 没兜住。
    'snip_dir_warn_mb': 500,
    'snip_dir_warn_files': 3000,
    # debug.log。单文件 32 MB 就轮转，保留一份 .1，更早的删掉。
    'debug_log_rotate_mb': 32,
    # 磁盘剩余。低于 2 GB 时 SQLite 写入可能失败，必须提前喊。
    'disk_free_warn_gb': 2.0,
}

_CTX = {
    'thread': None,
    'stop': False,
    'app_dir': None,
    'data_dir': None,
    'log': None,
    'last': {},
    'alerts': [],
}

STATE = {}


def _rss_mb():
    """当前进程工作集（MB）。打包后没有 psutil，用 kernel32 直读。"""
    try:
        class COUNTERS(ctypes.Structure):
            _fields_ = [('cb', ctypes.c_ulong),
                        ('PageFaultCount', ctypes.c_ulong),
                        ('PeakWorkingSetSize', ctypes.c_size_t),
                        ('WorkingSetSize', ctypes.c_size_t),
                        ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                        ('PagefileUsage', ctypes.c_size_t),
                        ('PeakPagefileUsage', ctypes.c_size_t)]
        c = COUNTERS()
        c.cb = ctypes.sizeof(c)
        fn = ctypes.windll.psapi.GetProcessMemoryInfo
        fn.argtypes = [ctypes.c_void_p, ctypes.POINTER(COUNTERS), ctypes.c_ulong]
        if fn(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return round(c.WorkingSetSize / 1048576.0, 1)
    except Exception:
        pass
    return 0.0


def _size_mb(p):
    try:
        return round(Path(p).stat().st_size / 1048576.0, 1)
    except Exception:
        return 0.0


def _dir_usage(p):
    total = 0
    n = 0
    try:
        for f in Path(p).iterdir():
            try:
                if f.is_file():
                    total += f.stat().st_size
                    n += 1
            except Exception:
                continue
    except Exception:
        return 0.0, 0
    return round(total / 1048576.0, 1), n


def _disk_free_gb(p):
    try:
        return round(shutil.disk_usage(str(p)).free / 1073741824.0, 1)
    except Exception:
        return -1.0


def sample(app_dir=None, data_dir=None, snip_dir=None):
    """采一次样，返回 {指标: 值}。纯读取，无副作用 —— 测试与体检都用它。"""
    app = Path(app_dir) if app_dir else _CTX['app_dir']
    data = Path(data_dir) if data_dir else _CTX['data_dir']
    if snip_dir is None:
        snip_dir = Path(os.environ.get('TEMP', '')) / 'MemexSnip'
    snap_dir = Path(snip_dir)
    s = {}
    s['rss_mb'] = _rss_mb()
    if data:
        s['db_mb'] = _size_mb(data / 'brain.db')
        s['wal_mb'] = _size_mb(data / 'brain.db-wal')
    if app:
        s['debug_log_mb'] = _size_mb(app / 'debug.log')
    s['snip_dir_mb'], s['snip_dir_files'] = _dir_usage(snap_dir)
    s['disk_free_gb'] = _disk_free_gb((data or app or Path('.')))
    return s


def evaluate(s):
    """把一次采样翻成 [(level, kind, 说明)]。level: warn / high。"""
    out = []
    t = THRESHOLDS
    if s.get('rss_mb', 0) >= t['rss_high_mb']:
        out.append(('high', 'rss', '常驻内存 %s MB ≥ %s MB' % (s['rss_mb'], t['rss_high_mb'])))
    elif s.get('rss_mb', 0) >= t['rss_warn_mb']:
        out.append(('warn', 'rss', '常驻内存 %s MB ≥ %s MB' % (s['rss_mb'], t['rss_warn_mb'])))
    if s.get('db_mb', 0) >= t['db_warn_mb']:
        out.append(('warn', 'db', 'brain.db %s MB ≥ %s MB' % (s['db_mb'], t['db_warn_mb'])))
    if s.get('wal_mb', 0) >= t['wal_warn_mb']:
        out.append(('warn', 'wal', 'WAL %s MB ≥ %s MB' % (s['wal_mb'], t['wal_warn_mb'])))
    if s.get('snip_dir_mb', 0) >= t['snip_dir_warn_mb']:
        out.append(('warn', 'snip_dir_mb', '截图临时目录 %s MB ≥ %s MB'
                    % (s['snip_dir_mb'], t['snip_dir_warn_mb'])))
    if s.get('snip_dir_files', 0) >= t['snip_dir_warn_files']:
        out.append(('warn', 'snip_dir_files', '截图临时文件 %s 个 ≥ %s 个'
                    % (s['snip_dir_files'], t['snip_dir_warn_files'])))
    if 0 <= s.get('disk_free_gb', 99) < t['disk_free_warn_gb']:
        out.append(('high', 'disk', '磁盘剩余 %s GB < %s GB'
                    % (s['disk_free_gb'], t['disk_free_warn_gb'])))
    return out


def _rotate_log(app):
    """debug.log 超限即轮转：debug.log → debug.log.1，旧的 .1 丢弃。"""
    src = Path(app) / 'debug.log'
    keep = Path(app) / 'debug.log.1'
    try:
        if not src.is_file():
            return False
        if keep.exists():
            keep.unlink()
        os.replace(str(src), str(keep))
        return True
    except Exception:
        return False


def _remediate(app, s, alerts):
    """有限自动处置。只做能安全重复做的三件事。"""
    done = []
    if s.get('debug_log_mb', 0) >= THRESHOLDS['debug_log_rotate_mb'] and app:
        if _rotate_log(app):
            done.append('debug.log 已轮转（%.1f MB）' % s['debug_log_mb'])
    # 截图临时目录：交给 snip_overlay 自己的清理（它负责 1h/6h 的年龄规则），
    # 这里只在「数量已失控」时强制清一次，避免把正在用的截图删掉。
    if s.get('snip_dir_files', 0) >= THRESHOLDS['snip_dir_warn_files']:
        try:
            import snip_overlay
            snip_overlay.cleanup_stale()
            done.append('截图临时目录已触发清理（%d 个文件）' % s['snip_dir_files'])
        except Exception as e:
            done.append('截图清理失败: %r' % (e,))
    # WAL：keeper 本来自会收，这里只在异常大时提示它立刻跑一次
    if s.get('wal_mb', 0) >= THRESHOLDS['wal_warn_mb']:
        try:
            import brain
            fn = getattr(brain, 'wal_checkpoint_now', None)
            if callable(fn):
                fn()
                done.append('已请求一次 WAL checkpoint（%.1f MB）' % s['wal_mb'])
        except Exception:
            pass
    return done


def _loop():
    while not _CTX['stop']:
        try:
            s = sample()
            STATE.clear()
            STATE.update(s)
            alerts = evaluate(s)
            done = _remediate(_CTX['app_dir'], s, alerts)
            log = _CTX['log']
            # 只在「有超标」或「处置过」时写盘，正常心跳不刷日志
            if alerts or done:
                msg = 'cap: ' + ', '.join('%s=%s' % (k, s.get(k)) for k in
                                          ('rss_mb', 'db_mb', 'wal_mb', 'snip_dir_mb',
                                           'snip_dir_files', 'disk_free_gb'))
                if alerts:
                    msg += ' | ' + '; '.join(a[2] for a in alerts)
                if done:
                    msg += ' | ' + '; '.join(done)
                if log:
                    try:
                        log(msg)
                    except Exception:
                        pass
                for a in alerts:
                    _CTX['alerts'].append((time.strftime('%Y-%m-%d %H:%M:%S'), a[0], a[1], a[2]))
                del _CTX['alerts'][:-50]
        except Exception:
            pass
        for _ in range(INTERVAL_SECS):
            if _CTX['stop']:
                return
            time.sleep(1)


def start(app_dir=None, data_dir=None, log=None):
    """启动看门狗线程。重复调用是幂等的。"""
    _CTX['app_dir'] = Path(app_dir) if app_dir else None
    _CTX['data_dir'] = Path(data_dir) if data_dir else None
    _CTX['log'] = log
    if _CTX['thread'] and _CTX['thread'].is_alive():
        return True
    _CTX['stop'] = False
    t = threading.Thread(target=_loop, daemon=True, name='capacity-watchdog')
    _CTX['thread'] = t
    t.start()
    return True


def stop():
    _CTX['stop'] = True


def recent_alerts(limit=20):
    return _CTX['alerts'][-limit:]
