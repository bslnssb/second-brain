# -*- coding: utf-8 -*-
"""第 459 项：任意来源 / 自定义连接器。

设计边界（先做最实用的三路，不把 Gmail / Linear 硬抄进来）：
  · 浏览器历史：本机 Chrome / Edge / Brave 的 History 库，复制到临时目录后只读查询；
  · NAS / 网络位置：只查 Memex 已经索引过的 UNC 路径，避免实时扫 SMB 把搜索拖死；
  · 自定义连接器：GET JSON 接口，URL 里用 {query} 占位，Bearer Token 可选，
    字段映射可配（列表路径 / 标题 / 链接 / 摘要 / 路径）。

安全约定：
  · 自定义 URL 只允许 http/https；不允许 file://、javascript: 等；
  · 响应最多读 1.5 MB、最多 4 秒、最多 8 条；
  · 所有来源的异常只影响该来源，不让整次搜索失败。
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import sqlite3
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT = {'on': True, 'browser': True, 'nas': True, 'custom': []}
MAX_CUSTOM = 12
MAX_ITEMS = 8
TIMEOUT = 4.0
MAX_BYTES = 1536 * 1024

_CUSTOM_ID = re.compile(r'^[A-Za-z0-9_-]{1,32}$')
_FIELD_DEFAULT = {
    'items_path': 'items',
    'title_field': 'title',
    'url_field': 'url',
    'snippet_field': 'snippet',
    'path_field': 'path',
}


def _bool(v: Any, default: bool) -> bool:
    return v if isinstance(v, bool) else default


def _clean(v: Any, n: int = 200) -> str:
    return str(v or '').strip()[:n]


def _prev_map(prev: Any) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if isinstance(prev, dict):
        for c in (prev.get('custom') or []):
            if isinstance(c, dict) and c.get('id'):
                out[str(c['id'])] = c
    if isinstance(prev, list):
        for c in prev:
            if isinstance(c, dict) and c.get('id'):
                out[str(c['id'])] = c
    return out


def normalize(raw: Any, prev: Any = None) -> dict:
    """把前端/旧配置归一成稳定结构；非法自定义连接器抛 ValueError。

    单条连接器的错误带 id/name，方便前端指出是哪一行；整包不因此丢掉其它来源。
    """
    if not isinstance(raw, dict):
        raw = {}
    base = {'on': _bool(raw.get('on'), DEFAULT['on']),
            'browser': _bool(raw.get('browser'), DEFAULT['browser']),
            'nas': _bool(raw.get('nas'), DEFAULT['nas']),
            'custom': []}
    old = _prev_map(prev)
    custom = raw.get('custom')
    if custom is None:
        if isinstance(prev, dict):
            custom = prev.get('custom')
        elif isinstance(prev, list):
            custom = prev
        else:
            custom = []
    if not isinstance(custom, list):
        raise ValueError('custom 要是列表')
    if len(custom) > MAX_CUSTOM:
        raise ValueError('自定义来源最多 12 个')
    seen: set[str] = set()
    for i, c in enumerate(custom):
        if not isinstance(c, dict):
            raise ValueError(f'第 {i + 1} 个来源不是对象')
        name = _clean(c.get('name'), 40)
        url = _clean(c.get('url'), 1000)
        cid = _clean(c.get('id'), 40)
        if not cid or not _CUSTOM_ID.match(cid):
            cid = 'c_' + secrets.token_hex(4)
        if cid in seen:
            cid = 'c_' + secrets.token_hex(4)
        seen.add(cid)
        if not name:
            raise ValueError(f'第 {i + 1} 个来源缺名称')
        if not url:
            raise ValueError(f'第 {i + 1} 个来源缺 URL')
        low = url.lower()
        if not (low.startswith('http://') or low.startswith('https://')):
            raise ValueError(f'{name}: URL 只支持 http/https')
        if '{query}' not in url:
            raise ValueError(f'{name}: URL 里要包含 {{query}}')
        item = {
            'id': cid,
            'name': name,
            'url': url,
            'on': _bool(c.get('on'), True),
        }
        for k, default in _FIELD_DEFAULT.items():
            v = _clean(c.get(k), 80) if k != 'items_path' else _clean(c.get(k), 120)
            item[k] = v or default
        token = c.get('token')
        if isinstance(token, str) and token.strip():
            item['token'] = token.strip()[:2000]
        elif cid in old and isinstance(old[cid].get('token'), str):
            item['token'] = old[cid]['token']
        # 不让前端把 masked token 写回来：token 字段只认原始值，空值保留旧 token
        base['custom'].append(item)
    return base


def public_config(cfg: Any) -> dict:
    """给前端看的配置：绝不回传 Token 原文。"""
    c = normalize(cfg) if isinstance(cfg, dict) else dict(DEFAULT)
    out = {'on': c['on'], 'browser': c['browser'], 'nas': c['nas'], 'custom': []}
    for x in c['custom']:
        y = {k: v for k, v in x.items() if k != 'token'}
        y['token_set'] = bool(x.get('token'))
        out['custom'].append(y)
    return out


def browser_profiles() -> list[dict]:
    """本机 Chrome / Edge / Brave 的 History 文件（只返回存在的）。"""
    base = Path(os.environ.get('LOCALAPPDATA', '') or '')
    if not base:
        return []
    roots = [
        ('Chrome', base / 'Google' / 'Chrome' / 'User Data'),
        ('Edge', base / 'Microsoft' / 'Edge' / 'User Data'),
        ('Brave', base / 'BraveSoftware' / 'Brave-Browser' / 'User Data'),
    ]
    out: list[dict] = []
    for browser, root in roots:
        if not root.is_dir():
            continue
        try:
            dirs = [root / 'Default'] + sorted(
                p for p in root.iterdir() if p.is_dir() and p.name.startswith('Profile ')
            )
        except OSError:
            continue
        for d in dirs:
            h = d / 'History'
            if h.is_file():
                out.append({'browser': browser, 'profile': d.name, 'path': str(h),
                            'mtime': _safe_mtime(h)})
    return out


def _safe_mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def _like(s: str) -> str:
    return '%' + s.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'


def like_pattern(s: str) -> str:
    """给 NAS 的 SQL LIKE 用（配合 ESCAPE '\\'）。"""
    return _like(s)


def _chrome_ts(v: Any) -> float:
    try:
        n = int(v)
    except Exception:
        return 0.0
    if n <= 0:
        return 0.0
    return max(0.0, n / 1_000_000.0 - 11644473600.0)


def _safe_link(raw: str) -> tuple[str, str]:
    """浏览器/自定义来源的链接：http(s) 原样，file:// 转成本机路径，其余丢弃。"""
    u = _clean(raw, 2000)
    low = u.lower()
    if low.startswith('http://') or low.startswith('https://'):
        return u, ''
    if low.startswith('file://'):
        try:
            p = urllib.parse.unquote(urllib.parse.urlparse(u).path)
        except Exception:
            return '', ''
        if len(p) >= 3 and p[0] == '/' and p[2] == ':':
            p = p[1:]
        if p:
            return '', p.replace('/', os.sep)
    return '', ''


