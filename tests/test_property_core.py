# -*- coding: utf-8 -*-
"""属性测试（core）：把历史修复的搜索/解析/抽取/路径/安全规则写成不变量。

与示例型回归测试不同，这里不固定单个输入，而是用 Hypothesis 生成
大量输入并验证「对所有输入都必须成立」的性质。覆盖条目见
tests/PROPERTY_TESTS.md。
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hypothesis import HealthCheck, given, settings, strategies as st  # noqa: E402

import brain  # noqa: E402

PBT = settings(max_examples=40, deadline=None, database=None,
               suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much])

WS = st.sampled_from(['', ' ', '  ', '\t', '\u3000'])
COLON = st.sampled_from([':', '：'])
TINY_WORD = st.text(alphabet=st.sampled_from('abcXYZ012汉字测试 '), min_size=1, max_size=8)


class SearchSyntaxPropertyTest(unittest.TestCase):
    """#229 / #294 / #309 / #462 / 2026-11-07 实测（size 过滤失效）。"""

    @PBT
    @given(ws1=WS, pfx=st.sampled_from(['ext', 'EXT', 'type', 'Type']),
           ws2=WS, colon=COLON, ws3=WS,
           val=st.sampled_from(['pdf', 'docx', 'PDF', 'word', 'excel', 'png', '*.pdf', 'pdf, docx']))
    def test_ext_syntax_spellings_equivalent(self, ws1, pfx, ws2, colon, ws3, val):
        raw = f"{ws1}{pfx}{ws2}{colon}{ws3}{val}"
        syn = brain.parse_qsyn(raw)
        self.assertIsNotNone(syn['ext'], raw)
        self.assertNotIn(pfx.lower(), syn['q'].lower(), syn['q'])
        # 全角/半角冒号、前后空白、大小写、*.pdf 都要得到同一组扩展名
        canonical = brain.parse_qsyn(f"ext:{val}")
        self.assertEqual(syn['ext'], canonical['ext'], raw)

    @PBT
    @given(kw=st.sampled_from(['报告', 'abc', '微信', 'x_y']),
           op=st.sampled_from(['>', '>=', '<', '<=']),
           num=st.integers(1, 999), unit=st.sampled_from(['', 'k', 'm', 'g', 't', 'M', 'K']),
           ws1=st.sampled_from([' ', '  ', '\t', '\u3000']), colon=st.sampled_from([':', '：', '']),
           use_colon=st.booleans(), ws2=WS)
    def test_size_syntax_spellings_equivalent(self, kw, op, num, unit, ws1, colon, use_colon, ws2):
        body = f"size{colon if use_colon else ''}{op}{num}{unit}"
        raw = f"{kw}{ws1}{body}{ws2}"
        syn = brain.parse_qsyn(raw)
        self.assertIsNotNone(syn['size'][0] or syn['size'][1], raw)
        self.assertIn(kw, syn['q'], raw)
        expected = num * brain._SU.get(unit.lower(), 1)
        if op in ('>', '>='):
            self.assertEqual(syn['size'], (expected, None), raw)
        else:
            self.assertEqual(syn['size'], (None, expected), raw)
        # 空格/全角冒号不能把语法吞回关键词
        self.assertNotIn('size', syn['q'].lower(), syn['q'])

    @PBT
    @given(word=st.sampled_from(['sizechart', 'filesize', 'dmg', 'datebook', 'c语言']))
    def test_unknown_prefix_stays_keyword(self, word):
        syn = brain.parse_qsyn(word)
        self.assertEqual(syn['q'], word)
        self.assertIsNone(syn['size'][0])
        self.assertIsNone(syn['days'])

    @PBT
    @given(lo=st.integers(0, 10 ** 9), hi=st.integers(0, 10 ** 9),
           size=st.integers(0, 10 ** 9))
    def test_size_filter_uses_z_field_for_all_sizes(self, lo, hi, size):
        # 结果来源统一产出 z；历史 bug 是只读 s -> size 条件永远放行
        syn = brain.parse_qsyn(f"size:{lo}..{hi}")
        self.assertIsNotNone(brain._sz_of({'z': size}), 'z 字段必须被识别')
        ok = brain.syn_ok('/tmp/x', brain._sz_of({'z': size}), None, syn)
        self.assertEqual(ok, lo <= size <= hi)
        # 信息不全时不拦（宁可多给一条）
        self.assertTrue(brain.syn_ok('/tmp/x', None, None, syn))

    @PBT
    @given(quoted=st.booleans(),
           folder=st.sampled_from(['我的 文件', 'D:\\work dir', '资料 库']))
    def test_quoted_folder_keeps_spaces(self, quoted, folder):
        tok = f'"{folder}/"' if quoted else f"{folder.replace(' ', '')}/"
        syn = brain.parse_qsyn(f"keyword {tok}")
        self.assertEqual(syn['folder'], folder if quoted else folder.replace(' ', ''))
        self.assertEqual(syn['q'], 'keyword')


