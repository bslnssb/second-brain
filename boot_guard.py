# -*- coding: utf-8 -*-
"""第 571 项：连续启动失败守卫（安全模式）。

要解决的具体场景：某次更新后 Memex 一启动就崩（典型是 WebView2 合成层、
损坏的主题图、或某个后台任务在初始化时把进程带走）。用户看到的是「双击 → 闪一下没了」，
既没有界面也没有日志入口，只能卸载。

run_state.json（error_report）记的是「这一轮」的存活状态，进程被反复重启时
每次都是新 pid，看不出「已经连着三次没活到界面」。所以这里单独维护一个跨轮计数：

    begin()        每次真正的 UI 启动调用：上一轮没走到 healthy → 记一次失败
    mark_healthy() 窗口起来并稳定 20 秒后调用：清零
    mark_clean()   用户正常退出时调用：清零（否则「开一下马上关」会被算成失败）
    clear()        界面上点「退出安全模式并重启」时调用

连续 3 次没活到 healthy → 本次启动进安全模式：
  - 关掉 WebView2 硬件加速（内存/显卡驱动导致的崩溃里，这是最常见的一类）
  - 不启动本地语义索引、不做启动后台清理（这两个是最重的初始化）
  - 界面上挂一条横幅，说明发生了什么，并给一个「退出安全模式并重启」的出口
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

NAME = 'boot_guard.json'
FAIL_LIMIT = 3
HEALTHY_DELAY = 20.0        # 窗口起来后再观察 20 秒才算「活下来了」

_CTX = {'dir': None, 'active': False, 'streak': 0, 'attempts': 0,
        'reason': '', 'since': 0.0}


def configure(app_dir):
    _CTX['dir'] = Path(app_dir)


def _path():
    d = _CTX['dir']
    if d is None:
        return None
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        return None
    return Path(d) / NAME


def _read():
    p = _path()
    if p is None or not p.is_file():
        return {}
    try:
        d = json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return {}
    return d if isinstance(d, dict) else {}


def _write(obj):
    p = _path()
    if p is None:
        return False
    tmp = p.with_suffix('.json.tmp')
    try:
        tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')
        os.replace(tmp, p)
        return True
    except Exception:
        try:
            tmp.unlink()
        except Exception:
            # 删不掉就留着：路径固定（.json.tmp），下一次写会直接覆盖
            tmp = None
        return False


def begin(app_dir=None):
    """启动时调用一次。返回 {'safe': bool, 'streak': int, 'limit': int}。"""
    if app_dir is not None:
        configure(app_dir)
    st = _read()
    pending = bool(st.get('pending'))
    try:
        streak = int(st.get('fail_streak') or 0)
    except Exception:
        streak = 0
    # 上一轮没走到 healthy（崩了/被强杀）才算一次失败；正常退出会清掉 pending
    streak = streak + 1 if pending else 0
    safe = streak >= FAIL_LIMIT
    attempts = 0
    try:
        attempts = int(st.get('attempts') or 0) + 1
    except Exception:
        attempts = 1
    _CTX.update({'active': safe, 'streak': streak, 'attempts': attempts,
                 'reason': 'consecutive_failures' if safe else '',
                 'since': time.time() if safe else 0.0})
    _write({'v': 1, 'fail_streak': streak, 'pending': True, 'safe': safe,
            'attempts': attempts, 'at': time.strftime('%Y-%m-%dT%H:%M:%S')})
    return {'safe': safe, 'streak': streak, 'limit': FAIL_LIMIT}


def mark_healthy_later(delay=None):
    """窗口 ready 之后调：等 delay 秒（默认 20）再算「真的活下来了」。

    直接 mark_healthy 会把「刚起来 2 秒又崩」也算成功，那种情况仍然要计失败。
    """
    import threading
    d = float(HEALTHY_DELAY if delay is None else delay)
    t = threading.Timer(d, mark_healthy)
    t.daemon = True
    t.start()
    return t


def mark_healthy():
    """窗口起来了并稳定运行：清零失败计数，但本次的安全模式状态保留给界面看。"""
    if _CTX['dir'] is None:
        return False
    streak = 0
    _CTX.update({'streak': 0})
    return _write({'v': 1, 'fail_streak': streak, 'pending': False,
                   'safe': False, 'attempts': _CTX['attempts'],
                   'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                   'healthy_at': time.strftime('%Y-%m-%dT%H:%M:%S')})


def mark_clean():
    """用户正常退出：pending 清掉，免得下一次启动被算成「上次崩了」。"""
    if _CTX['dir'] is None:
        return False
    _CTX.update({'streak': 0})
    return _write({'v': 1, 'fail_streak': 0, 'pending': False, 'safe': False,
                   'attempts': _CTX['attempts'],
                   'at': time.strftime('%Y-%m-%dT%H:%M:%S')})


def clear():
    """界面点「退出安全模式并重启」：把计数与安全标记一起清掉。"""
    _CTX.update({'active': False, 'streak': 0, 'reason': '', 'since': 0.0})
    return mark_clean()


def state():
    return {'safe': bool(_CTX['active']), 'fail_streak': int(_CTX['streak']),
            'limit': FAIL_LIMIT, 'attempts': int(_CTX['attempts']),
            'reason': _CTX['reason'], 'since': int(_CTX['since'] or 0)}


def active():
    return bool(_CTX['active'])