def _history_one(profile: dict, q: str, limit: int) -> list[dict]:
    """复制 History（含 WAL/SHM）再查，避免 Chrome 正在写时 database is locked。"""
    src = Path(profile['path'])
    with tempfile.TemporaryDirectory(prefix='memex-history-') as td:
        dst = Path(td) / 'History'
        try:
            shutil.copy2(src, dst)
            for suffix in ('-wal', '-shm'):
                p = Path(str(src) + suffix)
                if p.exists():
                    shutil.copy2(p, Path(str(dst) + suffix))
        except OSError:
            return []
        try:
            con = sqlite3.connect(str(dst))
            con.row_factory = sqlite3.Row
            rows = con.execute(
                "SELECT url,title,last_visit_time,visit_count FROM urls "
                "WHERE (title LIKE ? ESCAPE '\\' OR url LIKE ? ESCAPE '\\') "
                "ORDER BY last_visit_time DESC LIMIT ?",
                (_like(q), _like(q), max(1, min(20, limit))),
            ).fetchall()
        except sqlite3.Error:
            return []
        finally:
            try:
                con.close()
            except Exception:
                pass
    out = []
    for r in rows:
        url = _clean(r['url'], 2000)
        if not url:
            continue
        link, path = _safe_link(url)
        if not (link or path):
            continue
        out.append({
            'title': _clean(r['title'], 300) or url,
            'url': link,
            'path': path,
            'snippet': '',
            'browser': profile.get('browser') or '',
            'profile': profile.get('profile') or '',
            'visits': int(r['visit_count'] or 0),
            'mtime': _chrome_ts(r['last_visit_time']),
        })
    return out


