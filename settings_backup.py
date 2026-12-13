#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""设置备份 / 导入还原（纯标准库 zipfile）。

只打包**配置类小文件**，绝不打包：``brain.db``（用户索引，可能上 G）、
``license.json``（授权码，换机无效且属隐私）、``debug.log``（可能含路径）、
``ocr_batch.json``（队列状态，跨机无意义）、``error_report.json``（本机报告开关）、
``error_ingest.json``（开发者侧接收端地址与凭据，绝不能随备份流转）。

导入时逐条校验：文件名白名单、无路径分隔符 / ``..``、单文件 ≤ 1MB、
总条目 ≤ 12、JSON 必须能解析；还原前把现有文件整体复制到
``backup_before_restore_<时间>/``，再用临时文件 + ``os.replace`` 原子替换。
不使用 ``extractall``，天然避开 zip slip。
"""

from __future__ import annotations

import io
import json
import os
import re
import time
import zipfile
from pathlib import Path

# 能被还原的文件白名单。新增配置文件（比如索引集）要显式加到这里。
ALLOW = (
    'settings.json',
    'scope.json',
    'saved_searches.json',
    'libsets.json',
    'apps.json',
    'lang.txt',
)
MANIFEST = 'manifest.json'
MAX_ZIP = 512 * 1024
MAX_MEMBER = 1024 * 1024
MAX_MEMBERS = 12
SAFE_NAME = re.compile(r'^[A-Za-z0-9_.\-]{1,60}$')

# 第 511 项：备份里**不带密钥**。settings.json 里有三处敏感值：
#   ai_integrations[].key            AI 接入的 MCP Key
#   trans_byok[].{key,secret}        翻译自带密钥
#   data_sources.custom[].token      自定义数据源 Bearer Token
# 导出时一律抹空，导入时再从本机现有文件里补回来（换电脑则需要重新粘贴）。
_AI_KEY_FIELDS = ('key',)
_BYOK_SECRET_FIELDS = ('key', 'secret')


def _redact_settings(data: bytes) -> bytes:
    """导出用：把 settings.json 里的密钥抹空。解析失败就原样返回（不阻断备份）。"""
    try:
        v = json.loads(data.decode('utf-8'))
    except Exception:
        return data
    if not isinstance(v, dict):
        return data
    for it in (v.get('ai_integrations') or []):
        if isinstance(it, dict):
            for f in _AI_KEY_FIELDS:
                if it.get(f):
                    it[f] = ''
    by = v.get('trans_byok')
    if isinstance(by, dict):
        for cfg in by.values():
            if isinstance(cfg, dict):
                for f in _BYOK_SECRET_FIELDS:
                    if cfg.get(f):
                        cfg[f] = ''
    ds = v.get('data_sources')
    if isinstance(ds, dict):
        for c in (ds.get('custom') or []):
            if isinstance(c, dict) and c.get('token'):
                c['token'] = ''
                # token_set 只是「本机存过 Token」的标记，抹空 token 后必须一起置否，
                # 否则界面会显示「已保存」但实际没有值。
                c['token_set'] = False
    return json.dumps(v, ensure_ascii=False, indent=2).encode('utf-8')


def _merge_secrets(new_data: bytes, cur_data: bytes) -> bytes:
    """导入用：备份里被抹空的密钥，用本机现有 settings.json 的值补回来。

    只在「新值是空的、旧值有」时补 —— 用户在新备份里明确清空某项时不会被旧值复活。
    """
    try:
        nv = json.loads(new_data.decode('utf-8'))
        cv = json.loads(cur_data.decode('utf-8'))
    except Exception:
        return new_data
    if not (isinstance(nv, dict) and isinstance(cv, dict)):
        return new_data

    cur_ai = {str(x.get('id')): x for x in (cv.get('ai_integrations') or [])
              if isinstance(x, dict)}
    for it in (nv.get('ai_integrations') or []):
        if isinstance(it, dict) and not it.get('key'):
            old = cur_ai.get(str(it.get('id')))
            if old and old.get('key'):
                it['key'] = old['key']

    nby, cby = nv.get('trans_byok'), cv.get('trans_byok')
    if isinstance(nby, dict) and isinstance(cby, dict):
        for eng, cfg in nby.items():
            old = cby.get(eng)
            if isinstance(cfg, dict) and isinstance(old, dict):
                for f in _BYOK_SECRET_FIELDS:
                    if not cfg.get(f) and old.get(f):
                        cfg[f] = old[f]

    nds, cds = nv.get('data_sources'), cv.get('data_sources')
    if isinstance(nds, dict) and isinstance(cds, dict):
        cur_c = {str(x.get('id')): x for x in (cds.get('custom') or [])
                 if isinstance(x, dict)}
        for c in (nds.get('custom') or []):
            if isinstance(c, dict) and not c.get('token'):
                old = cur_c.get(str(c.get('id')))
                if old and old.get('token'):
                    c['token'] = old['token']
                    c['token_set'] = True
    return json.dumps(nv, ensure_ascii=False, indent=2).encode('utf-8')


def file_list(data_dir):
    """返回实际存在的、允许备份的文件名（稳定排序）。"""
    root = Path(data_dir)
    return [n for n in ALLOW if (root / n).is_file()]


def make_backup(data_dir, version=''):
    """返回 (建议文件名, zip 字节)。没有任何配置文件时仍产出只含 manifest 的备份。"""
    root = Path(data_dir)
    names = file_list(root)
    buf = io.BytesIO()
    manifest = {
        'app': 'Memex',
        'kind': 'settings-backup',
        'v': 1,
        'version': str(version or ''),
        'at': time.strftime('%Y-%m-%d %H:%M:%S'),
        'files': names,
        # 第 511 项：告诉用户这份备份里没有密钥（导入时从本机现有设置补回）。
        'secrets': 'redacted',
        'excludes': ['brain.db', 'license.json', 'debug.log', 'ocr_batch.json',
                     'error_report.json', 'error_ingest.json', 'libs/'],
    }
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))
        for n in names:
            try:
                data = (root / n).read_bytes()
            except OSError:
                continue
            # 第 511 项：settings.json 导出前抹掉密钥 —— 备份包会被随手发给别人/放网盘。
            if n == 'settings.json':
                data = _redact_settings(data)
            z.writestr(n, data[:MAX_MEMBER])
    raw = buf.getvalue()
    return 'Memex-设置备份_%s.zip' % time.strftime('%Y%m%d-%H%M%S'), raw


def inspect(raw):
    """只读检查一份备份，返回 (manifest, {文件名: bytes}) 或抛 ValueError。"""
    if not raw or len(raw) > MAX_ZIP:
        raise ValueError('备份文件为空或超过 512KB')
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except Exception:
        raise ValueError('不是有效的 zip 备份文件')
    with z:
        names = z.namelist()
        if not names or len(names) > MAX_MEMBERS:
            raise ValueError('备份条目数异常')
        out = {}
        for n in names:
            if n != MANIFEST and n not in ALLOW:
                raise ValueError('备份里有不允许的文件：%s' % n[:40])
            if not SAFE_NAME.match(n) or '..' in n or '/' in n or '\\' in n:
                raise ValueError('备份里有非法文件名')
            info = z.getinfo(n)
            if info.file_size > MAX_MEMBER:
                raise ValueError('备份条目过大：%s' % n[:40])
            data = z.read(n)
            if len(data) > MAX_MEMBER:
                raise ValueError('备份条目解压后过大')
            out[n] = data
        man = {}
        if MANIFEST in out:
            try:
                man = json.loads(out[MANIFEST].decode('utf-8'))
            except Exception:
                man = {}
            if not isinstance(man, dict):
                man = {}
        for n, data in out.items():
            if n == MANIFEST or n == 'lang.txt':
                continue
            try:
                v = json.loads(data.decode('utf-8'))
            except Exception:
                raise ValueError('%s 不是合法 JSON' % n)
            if not isinstance(v, (dict, list)):
                raise ValueError('%s 结构不是对象或数组' % n)
        return man, out


def restore(data_dir, raw):
    """校验 → 备份现有 → 原子替换。返回结构化结果，不抛异常给 HTTP 层。"""
    try:
        man, members = inspect(raw)
    except ValueError as e:
        return {'ok': False, 'err': str(e)}
    except Exception as e:
        return {'ok': False, 'err': '读取备份失败：%s' % type(e).__name__}
    root = Path(data_dir)
    targets = [n for n in ALLOW if n in members]
    if not targets:
        return {'ok': False, 'err': '备份里没有可还原的设置文件'}
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bak = root / ('backup_before_restore_' + stamp)
    try:
        bak.mkdir(parents=True, exist_ok=True)
        for n in targets:
            src = root / n
            if src.is_file():
                (bak / n).write_bytes(src.read_bytes())
    except OSError as e:
        return {'ok': False, 'err': '现有设置备份失败，已中止：%s' % type(e).__name__}
    done = []
    merged = []
    for n in targets:
        data = members[n]
        # 第 511 项：备份里的密钥是空的 —— 把本机现有的密钥按 id/引擎补回来，
        # 否则「导出 → 立刻导入」会把用户的 AI Key、翻译密钥、数据源 Token 全清掉。
        if n == 'settings.json':
            try:
                cur = (root / n).read_bytes()
            except OSError:
                cur = b''
            if cur:
                data = _merge_secrets(data, cur)
                merged.append(n)
        tmp = root / (n + '.tmp')
        try:
            tmp.write_bytes(data)
            os.replace(str(tmp), str(root / n))
            done.append(n)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
    return {'ok': bool(done), 'restored': done, 'backup_dir': str(bak),
            'secrets_merged': bool(merged),
            'from_version': (man or {}).get('version', ''),
            'at': (man or {}).get('at', '')}
