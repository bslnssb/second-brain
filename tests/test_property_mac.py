# -*- coding: utf-8 -*-
"""属性测试（macOS 移植）：把 M-001 ~ M-041 中已修复的逻辑型 bug 写成性质。

运行环境不要求 macOS：AppKit / Foundation / ps 等全部按需打桩。
覆盖映射见 tests/PROPERTY_TESTS.md。
"""
from __future__ import annotations

import http.server
import inspect
import json
import os
import shlex
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hypothesis import HealthCheck, given, settings, strategies as st  # noqa: E402

import app_mac  # noqa: E402
import brain  # noqa: E402
import clipboard_mgr  # noqa: E402
import mac_hotkey  # noqa: E402
import translator  # noqa: E402
import tts  # noqa: E402

PBT = settings(max_examples=35, deadline=None, database=None,
               suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much])

CJK = st.text(alphabet='汉字测试', min_size=1, max_size=8)
ASCII_WORD = st.text(alphabet='abcXYZ012', min_size=1, max_size=8)


class MacFirstRunPropertyTest(unittest.TestCase):
    """M-001：.app 目录包只收包本身，不进 Contents（任意深度/数量/大小写）。"""

    @PBT
    @given(n_apps=st.integers(1, 3), nested=st.booleans(),
           suffix=st.sampled_from(['.app', '.APP', '.App']),
           plain=st.integers(0, 3))
    def test_quick_names_never_descends_into_app_bundles(self, n_apps, nested, suffix, plain):
        walked = []
        rows = []
        real_walk = os.walk

        class FakeCon:
            def execute(self, *a, **k):
                return self

            def executemany(self, sql, seq):
                for item in seq or []:
                    rows.append(item)

            def commit(self):
                return None

            def close(self):
                return None

        saved_fr = dict(brain.FIRST_RUN)
        try:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                app_paths = []
                for i in range(n_apps):
                    base = root / ('sub' if nested and i % 2 else '')
                    app = base / f'Tool{i}{suffix}'
                    (app / 'Contents' / 'MacOS').mkdir(parents=True)
                    (app / 'Contents' / 'MacOS' / f'Tool{i}').write_bytes(b'x')
                    (app / 'Contents' / 'Info.plist').write_bytes(b'plist')
                    app_paths.append(os.path.normpath(str(app)))
                files = []
                for j in range(plain):
                    p = root / f'plain{j}.txt'
                    p.write_bytes(b'hi')
                    files.append(os.path.normpath(str(p)))

                def spy(top, *a, **k):
                    for row in real_walk(top, *a, **k):
                        walked.append(os.path.normpath(row[0]))
                        yield row

                brain.FIRST_RUN.update(cancel=False, paused=False)
                with mock.patch.object(brain.os, 'walk', spy), \
                        mock.patch.object(brain, 'init_db', lambda *a, **k: FakeCon()):
                    brain._quick_names([str(root)], budget=10 ** 6, max_files=10 ** 6)

                for w in walked:
                    low = os.path.normcase(w)
                    for ap in app_paths:
                        ap_nc = os.path.normcase(ap)
                        self.assertFalse(low.startswith(ap_nc + os.sep),
                                         f'不应走进 .app 内部：{w}')
                listed = {os.path.normcase(str(r[0])) for r in rows if r}
                for ap in app_paths:
                    self.assertIn(os.path.normcase(ap), listed)
                for f in files:
                    self.assertIn(os.path.normcase(f), listed)
        finally:
            brain.FIRST_RUN.clear()
            brain.FIRST_RUN.update(saved_fr)