def search_browser(q: str, limit: int = MAX_ITEMS, profiles: list[dict] | None = None) -> list[dict]:
    q = _clean(q, 300)
    if not q:
        return []
    found: list[dict] = []
    for p in (profiles if profiles is not None else browser_profiles()):
        for x in _history_one(p, q, limit):
            x['source'] = 'browser'
            found.append(x)
    found.sort(key=lambda x: -float(x.get('mtime') or 0))
    out, seen = [], set()
    for x in found:
        u = x.get('url') or ''
        if u in seen:
            continue
        seen.add(u)
        out.append(x)
        if len(out) >= limit:
            break
    return out


def nas_roots(dirs: Any) -> list[str]:
    """从索引范围里取 UNC 网络位置（\\\\NAS\\share / //NAS/share）。"""
    out, seen = [], set()
    for d in (dirs or []):
        s = str(d or '').strip()
        if not s:
            continue
        if not (s.startswith('\\\\') or s.startswith('//')):
            continue
        s = s.replace('/', '\\')
        s = s.rstrip('\\')
        if len(s) < 5:
            continue
        key = s.lower()
        if key not in seen:
            seen.add(key)
            out.append(s)
    return out


def _pick(obj: Any, field: str) -> Any:
    cur = obj
    for part in (field or '').split('.'):
        if not part:
            continue
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def _extract(payload: Any, path: str) -> list:
    cur = _pick(payload, path) if path else payload
    if isinstance(cur, list):
        return cur
    if isinstance(cur, dict):
        for k in ('items', 'results', 'data', 'hits'):
            if isinstance(cur.get(k), list):
                return cur[k]
    if isinstance(payload, list):
        return payload
    return []


def query_custom(conn: dict, q: str, limit: int = MAX_ITEMS) -> list[dict]:
    """GET 一个自定义 JSON 来源；失败抛 RuntimeError，由调用方收进 errors。"""
    url_tpl = _clean(conn.get('url'), 1000)
    if not url_tpl:
        raise RuntimeError('URL 为空')
    url = url_tpl.replace('{query}', urllib.parse.quote_plus(_clean(q, 300)))
    if not (url.lower().startswith('http://') or url.lower().startswith('https://')):
        raise RuntimeError('URL 只支持 http/https')
    headers = {'Accept': 'application/json', 'User-Agent': 'Memex/0.9.65'}
    token = conn.get('token')
    if isinstance(token, str) and token.strip():
        headers['Authorization'] = 'Bearer ' + token.strip()
    req = urllib.request.Request(url, headers=headers, method='GET')
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise RuntimeError('响应超过 1.5 MB')
            ctype = (r.headers.get('Content-Type') or '').lower()
            if ctype and 'json' not in ctype and 'text/' not in ctype:
                raise RuntimeError('响应不是 JSON')
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'HTTP {e.code}') from e
    except urllib.error.URLError as e:
        raise RuntimeError(f'连接失败: {e.reason}') from e
    except TimeoutError as e:
        raise RuntimeError('请求超时') from e
    try:
        payload = json.loads(raw.decode('utf-8', 'replace'))
    except Exception as e:
        raise RuntimeError('响应不是 JSON') from e
    items = _extract(payload, _clean(conn.get('items_path'), 120) or 'items')
    out = []
    for x in items:
        if not isinstance(x, dict):
            continue
        title = _clean(_pick(x, conn.get('title_field') or 'title'), 300)
        link_raw = _clean(_pick(x, conn.get('url_field') or 'url'), 2000)
        path_raw = _clean(_pick(x, conn.get('path_field') or 'path'), 2000)
        snippet = _clean(_pick(x, conn.get('snippet_field') or 'snippet'), 240)
        link, file_path = _safe_link(link_raw)
        path = file_path or path_raw
        if not (link or path):
            continue
        out.append({
            'title': title or link or path,
            'url': link,
            'path': path,
            'snippet': snippet,
            'source': 'custom',
            'mtime': 0,
        })
        if len(out) >= limit:
            break
    return out


def age_text(ts: float) -> str:
    """浏览器历史的时间用本地短格式；不依赖界面语言。"""
    if not ts:
        return ''
    try:
        return time.strftime('%Y-%m-%d %H:%M', time.localtime(ts))
    except Exception:
        return ''