class FtsLikePropertyTest(unittest.TestCase):
    """#208/#264/#532/#409：(C++/node.js/引号) FTS 语法错、短词 LIKE 转义。"""

    @PBT
    @given(q=st.text(alphabet=st.sampled_from(
        'abcABC012汉字+-*"()[]{}:^~\\/%_.,!? \u3000'), min_size=0, max_size=24))
    def test_fts_query_never_breaks_sqlite(self, q):
        con = sqlite3.connect(':memory:')
        try:
            con.execute('CREATE VIRTUAL TABLE docs USING fts5(body)')
            expr = brain._fts_query(q)
            if expr:
                # 任意用户输入都不能让 FTS5 抛语法错
                con.execute('SELECT rowid FROM docs WHERE docs MATCH ?', (expr,)).fetchall()
        finally:
            con.close()

    @PBT
    @given(tokens=st.lists(st.text(alphabet='abcdefghijklmnopqrstuvwxyz0123456789',
                                   min_size=3, max_size=8), min_size=1, max_size=3,
                           unique=True))
    def test_fts_query_hits_document_containing_all_tokens(self, tokens):
        con = sqlite3.connect(':memory:')
        try:
            con.execute('CREATE VIRTUAL TABLE docs USING fts5(body)')
            body = ' '.join(tokens)
            con.execute('INSERT INTO docs(body) VALUES (?)', (body,))
            expr = brain._fts_query(' '.join(tokens))
            row = con.execute('SELECT count(*) FROM docs WHERE docs MATCH ?', (expr,)).fetchone()
            self.assertEqual(row[0], 1)
        finally:
            con.close()

    @PBT
    @given(needle=st.text(alphabet='abc%_', min_size=1, max_size=6),
           hay=st.text(alphabet='abc%_', min_size=0, max_size=18))
    def test_like_escape_matches_literally(self, needle, hay):
        con = sqlite3.connect(':memory:')
        try:
            hit = con.execute("SELECT ? LIKE ? ESCAPE '\\'",
                              (hay, '%' + brain._like_esc(needle) + '%')).fetchone()[0]
            # SQLite LIKE 对 ASCII 大小写不敏感
            self.assertEqual(bool(hit), needle.casefold() in hay.casefold(),
                             (needle, hay))
        finally:
            con.close()

    @PBT
    @given(exts=st.lists(st.sampled_from(['pdf', 'PDF', '.docx', 'docx', 'xlsx', 'dwg', '*']),
                         min_size=1, max_size=4))
    def test_ext_clause_normalizes_every_value(self, exts):
        clause, args = brain._ext_clause(','.join(exts))
        self.assertIn('ext', clause)
        self.assertEqual(len(args), len(exts))
        for a, e in zip(args, exts):
            self.assertEqual(a, '.' + e.lstrip('.').lower())
        # 空字符串/纯点号不能生成恒假或报错的子句
        self.assertEqual(brain._ext_clause('  .  '), ('', []))