class QuietServerAndDevGatePropertyTest(unittest.TestCase):
    """M-002 / M-003 / M-022 / M-041 的跨平台契约。"""

    @PBT
    @given(host=st.sampled_from(['127.0.0.1', '0.0.0.0']))
    def test_bind_never_resolves_fqdn(self, host):
        with mock.patch('socket.getfqdn', side_effect=AssertionError('不许反查')):
            srv = brain._QuietServer((host, 0), http.server.BaseHTTPRequestHandler)
            try:
                h, p = srv.server_address[:2]
                self.assertEqual((h, p), (host, srv.server_port))
                self.assertEqual(srv.server_name, host)
            finally:
                srv.server_close()

    @PBT
    @given(langid=st.one_of(st.integers(0, 0xFFFF), st.none(), st.just(object())))
    def test_system_ui_lang_never_raises_on_weird_langid(self, langid):
        fake_win = types.SimpleNamespace(
            kernel32=types.SimpleNamespace(GetUserDefaultUILanguage=lambda: langid))
        with mock.patch.object(sys, 'platform', 'win32'), \
                mock.patch.object(brain.ctypes, 'windll', fake_win, create=True):
            got = brain.system_ui_lang()
        self.assertIn(got, ('zh', 'zh-tw', 'en', 'es', 'pt', 'hi'))

    @PBT
    @given(langid=st.integers(0, 0xFFFF))
    def test_system_ui_lang_windows_mapping_is_total(self, langid):
        fake_win = types.SimpleNamespace(
            kernel32=types.SimpleNamespace(GetUserDefaultUILanguage=lambda: langid))
        with mock.patch.object(sys, 'platform', 'win32'), \
                mock.patch.object(brain.ctypes, 'windll', fake_win, create=True):
            got = brain.system_ui_lang()
            prim = langid & 0x3FF
            sub = langid >> 10
            expected = 'zh-tw' if prim == 4 and sub in (1, 3, 5) else \
                ('zh' if prim == 4 else {0x09: 'en', 0x0A: 'es', 0x16: 'pt', 0x39: 'hi'}.get(prim, 'en'))
            self.assertEqual(got, expected)

    @PBT
    @given(loc=st.one_of(
        st.sampled_from(['zh_CN', 'zh_TW', 'zh-Hant-HK', 'en_US', 'es_MX', 'pt_BR', 'hi_IN', 'fr_FR', '']),
        st.text(alphabet='abc_-', max_size=10)))
    def test_system_ui_lang_mac_locale_branch(self, loc):
        with mock.patch.object(sys, 'platform', 'darwin'), \
                mock.patch.dict(sys.modules, {'Foundation': None}), \
                mock.patch.dict(os.environ, {'AppleLocale': loc, 'LANG': ''}):
            got = brain.system_ui_lang()
        self.assertIn(got, ('zh', 'zh-tw', 'en', 'es', 'pt', 'hi'))

    def test_privacy_manifest_and_versions_are_consistent(self):
        texts = {
            'brain': (ROOT / 'brain.py').read_text(encoding='utf-8'),
            'setup': (ROOT / 'setup_app.py').read_text(encoding='utf-8'),
            'json': (ROOT / 'version.json').read_text(encoding='utf-8'),
        }
        import re
        v1 = re.search(r"APP_VERSION\s*=\s*'v?([\d.]+)'", texts['brain']).group(1)
        v2 = re.search(r"^VERSION\s*=\s*'([\d.]+)'", texts['setup'], re.M).group(1)
        v3 = json.loads(texts['json'])['version'].lstrip('v')
        self.assertEqual({v1, v2, v3}, {v1})
        r = subprocess.run([sys.executable, str(ROOT / 'tools' / 'check_public.py')],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class HotkeyPropertyTest(unittest.TestCase):
    """M-005 / M-019 / M-030 / M-031 / M-033 的热键状态机与身份仲裁。"""

    def _hk(self):
        fired = []
        hk = mac_hotkey.MacHotkey(lambda: fired.append('summon'),
                                  lambda: fired.append('detail'))
        hk.summon_mode = 'double_ctrl'
        hk.detail_mode = 'double_alt'
        hk._last_fire = {'summon': -1000.0, 'detail': -1000.0}
        return hk, fired

    @PBT
    @given(hold1=st.floats(0, 0.8), gap=st.floats(0, 1.5),
           use_kcount=st.booleans(), kdelta=st.integers(0, 3))
    def test_double_tap_fires_iff_gaps_and_no_intervening_key(self, hold1, gap, use_kcount, kdelta):
        hk, fired = self._hk()
        t0 = 100.0
        t1 = t0 + hold1
        t2 = t1 + gap
        clock = [t0, t1, t2]
        with mock.patch.object(mac_hotkey.time, 'monotonic', lambda: clock.pop(0)):
            if use_kcount:
                hk._modifier(59, True, t0, kcount=10)
                hk._modifier(59, False, t1, kcount=10)
                hk._modifier(59, True, t2, kcount=10 + kdelta)
            else:
                hk._modifier(59, True, t0)
                hk._modifier(59, False, t1)
                hk._modifier(59, True, t2)
        should = gap <= mac_hotkey.DOUBLE_GAP and (t2 - t0) <= mac_hotkey.DOUBLE_GAP * 2
        if use_kcount and kdelta:
            should = False
        self.assertEqual(len(fired), 1 if should else 0, (hold1, gap, use_kcount, kdelta))

    @PBT
    @given(steps=st.lists(st.tuples(st.booleans(), st.floats(0, 2.0),
                                    st.one_of(st.none(), st.integers(0, 5))),
                          min_size=0, max_size=20))
    def test_modifier_state_machine_is_total(self, steps):
        hk, fired = self._hk()
        t = 0.0
        kc = 0
        for down, dt, delta in steps:
            t += dt
            if delta is not None:
                kc += delta
            hk._modifier(59, down, t, kcount=kc if delta is not None else None)
            stt = hk._state.get(59)
            if stt is not None:
                self.assertIsInstance(stt['down'], bool)
        self.assertTrue(all(x in ('summon', 'detail') for x in fired))

    @PBT
    @given(cooldown=st.floats(0, mac_hotkey.FIRE_COOLDOWN * 2),
           which=st.sampled_from(['summon', 'detail']))
    def test_fire_respects_cooldown(self, cooldown, which):
        hk, fired = self._hk()
        hk._last_fire[which] = 0.0
        with mock.patch.object(mac_hotkey.time, 'monotonic', lambda: cooldown):
            hk._fire(which)
        self.assertEqual(len(fired), 1 if cooldown >= mac_hotkey.FIRE_COOLDOWN else 0)

    @PBT
    @given(kinds=st.lists(st.sampled_from(['app', 'dev']), min_size=0, max_size=4),
           starts=st.lists(st.integers(0, 5000), min_size=4, max_size=4),
           ports=st.lists(st.integers(1, 9999), min_size=4, max_size=4))
    def test_hotkey_arbitration_priority_and_permutation_invariance(self, kinds, starts, ports):
        specs = [(kinds[i % len(kinds)] if kinds else 'dev', starts[i], ports[i])
                 for i in range(max(1, len(kinds)))]
        if len(kinds) == 0:
            specs = []

        def run(order):
            td = tempfile.TemporaryDirectory()
            try:
                idir = Path(td.name)
                me = os.getpid()
                alive = {me}
                start_map = {}
                my_start = 2000
                start_map[me] = my_start
                peers = []
                for idx, (kind, start, port) in enumerate(order):
                    pid = 900000 + idx * 13
                    rec = {'pid': pid, 'start_epoch': start, 'kind': kind,
                           'port': port, 'uuid': f'p{idx}'}
                    (idir / f'p{idx}.json').write_text(json.dumps(rec), encoding='utf-8')
                    alive.add(pid)
                    start_map[pid] = start
                    peers.append(rec)
                with mock.patch.dict(os.environ, {'MEMEX_INSTANCES_DIR': str(idir)}), \
                        mock.patch.dict(os.environ, {}, clear=False), \
                        mock.patch.object(app_mac, '_my_instance_kind', lambda: run.my_kind), \
                        mock.patch.object(app_mac, '_proc_start_epoch', lambda p: start_map.get(int(p))), \
                        mock.patch.object(app_mac, '_pid_alive', lambda p: int(p) in alive), \
                        mock.patch.object(app_mac, '_running_app_pids', lambda: []):
                    os.environ.pop('MEMEX_HOTKEY_FORCE', None)
                    app_mac._instance_file_path = None
                    app_mac._hotkey_force_inproc = False
                    got = app_mac.hotkey_arbitration()
                return got, peers, me, my_start
            finally:
                td.cleanup()

        for my_kind in ('dev', 'app'):
            run.my_kind = my_kind
            (mine, owner), peers, me, my_start = run(specs)
            apps = sorted([p for p in peers if p['kind'] == 'app'],
                          key=lambda p: (p['start_epoch'], p['pid']))
            devs = sorted([p for p in peers if p['kind'] == 'dev'],
                          key=lambda p: (p['start_epoch'], p['pid']))
            mykey = (my_start, me)
            if my_kind == 'dev' and apps:
                exp = (False, apps[0])
            elif my_kind == 'app' and apps and (apps[0]['start_epoch'], apps[0]['pid']) < mykey:
                exp = (False, apps[0])
            elif my_kind == 'dev' and devs and (devs[0]['start_epoch'], devs[0]['pid']) < mykey:
                exp = (False, devs[0])
            else:
                exp = (True, None)
            self.assertEqual(mine, exp[0], (my_kind, specs))
            if exp[1] is None:
                self.assertIsNone(owner)
            else:
                self.assertEqual(owner['pid'], exp[1]['pid'])
                self.assertEqual(owner['kind'], exp[1]['kind'])
                self.assertNotEqual(owner['pid'], me)
            # 文件枚举顺序不应影响仲裁结果
            rev, _, _, _ = run(list(reversed(specs)))
            self.assertEqual(mine, rev[0], (my_kind, specs))

    @PBT
    @given(start=st.integers(0, 5000), real=st.integers(0, 5000))
    def test_lstart_mismatch_kills_reused_pid(self, start, real):
        rec = {'pid': 4242, 'start_epoch': start, 'kind': 'dev', 'port': 1, 'uuid': 'x'}
        with mock.patch.object(app_mac, '_proc_start_epoch', lambda p: real), \
                mock.patch.object(app_mac, '_pid_alive', lambda p: True):
            alive = app_mac._instance_alive(rec)
        self.assertEqual(alive, abs(start - real) <= 1)


class WatchAndQuickGeometryPropertyTest(unittest.TestCase):
    """M-010 / M-018 / M-004 / M-031。"""

    @PBT
    @given(seg=st.sampled_from(['Library', 'node_modules', '.git', '__pycache__',
                                'gpucache', 'steamapps', 'locales', 'crashpad']),
           prefix=st.sampled_from(['/Users/alice/Documents', '/Users/alice/Desktop', '/Volumes/X']))
    def test_watch_skip_macos_filters_noise(self, seg, prefix):
        self.assertTrue(brain._watch_skip_macos(f'{prefix}/{seg}/a.txt'))
        self.assertTrue(brain._watch_skip_macos(f'{prefix}/.hidden/a.txt'))
        self.assertTrue(brain._watch_skip_macos(f'{prefix}/App.app/Contents/Info.plist'))
        self.assertTrue(brain._watch_skip_macos(''))
        self.assertFalse(brain._watch_skip_macos(f'{prefix}/report-2026.txt'))

    @PBT
    @given(pend=st.integers(0, 5000), done=st.integers(0, 5000),
           base=st.sampled_from(['idle', 'done', '', 'busy', 'error', 'paused']))
    def test_body_progress_and_status_state_promotion(self, pend, done, base):
        old_body = dict(brain._BODYSTAT)
        old_prog = dict(brain.PROG)
        try:
            brain._BODYSTAT.clear()
            brain._BODYSTAT.update(pending=pend, done=done, dropped=0)
            bp = brain.body_progress()
            if pend == 0 and done == 0:
                self.assertIsNone(bp)
            else:
                self.assertEqual(bp['total'], pend + done)
                self.assertEqual(bp['active'], pend > 0)
                self.assertLessEqual(0, bp['pct'])
                self.assertGreaterEqual(100, bp['pct'])
                if pend == 0:
                    self.assertEqual(bp['pct'], 100)
            brain.PROG.clear()
            brain.PROG.update(state=base, pct=12, phase='scan', err='', msg='', k='', a={})
            with mock.patch.object(brain, 'idx_pending_count', lambda: 0):
                stt = brain.idx_status()
            if bp and bp['active'] and base in ('idle', 'done', ''):
                self.assertEqual(stt['state'], 'busy')
                self.assertEqual(stt['phase'], 'body')
                self.assertEqual(stt['pct'], bp['pct'])
            else:
                self.assertEqual(stt['state'], base or 'idle')
        finally:
            brain._BODYSTAT.clear()
            brain._BODYSTAT.update(old_body)
            brain.PROG.clear()
            brain.PROG.update(old_prog)

    @PBT
    @given(size=st.integers(2, 8),
           alphas=st.lists(st.integers(0, 255), min_size=64, max_size=64))
    def test_img_alpha_ratio_matches_pixels(self, size, alphas):
        need = size * size
        alphas = alphas[:need]
        pixels = bytearray()
        for i in range(need):
            pixels += bytes((10, 20, 30, alphas[i]))

        class FakeRep:
            def bitmapData(self):
                return pixels

        class FakeAlloc:
            def initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(self, *a):
                return FakeRep()

        class FakeRepCls:
            @staticmethod
            def alloc():
                return FakeAlloc()

        class FakeCtx:
            @staticmethod
            def graphicsContextWithBitmapImageRep_(rep):
                return object()

            @staticmethod
            def saveGraphicsState():
                return None

            @staticmethod
            def restoreGraphicsState():
                return None

            @staticmethod
            def setCurrentContext_(ctx):
                return None
            pass

        def fake_make_rect(x, y, w, h):
            return (x, y, w, h)

        fake_appkit = types.ModuleType('AppKit')
        fake_appkit.NSBitmapImageRep = FakeRepCls
        fake_appkit.NSGraphicsContext = FakeCtx
        fake_appkit.NSDeviceRGBColorSpace = 'rgb'
        fake_appkit.NSMakeRect = fake_make_rect
        fake_foundation = types.ModuleType('Foundation')
        fake_foundation.NSMakeRect = fake_make_rect
        fake_img = types.SimpleNamespace(setSize_=lambda *a: None, drawInRect_=lambda *a: None)
        with mock.patch.dict(sys.modules, {'AppKit': fake_appkit, 'Foundation': fake_foundation}):
            got = app_mac._img_alpha_ratio(fake_img, size=size)
        expected = round(sum(1 for a in alphas if a > 8) / float(need), 3)
        self.assertEqual(got, expected)

    @PBT
    @given(ox=st.floats(-2000, 1000), oy=st.floats(-1000, 1000),
           sw=st.integers(400, 2400), sh=st.integers(300, 1600),
           wf=st.floats(0.1, 0.9), hf=st.floats(0.1, 0.9),
           px=st.floats(-3000, 4000), py=st.floats(-3000, 4000),
           use_pos=st.booleans())
    def test_quick_ns_rect_keeps_window_inside_visible_frame(self, ox, oy, sw, sh,
                                                              wf, hf, px, py, use_pos):
        w, h = int(sw * wf), int(sh * hf)
        frame = types.SimpleNamespace(
            origin=types.SimpleNamespace(x=ox, y=oy),
            size=types.SimpleNamespace(width=sw, height=sh))

        class FakeScreen:
            @staticmethod
            def visibleFrame():
                return frame

        class FakeNSScreen:
            @staticmethod
            def mainScreen():
                return FakeScreen()

        fake_appkit = types.ModuleType('AppKit')
        fake_appkit.NSScreen = FakeNSScreen
        fake_foundation = types.ModuleType('Foundation')
        fake_foundation.NSMakeRect = lambda x, y, ww, hh: (x, y, ww, hh)
        pos = (px, py) if use_pos else None
        with mock.patch.dict(sys.modules, {'AppKit': fake_appkit, 'Foundation': fake_foundation}):
            x, y, rw, rh = app_mac._quick_ns_rect(w, h, pos=pos)
        self.assertEqual((rw, rh), (w, h))
        if use_pos:
            self.assertGreaterEqual(x, ox - 1e-6)
            self.assertLessEqual(x, ox + sw - w + 1e-6)
            self.assertGreaterEqual(y, oy - 1e-6)
            self.assertLessEqual(y, oy + sh - h + 1e-6)
        else:
            exp_x = ox + (sw - w) / 2.0
            exp_y = oy + sh - 140 - h
            exp_x = max(ox, min(exp_x, ox + sw - w))
            exp_y = max(oy, min(exp_y, oy + sh - h))
            self.assertAlmostEqual(x, exp_x, places=6)
            self.assertAlmostEqual(y, exp_y, places=6)
        self.assertGreaterEqual(x, ox - 1e-6)
        self.assertLessEqual(x + rw, ox + sw + 1e-6)
        self.assertGreaterEqual(y, oy - 1e-6)
        self.assertLessEqual(y + rh, oy + sh + 1e-6)


class ExtractionAndRetryPropertyTest(unittest.TestCase):
    """M-037 (归档/RTF/CSV 抽取)、M-039 (一次性重排旧失败)、M-038 静态不退化。"""

    @PBT
    @given(text=st.text(alphabet='abcXYZ012汉字测试\n\r\t', min_size=1, max_size=30),
           ext=st.sampled_from(['.txt', '.md', '.TXT', '.MD']))
    def test_text_extraction_clean_and_case_insensitive_extension(self, text, ext):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / ('sample' + ext)
            p.write_text(text, encoding='utf-8')
            got, why = brain.extract_text_safe(p)
        self.assertIsNone(why)
        first = text.strip().splitlines()[0].strip() if text.strip() else ''
        if first:
            self.assertIn(first, got or '')

    @PBT
    @given(tokens=st.lists(ASCII_WORD, min_size=1, max_size=3))
    def test_rtf_uppercase_extension_goes_through_in_process_rtf_parser(self, tokens):
        body = ' '.join(tokens)
        raw = ('{\\rtf1\\ansi ' + body + '}').encode('utf-8')
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'SAMPLE.RTF'
            p.write_bytes(raw)
            text, why = brain.extract_text_safe(p)
        self.assertIsNone(why)
        self.assertIn(body, text or '')
        self.assertNotIn('.rtf', brain.OLE_EXTS)

    @PBT
    @given(bad_rows=st.integers(0, 4), good_rows=st.integers(0, 4),
           other_rows=st.integers(0, 4), repeat=st.booleans())
    def test_retry_stale_mac_failures_only_once_and_exact_reasons(self, bad_rows, good_rows,
                                                                    other_rows, repeat):
        con = sqlite3.connect(':memory:')
        con.execute('CREATE TABLE kv(key TEXT PRIMARY KEY, val TEXT)')
        con.execute('CREATE TABLE meta(path TEXT PRIMARY KEY, reason TEXT)')
        reasons = (['解析失败'] * bad_rows
                   + ['这种旧格式暂不支持直接读取（macOS 可用 Office/WPS 另存为新格式）'] * good_rows
                   + ['无文本', '空文件', '临时文件', '权限不足'][:other_rows])
        for i, r in enumerate(reasons):
            con.execute('INSERT INTO meta(path,reason) VALUES(?,?)', (f'f{i}', r))
        con.commit()

        with mock.patch.object(sys, 'platform', 'darwin'), \
                mock.patch.object(brain, 'init_db', lambda: con):
            n1 = brain._retry_stale_mac_failures()
            if repeat:
                con.execute("INSERT INTO meta(path,reason) VALUES('late','解析失败')")
                con.commit()
            n2 = brain._retry_stale_mac_failures()
        remaining = [r[0] for r in con.execute('SELECT reason FROM meta')]
        con.close()
        self.assertEqual(n1, bad_rows + good_rows)
        self.assertEqual(n2, 0)
        if not repeat:
            self.assertTrue(all(not (r == '解析失败' or r.startswith('这种旧格式')) for r in remaining))
        else:
            self.assertEqual(remaining.count('解析失败'), 1)  # 第二次调用只认 kv 标记，不再动新记录
            self.assertEqual(len(remaining), other_rows + 1)

    def test_serve_mode_is_static_headless_contract(self):
        sig = inspect.signature(app_mac._start_backend)
        self.assertIs(sig.parameters['headless'].default, False)
        src = inspect.getsource(app_mac._start_backend)
        self.assertIn('if not headless:', src)
        main_src = (ROOT / 'app_mac.py').read_text(encoding='utf-8')
        self.assertIn('_start_backend(port, headless=args.serve)', main_src)

    @PBT
    @given(mode=st.sampled_from(['marker', 'empty', 'small', 'large']))
    def test_delayed_tcc_rescan_gates(self, mode):
        # 把 sleep 打成空操作，验证各分支：已做过 / 无权限 / 小库重扫 / 大库只标记
        calls = []
        fake_settings = {'mac_tcc_rescan': 1} if mode == 'marker' else {}
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            if mode != 'empty':
                (home / 'Desktop').mkdir()
                (home / 'Desktop' / 'a.txt').write_text('x', encoding='utf-8')
            with mock.patch.object(app_mac.Path, 'home', lambda: home), \
                    mock.patch.object(app_mac.time, 'sleep', lambda s: None), \
                    mock.patch.object(brain, '_settings_read', lambda: fake_settings), \
                    mock.patch.object(brain, '_settings_mark', lambda k, v: fake_settings.__setitem__(k, v)), \
                    mock.patch.object(brain, '_count_files',
                                      lambda con=None: 7 if mode == 'small' else 200), \
                    mock.patch.object(brain, '_log_file', lambda *a, **k: None), \
                    mock.patch.dict(brain.FIRST_RUN, {'state': 'idle'}), \
                    mock.patch.object(brain, 'first_run_auto', lambda: calls.append('scan')):
                app_mac._delayed_tcc_rescan()
            if mode == 'marker':
                self.assertEqual(calls, [])
                self.assertEqual(fake_settings, {'mac_tcc_rescan': 1})
            elif mode == 'empty':
                self.assertEqual(calls, [])
                self.assertNotIn('mac_tcc_rescan', fake_settings)
            elif mode == 'small':
                self.assertEqual(calls, ['scan'])
                self.assertEqual(fake_settings.get('mac_tcc_rescan'), 1)
                self.assertEqual(fake_settings.get('firstrun_done'), 'empty')
            else:
                self.assertEqual(calls, [])
                self.assertEqual(fake_settings.get('mac_tcc_rescan'), 1)

class TranslatorAndTtsPropertyTest(unittest.TestCase):
    """M-006 / M-025 / M-027（翻译检测、回显、音色挑选）。"""

    @PBT
    @given(latin=st.text(alphabet='abcdefghij ', min_size=3, max_size=30),
           cjk=st.sampled_from(['', '中', '汉']))
    def test_latin_dominant_text_never_misdetected_as_chinese(self, latin, cjk):
        s = latin + cjk
        letters = len([c for c in s if 'a' <= c <= 'z'])
        if letters >= 2 * len([c for c in s if '\u4e00' <= c <= '\u9fff']):
            self.assertNotEqual(translator.detect_lang(s), 'zh-CN')

    @PBT
    @given(text=CJK)
    def test_cjk_only_text_is_chinese(self, text):
        self.assertEqual(translator.detect_lang(text), 'zh-CN')
        self.assertTrue(translator.is_chinese(text))

    @PBT
    @given(text=st.text(alphabet='abc汉字 123.,!?', min_size=1, max_size=20),
           ws=st.sampled_from([' ', '\n', '\t', '  ']),
           case=st.booleans())
    def test_echo_detection_is_whitespace_punctuation_and_case_insensitive(self, text, ws, case):
        if not text.strip():
            return
        variant = ws + (text.upper() if case else text.lower()) + ws + '。'
        self.assertEqual(translator._skeleton(text), translator._skeleton(variant))
        if translator._skeleton(text):
            self.assertTrue(translator.looks_echo(text, variant))
        else:
            self.assertFalse(translator.looks_echo(text, variant))
        self.assertFalse(translator.looks_echo(text, text + 'x'))

    @PBT
    @given(src=st.sampled_from(list(translator.UI_LANG_CODE.values()) + ['de', 'ja', 'fr', 'ru', 'auto']),
           ui=st.sampled_from(list(translator.UI_LANG_CODE.values())))
    def test_auto_target_always_differs_from_supported_source(self, src, ui):
        tgt = translator.auto_target(src, ui=ui)
        self.assertIn(tgt, translator.UI_LANG_CODE.values())
        if src != 'auto':
            self.assertNotEqual(tgt, src)
        self.assertTrue(translator.AUTO_LABELS.get(ui))

    @PBT
    @given(raw=st.lists(st.one_of(
        st.sampled_from(translator.ENGINE_IDS + list(translator.BYOK_IDS)),
        st.text(alphabet='ABC_-xyz', max_size=8), st.none()), max_size=10))
    def test_normalize_engines_is_unique_subset_and_nonempty(self, raw):
        got = translator.normalize_engines(raw)
        self.assertTrue(got)
        self.assertEqual(len(got), len(set(got)))
        valid = set(translator.ENGINE_IDS) | set(translator.BYOK_IDS)
        self.assertTrue(set(got) <= valid)
        valid_src = [x.strip().lower() for x in raw
                     if isinstance(x, str) and x.strip().lower() in valid]
        dedup = []
        for x in valid_src:
            if x not in dedup:
                dedup.append(x)
        self.assertEqual(got, dedup or translator.DEFAULT_ENGINES)

    @PBT
    @given(head=st.text(alphabet='abc', min_size=3, max_size=3),
           middle=st.text(alphabet='xyzXYZ', min_size=1, max_size=20),
           tail=st.text(alphabet='012', min_size=4, max_size=4))
    def test_mask_secret_never_leaks_middle(self, head, middle, tail):
        s = head + middle + tail
        got = translator.mask_secret(s, keep=4)
        self.assertEqual(got, s[:3] + '…' + s[-4:])
        self.assertNotIn(middle, got)
        # 短值全遮
        for short in ('', 'a', 'ab', 'a' * 6):
            m = translator.mask_secret(short, keep=4)
            if not short.strip():
                self.assertEqual(m, '')
            else:
                self.assertEqual(m, '•' * len(short.strip()))

    @PBT
    @given(voices=st.lists(st.tuples(
        st.sampled_from(['Tingting', 'Samantha', 'Alex', 'Bad News', 'Whisper', 'Other']),
        st.sampled_from(['zh_CN', 'en_US', 'ja_JP', 'fr_FR'])), min_size=0, max_size=8),
        lang=st.sampled_from(['zh-CN', 'en', 'ja', 'fr', 'de', 'auto', '']))
    def test_mac_voice_selection_never_picks_junk(self, voices, lang):
        old = tts._MAC_VOICES
        try:
            tts._MAC_VOICES = list(voices)
            got = tts._mac_pick_voice(lang)
            self.assertNotIn(got, tts._MAC_JUNK)
            if got:
                names = {n for n, _ in voices}
                self.assertIn(got, names)
            if not any(n not in tts._MAC_JUNK for n, _ in voices):
                self.assertEqual(got, '')
        finally:
            tts._MAC_VOICES = old


class ClipboardAndUiPropertyTest(unittest.TestCase):
    """M-015 / M-028（剪贴板历史与多语言格式）、M-034（命令落地）。"""

    @PBT
    @given(ptypes=st.lists(st.sampled_from(['public.utf8-plain-text', 'public.png',
                                           *clipboard_mgr._MAC_NO_REC]), max_size=5))
    def test_mac_pasteboard_skip_only_sensitive_types(self, ptypes):
        pb = types.SimpleNamespace(types=lambda: list(ptypes))
        self.assertEqual(clipboard_mgr._mac_skip(pb),
                         any(t in clipboard_mgr._MAC_NO_REC for t in ptypes))
        bad = types.SimpleNamespace(types=lambda: (_ for _ in ()).throw(RuntimeError('x')))
        self.assertFalse(clipboard_mgr._mac_skip(bad))

    @PBT
    @given(w=st.integers(1, 8000), h=st.integers(1, 8000),
           lang=st.sampled_from(['zh-CN', 'en', 'es', 'pt', 'hi', 'zh']))
    def test_clipboard_image_preview_is_localized_and_keeps_size(self, w, h, lang):
        preview = f'图片 {w}x{h}'
        got = clipboard_mgr.format_preview('image', preview, '', lang=lang)
        L = clipboard_mgr._CLIP_L[clipboard_mgr._clip_lang(lang)]
        self.assertEqual(got, f"{L['img']} [{w}×{h}]")

    @PBT
    @given(text=st.text(min_size=0, max_size=200),
           lang=st.sampled_from(['zh-CN', 'en', 'es', 'pt', 'hi']))
    def test_clipboard_text_detail_count(self, text, lang):
        got = clipboard_mgr.format_detail('text', text, '', lang=lang)
        L = clipboard_mgr._CLIP_L[clipboard_mgr._clip_lang(lang)]
        self.assertEqual(got, L['chars'].replace('{n}', str(len(text))))

    def test_clipboard_dedupe_and_prune_keep_pinned(self):
        old_db = clipboard_mgr._DB_PATH
        old_hash = clipboard_mgr._LAST_HASH
        try:
            with tempfile.TemporaryDirectory() as td:
                clipboard_mgr.set_db_path(str(Path(td) / 'clip.db'))
                clipboard_mgr.init_db()
                clipboard_mgr._LAST_HASH = None
                with mock.patch.object(clipboard_mgr, '_cm', lambda *a: None):
                    for i in range(5):
                        clipboard_mgr.record_clip('text', f'c{i}', f'p{i}', '1 字符', f'h{i}')
                    con = clipboard_mgr.get_con()
                    self.assertEqual(con.execute('SELECT count(*) FROM clipboard_history').fetchone()[0], 5)
                    # 重复内容只更新时间，不新增行
                    clipboard_mgr.record_clip('text', 'c0', 'p0', '1 字符', 'h0')
                    self.assertEqual(con.execute('SELECT count(*) FROM clipboard_history').fetchone()[0], 5)
                    # 置顶最老的一条，prune 到 2 条未置顶：置顶项保留
                    con.execute("UPDATE clipboard_history SET pinned=1 WHERE hash='h0'")
                    con.commit()
                    clipboard_mgr._prune_history(con, keep=2)
                    left = {r['hash']: r['pinned'] for r in con.execute('SELECT hash,pinned FROM clipboard_history')}
                    con.close()
                self.assertIn('h0', left)
                self.assertEqual(left['h0'], 1)
                self.assertLessEqual(len([v for v in left.values() if not v]), 2)
        finally:
            clipboard_mgr._DB_PATH = old_db
            clipboard_mgr._LAST_HASH = old_hash

    @PBT
    @given(kind=st.text(alphabet='abcxyz_-', max_size=12))
    def test_mac_sys_cmd_never_returns_windows_commands(self, kind):
        plan = brain._mac_sys_cmd(kind, hosts='/no/such/hosts')
        if kind in ('shutdown', 'reboot', 'uninstall', 'connections'):
            self.assertIsInstance(plan, list)
            joined = ' '.join(plan).lower()
            for bad in ('shutdown /s', 'ms-settings', 'ncpa.cpl', 'notepad', 'powershell'):
                self.assertNotIn(bad, joined)
        elif kind == 'hosts':
            self.assertIsNone(plan)  # 路径不存在
        else:
            self.assertIsNone(plan)

    @PBT
    @given(hosts=st.text(alphabet='abc XYZ$`"\'\\;汉字', min_size=1, max_size=20))
    def test_mac_hosts_command_quotes_path(self, hosts):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / 'dir with space'
            d.mkdir()
            p = d / (hosts.replace('/', '_').replace('\x00', '_')[:30] + '.hosts')
            try:
                p.write_text('127.0.0.1 localhost', encoding='utf-8')
            except OSError:
                return
            plan = brain._mac_sys_cmd('hosts', hosts=str(p))
            self.assertIsNotNone(plan)
            self.assertEqual(plan[0], '__term_script__')
            cmd = plan[1]
            self.assertTrue(cmd.startswith('sudo /usr/bin/'))
            self.assertIn(shlex.quote(str(p)), cmd)

    @PBT
    @given(kind=st.sampled_from(['cmd', 'psh', 'cmda', 'psha']))
    def test_mac_shell_open_only_allows_cmd(self, kind):
        if kind == 'cmd':
            return
        with mock.patch.object(brain, '_cmd_dir', lambda d: d or '/tmp'):
            res = brain._mac_shell_open(kind, '/tmp')
        self.assertFalse(res['ok'])
        self.assertEqual(res['err'], 'kind')


class MenuLocalizationPropertyTest(unittest.TestCase):
    """M-015：菜单树递归本地化，幂等、不碰未知项。"""

    @PBT
    @given(actions=st.lists(st.sampled_from(list(app_mac._menu_action_text()) + ['', 'custom:']),
                            max_size=6),
           nested=st.booleans())
    def test_menu_tree_localizes_known_actions_idempotently(self, actions, nested):
        class Item:
            def __init__(self, action, title='English', sub=None):
                self._action = action
                self._title = title
                self._sub = sub
                self.set_calls = []

            def action(self):
                return self._action

            def title(self):
                return self._title

            def setTitle_(self, t):
                self.set_calls.append(t)
                self._title = t

            def submenu(self):
                return self._sub

        class Menu:
            def __init__(self, items):
                self.items = items

            def numberOfItems(self):
                return len(self.items)

            def itemAtIndex_(self, i):
                return self.items[i]

        leaf = [Item(a, a or 'English') for a in (actions if not nested else [])]
        if nested:
            sub = Menu(leaf)
            items = [Item(actions[0] if actions else '', 'Sub', sub=sub)]
        else:
            items = leaf
        initial = {id(it): it.title() for it in items}
        menu = Menu(items)
        changed = app_mac._localize_menu_tree(menu)
        after = changed
        self.assertGreaterEqual(after, 0)
        # 第二次必须 0 改动（幂等）
        self.assertEqual(app_mac._localize_menu_tree(menu), 0)

        def all_items(itms):
            for it in itms:
                yield it
                if it._sub is not None:
                    yield from all_items(it._sub.items)

        for it in all_items(items):
            act = str(it.action() or '')
            if act in app_mac._menu_action_text():
                self.assertEqual(it.title(), app_mac._menu_action_text()[act])
            elif it._sub is not None and act not in ('submenuAction:',):
                self.assertEqual(it.title(), initial.get(id(it), it.title()))
            elif act not in ('submenuAction:',):
                self.assertEqual(it.title(), act or 'English')


class MacPathsAndConfigPropertyTest(unittest.TestCase):
    """M-024 / M-034：配置路径/平台分支的可迁移性。"""

    def test_mac_ai_client_paths_have_no_windows_placeholders(self):
        src = (ROOT / 'brain.py').read_text(encoding='utf-8')
        if sys.platform == 'darwin':
            self.assertTrue(brain.AI_CLIENT_FILES['claude_desktop'].startswith(
                '~/Library/Application Support/Claude/'))
            for k, v in brain.AI_CLIENT_FILES.items():
                self.assertNotIn('%APPDATA%', v, k)
        else:
            # Windows 上不能真跑 darwin 分支：静态断言源码里的 mac 分支确实覆盖为 Library 路径
            needle = "AI_CLIENT_FILES['claude_desktop'] = (\n        '~/Library/Application Support/Claude/claude_desktop_config.json')"
            self.assertIn(needle, src)

    def test_mac_asset_url_only_allows_https(self):
        # 同一安全性质在 mac 下同样成立（详见 core 的属性测试）
        self.assertEqual(brain._safe_asset_url('http://github.com/x'), '')
        self.assertEqual(brain._safe_asset_url('file:///etc/passwd'), '')


if __name__ == '__main__':
    unittest.main()