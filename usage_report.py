#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""匿名使用统计（默认开启，可在设置里关闭）。

用户 2026-12-07 要求对齐 Listary 的「分享匿名信息以帮助改善」：
只发**功能调用次数 / 耗时档位 / 崩溃类型 / 版本 / 系统大类**，
不发搜索词、文件路径、文件名、剪贴板、索引内容，也不装机器 ID。

硬约束：
1. 默认开启（用户 2026-12-07 明确要求；可在设置里关掉）；只有 ``share`` 为真才联网。
2. 发之前可 ``preview()`` 看到完整 JSON；界面里有预览入口。
3. 24 小时最多一次；打开开关时立即发一次，之后随启动补发。
4. 端点复用错误日志的开发者侧配置（``error_ingest.json`` / 打包内置），
   客户端不能通过 API 指定地址；只允许 https 或本机 http。
5. 失败不重试轰炸：只记 ``fail`` 与 ``last_error``，等下一次 24h 窗口。
6. 无持久匿名 ID；每次上报就是一份当日聚合，服务端无法反查个人。
"""
from __future__ import annotations

import json
import os
import platform
import re
import threading
import time
from pathlib import Path

import error_report
import feature_metrics

CONF_NAME = 'usage_report.json'
MIN_GAP = 24 * 3600
MAX_FEATURES = 24
MAX_CRASH_KINDS = 12
MAX_ERR = 120

DEFAULTS = {
    # 用户 2026-12-07 明确要求：没人用的时候更需要这些聚合数据来定位问题，默认开启。
    # 仍可在设置 → 常规关掉；关掉后写 share=False，后续启动不再发。
    'share': True,
    'sent': 0,
    'fail': 0,
    'last_sent': 0.0,
    'last_error': '',
}

_CTX = {
    'dir': None,
    'version': '',
    'lock': threading.RLock(),
    'sending': False,
    'thread': None,
}


def configure(data_dir, version=''):
    """注入数据目录与版本；可重复调用。"""
    with _CTX['lock']:
        _CTX['dir'] = Path(data_dir) if data_dir else None
        if version:
            _CTX['version'] = str(version)


def _path():
    d = _CTX['dir']
    return (d / CONF_NAME) if d else None


def _safe_int(v, lo=0, hi=10 ** 9):
    try:
        return max(lo, min(hi, int(v)))
    except Exception:
        return lo


def _scrub(text):
    """错误文本里万一带出端点 URL（含 token），落盘和界面都只留占位。"""
    return re.sub(r'https?://\S+', '[endpoint]', str(text or ''))[:MAX_ERR]


def load_conf():
    out = dict(DEFAULTS)
    p = _path()
    if p is None:
        return out
    try:
        raw = json.loads(p.read_text(encoding='utf-8-sig'))
    except Exception:
        return out
    if not isinstance(raw, dict):
        return out
    out['share'] = bool(raw.get('share'))
    out['sent'] = _safe_int(raw.get('sent'))
    out['fail'] = _safe_int(raw.get('fail'))
    try:
        out['last_sent'] = float(raw.get('last_sent') or 0)
    except Exception:
        out['last_sent'] = 0.0
    out['last_error'] = _scrub(raw.get('last_error') or '')
    return out


def _save(conf):
    p = _path()
    if p is None:
        return
    try:
        conf = {**conf, 'last_error': _scrub(conf.get('last_error') or '')}
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(conf, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(str(tmp), str(p))
    except OSError:
        pass


def _fmt(ts):
    try:
        ts = float(ts or 0)
    except Exception:
        ts = 0.0
    if ts <= 0:
        return ''
    return time.strftime('%Y-%m-%d %H:%M', time.localtime(ts))


def status():
    c = load_conf()
    return {
        'ok': True,
        'share': bool(c['share']),
        'sent': c['sent'],
        'fail': c['fail'],
        'last_sent': _fmt(c['last_sent']),
        'last_error': c['last_error'],
        'endpoint': bool(error_report.endpoints()),
        'pending': bool(_CTX['sending']),
    }


def _features():
    out = []
    try:
        rows = feature_metrics.snapshot().get('features') or []
    except Exception:
        rows = []
    for r in rows[:MAX_FEATURES]:
        if not isinstance(r, dict):
            continue
        name = str(r.get('name') or '')[:32]
        if not name:
            continue
        out.append({
            'n': name,
            'c': _safe_int(r.get('calls')),
            'ok': _safe_int(r.get('ok')),
            'f': _safe_int(r.get('fail')),
            'e': _safe_int(r.get('empty')),
            't': _safe_int(r.get('timeout')),
            'p95': _safe_int(r.get('p95'), hi=600000),
            'b24': _safe_int((r.get('h24') or {}).get('bad')),
        })
    return out


def _crashes():
    counts = {}
    try:
        reports = error_report.list_reports()
    except Exception:
        reports = []
    for r in reports:
        kind = str(r.get('kind') or 'unknown')[:40]
        counts[kind] = counts.get(kind, 0) + 1
    if len(counts) > MAX_CRASH_KINDS:
        top = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:MAX_CRASH_KINDS]
        counts = dict(top)
    return counts


def build():
    """构造将要发送的 JSON。任何字段都必须是枚举/计数，不含用户内容。"""
    return {
        'v': 1,
        'app': 'SecondBrain',
        'version': _CTX['version'],
        'at': time.strftime('%Y-%m-%d'),
        'kind': 'usage',
        'where': 'usage_ping',
        'env': {
            'os': platform.system(),
            'os_release': platform.release(),
            'arch': platform.machine(),
        },
        'features': _features(),
        'crashes': _crashes(),
        'note': 'anonymous usage counts; no paths, search terms, file names or clipboard',
    }


def preview():
    return {'ok': True, 'text': json.dumps(build(), ensure_ascii=False, indent=2)}


def maybe_send(force=False):
    """到点才发；force=True 用于刚打开开关。返回最新状态。"""
    c = load_conf()
    if not c['share']:
        return status()
    if not force and c['last_sent'] and time.time() - c['last_sent'] < MIN_GAP:
        return status()
    if _CTX['sending']:
        return status()
    if not error_report.endpoints():
        _save({**load_conf(), 'last_error': '接收端未配置'})
        return status()

    # 用户可能在上面的检查之后关掉了开关；发之前再确认一次，避免关掉还外发
    if not load_conf()['share']:
        return status()

    with _CTX['lock']:
        if _CTX['sending']:
            return status()
        _CTX['sending'] = True
    try:
        payload = build()
        ok, err = error_report.post_anonymous(payload)
        c2 = load_conf()
        if ok:
            _save({**c2, 'sent': c2['sent'] + 1, 'last_sent': time.time(),
                   'last_error': ''})
        else:
            _save({**c2, 'fail': c2['fail'] + 1,
                   'last_error': str(err or '发送失败')[:MAX_ERR]})
    except Exception as e:
        _save({**load_conf(), 'fail': load_conf()['fail'] + 1,
               'last_error': (type(e).__name__ + ': ' + str(e))[:MAX_ERR]})
    finally:
        with _CTX['lock']:
            _CTX['sending'] = False
    return status()


def send_now():
    return maybe_send(True)


def set_share(on):
    _save({**load_conf(), 'share': bool(on), 'last_error': ''})
    if on:
        _spawn(True)
    return status()


def _spawn(force):
    old = _CTX.get('thread')
    if old is not None and old.is_alive():
        return
    t = threading.Thread(target=maybe_send, kwargs={'force': bool(force)},
                         name='usage-ping', daemon=True)
    _CTX['thread'] = t
    t.start()


def start():
    """启动后延迟 20 秒补发；没打开 share 就什么都不做。"""
    if not load_conf()['share']:
        return
    old = _CTX.get('thread')
    if old is not None and old.is_alive():
        return
    t = threading.Thread(target=_delayed, name='usage-boot', daemon=True)
    _CTX['thread'] = t
    t.start()


def _delayed():
    time.sleep(20)
    try:
        maybe_send(False)
    except Exception:
        pass