class TextAndGrammarPropertyTest(unittest.TestCase):
    """文本净化 / RTF / CSV / CJK bigram / 版本比较。"""

    @PBT
    @given(codes=st.lists(st.sampled_from(
        list(range(0, 32)) + [127, 0x9F, 0x20, 0x41, 0x4E2D, 0x1F600, 0xD800, 0xDFFF, 0xFFFD]),
        min_size=0, max_size=40))
    def test_clean_text_is_idempotent_and_storable(self, codes):
        s = ''.join(chr(c) for c in codes)
        cleaned = brain._clean_text(s)
        if cleaned is not None:
            cleaned.encode('utf-8')  # 孤立代理项已替换，绝不再抛 UnicodeEncodeError
            self.assertNotIn('\x00', cleaned)
            for ch in cleaned:
                if ch in '\t\n\r':
                    continue
                self.assertFalse(ord(ch) < 32, repr(ch))
            self.assertEqual(brain._clean_text(cleaned), cleaned)

    @PBT
    @given(texts=st.lists(st.text(alphabet='abcXYZ012汉字测试', min_size=1, max_size=6),
                          min_size=1, max_size=4))
    def test_rtf_unicode_escape_roundtrip(self, texts):
        def esc(t):
            out = []
            for ch in t:
                if ord(ch) < 128:
                    out.append(ch)
                else:
                    out.append('\\u%d?' % ord(ch))
            return ''.join(out)
        raw = ('{\\rtf1\\ansi ' + '\\par '.join(esc(t) for t in texts) + '}').encode('ascii')
        got = brain._rtf_text(raw)
        for t in texts:
            self.assertIn(t, got)

    @PBT
    @given(rows=st.lists(st.lists(st.text(alphabet='abcXYZ012汉字测试', min_size=1, max_size=6),
                                  min_size=1, max_size=3), min_size=1, max_size=3))
    def test_csv_rows_and_gbk_utf8_both_survive(self, rows):
        data = '\n'.join(','.join(r) for r in rows)
        with tempfile.TemporaryDirectory() as td:
            for enc in ('utf-8', 'gbk'):
                p = Path(td) / ('t_%s.csv' % enc)
                p.write_bytes(data.encode(enc))
                got = brain._csv_text(p) or ''
                for i, r in enumerate(rows, 1):
                    self.assertIn('第 %d 行' % i, got)
                    for cell in r:
                        self.assertIn(cell, got)

    @PBT
    @given(parts=st.lists(st.text(alphabet='汉字测试', min_size=1, max_size=5),
                          min_size=1, max_size=5))
    def test_cjk_grams_are_adjacent_unique_bigrams_no_cross_boundary(self, parts):
        text = '|'.join(parts)
        grams = brain._cjk_grams(text)
        self.assertEqual(len(grams), len(set(grams)))
        for g in grams:
            self.assertEqual(len(g), 2)
            self.assertTrue(all('\u4e00' <= c <= '\u9fff' for c in g))
        expected = []
        for part in parts:
            for i in range(len(part) - 1):
                g = part[i:i + 2]
                if g not in expected:
                    expected.append(g)
        self.assertEqual(grams, expected)

    @PBT
    @given(a=st.tuples(st.integers(0, 99), st.integers(0, 99), st.integers(0, 99)),
           b=st.tuples(st.integers(0, 99), st.integers(0, 99), st.integers(0, 99)))
    def test_version_tuple_is_numeric_total_order(self, a, b):
        sa = 'v%d.%d.%d' % a
        sb = 'V%d.%d.%d' % b
        self.assertEqual(brain.ver_tuple(sa), a)
        self.assertEqual(brain.ver_tuple(sb), b)
        self.assertEqual(brain.ver_tuple(sa) == brain.ver_tuple(sb), a == b)
        self.assertEqual(brain.ver_tuple(sa) < brain.ver_tuple(sb), a < b)
        self.assertGreater(brain.ver_tuple('v0.10.2'), brain.ver_tuple('v0.9.99'))


class SecurityAndConfigPropertyTest(unittest.TestCase):
    """#317/#387 一类：open_url / 升级包 URL / 调色板 / dev 接口闸门。"""

    @PBT
    @given(scheme=st.sampled_from(['http', 'file', 'ftp', 'data', 'HTTPS', '']),
           host=st.sampled_from(['github.com', 'example.com', 'cdn.example.com', '']),
           path=st.text(alphabet='abc/._-', max_size=12))
    def test_safe_asset_url_requires_https_and_allowlisted_host(self, scheme, host, path):
        u = f"{scheme}://{host}/{path}" if scheme else f"//{host}/{path}"
        extra = ('cdn.example.com',)
        got = brain._safe_asset_url(u, extra_hosts=extra)
        allowed = (scheme.lower() == 'https'
                   and host.lower() in set(brain._UPD_HOSTS) | set(extra))
        if allowed:
            self.assertEqual(got, u)
        else:
            self.assertEqual(got, '')

    @PBT
    @given(suffix=st.text(alphabet='abc/._-', max_size=12),
           lead=st.sampled_from(['', ' ', '\t']))
    def test_open_url_allowlist_is_boundary_exact(self, suffix, lead):
        official = brain.OFFICIAL_REPO
        with mock.patch.object(brain, 'update_sources', lambda: ('', '')):
            # 官方仓库本体与子路径放行（允许前导空白，实际会 strip）
            self.assertTrue(brain.url_allowed(lead + official))
            self.assertTrue(brain.url_allowed(lead + official + '/' + suffix))
            # 形似域名 / 前缀伪造一律拒绝
            self.assertFalse(brain.url_allowed(official + '-evil'))
            self.assertFalse(brain.url_allowed(official + '_evil'))
            self.assertFalse(brain.url_allowed('https://example.com/' + suffix))
            self.assertFalse(brain.url_allowed('file://' + official))
        with mock.patch.object(brain, 'update_sources', lambda: ('', 'https://pan.example/d')):
            self.assertTrue(brain.url_allowed('https://pan.example/d'))
            self.assertFalse(brain.url_allowed('https://pan.example/d/extra'))

    @PBT
    @given(vals=st.tuples(*[st.integers(0, 255) for _ in range(6)]),
           sep=st.sampled_from([' ', ', ', '  ', ',']))
    def test_palette_vars_canonicalize_or_reject(self, vals, sep):
        keys = brain._PALETTE_VAR_KEYS
        raw = {k: sep.join(str(v) for v in vals[:3]) if i == 0 else
               sep.join(str(vals[(i + j) % 6]) for j in range(3))
               for i, k in enumerate(keys)}
        got = brain._clean_palette_vars(raw)
        self.assertIsNotNone(got)
        self.assertEqual(set(got), set(keys))
        for v in got.values():
            parts = v.split()
            self.assertEqual(len(parts), 3)
            self.assertTrue(all(0 <= int(x) <= 255 for x in parts))
        # 任一越界/缺键/非字符串 -> 整包拒绝
        for bad in ({**raw, keys[0]: '256 0 0'}, {**raw, keys[0]: '0 0'}, {keys[0]: 1}, None):
            self.assertIsNone(brain._clean_palette_vars(bad))

    @PBT
    @given(raw=st.one_of(st.none(), st.text(alphabet='01 truefalse', max_size=10),
                         st.integers(-2, 5)))
    def test_dev_enabled_requires_exact_one(self, raw):
        env = {} if raw is None else {'MEMEX_DEV': str(raw)}
        with mock.patch.dict(brain.os.environ, env, clear=False):
            if 'MEMEX_DEV' not in env:
                brain.os.environ.pop('MEMEX_DEV', None)
            self.assertEqual(brain.dev_enabled(), str(raw).strip() == '1' if raw is not None else False)


if __name__ == '__main__':
    unittest.main()