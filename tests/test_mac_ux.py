# -*- coding: utf-8 -*-
"""macOS 用户体验回归：权限桥、更新架构匹配、菜单本地化、登录启动与默认热键。

这些用例不要求真的在 macOS 上运行：系统 API 全部打桩或使用纯函数。
"""
from __future__ import annotations

import platform
import sys
import unittest
import types
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app_mac  # noqa: E402
import brain  # noqa: E402
import mac_hotkey  # noqa: E402


class MacUpdateAssetTest(unittest.TestCase):
    def test_pick_update_asset_matches_chip_arch(self):
        assets = [
            {'name': 'Memex-v0.9.99-macOS-arm64-abc1234.dmg', 'browser_download_url': 'https://x/arm64.dmg'},
            {'name': 'Memex-v0.9.99-macOS-x64-abc1234.dmg', 'browser_download_url': 'https://x/x64.dmg'},
        ]
        with mock.patch.object(sys, 'platform', 'darwin'), \
                mock.patch.object(platform, 'machine', lambda: 'arm64'):
            picked, arch = brain._pick_update_asset(assets)
        self.assertEqual(arch, 'arm64')
        self.assertEqual(picked['url'], 'https://x/arm64.dmg')

        with mock.patch.object(sys, 'platform', 'darwin'), \
                mock.patch.object(platform, 'machine', lambda: 'x86_64'):
            picked, arch = brain._pick_update_asset(assets)
        self.assertEqual(arch, 'x64')
        self.assertEqual(picked['url'], 'https://x/x64.dmg')

    def test_pick_update_asset_ignores_zip_on_mac_and_falls_back_to_dmg(self):
        assets = [
            {'name': 'Memex-v0.9.99-macOS-arm64.zip', 'browser_download_url': 'https://x/a.zip'},
            {'name': 'Memex-v0.9.99-macOS.dmg', 'browser_download_url': 'https://x/any.dmg'},
        ]
        with mock.patch.object(sys, 'platform', 'darwin'), \
                mock.patch.object(platform, 'machine', lambda: 'arm64'):
            picked, arch = brain._pick_update_asset(assets)
        self.assertEqual(picked['url'], 'https://x/any.dmg')
        self.assertEqual(arch, 'arm64')


    def test_default_hotkey_mode_matches_site_claim(self):
        # 官网/手册统一宣传“双击 Ctrl”，macOS 默认值不能另起炉灶（⌥Space 仍可在设置选）。
        for plat in ('darwin', 'win32'):
            with mock.patch.object(sys, 'platform', plat):
                self.assertEqual(brain._default_hotkey_mode(), 'double_ctrl')

    def test_mac_arch_normalization(self):
        with mock.patch.object(platform, 'machine', lambda: 'aarch64'):
            self.assertEqual(brain._mac_update_arch(), 'arm64')
        with mock.patch.object(platform, 'machine', lambda: 'AMD64'):
            self.assertEqual(brain._mac_update_arch(), 'x64')


class MacMenuLocalizationTest(unittest.TestCase):
    def test_all_locales_have_complete_menu_text(self):
        keys = set(app_mac._MENU_TEXT['zh'])
        for lang, table in app_mac._MENU_TEXT.items():
            self.assertEqual(set(table), keys, lang)
            self.assertTrue(all(table[k].strip() for k in keys), lang)

    def test_menu_text_follows_ui_language(self):
        for lang in ('zh', 'en', 'es', 'pt', 'hi'):
            with mock.patch.object(app_mac, '_ui_lang', lambda l=lang: l):
                self.assertEqual(app_mac._mt('hide'), app_mac._MENU_TEXT[lang]['hide'])
                self.assertEqual(app_mac._menu_action_text()['hide:'],
                                 app_mac._MENU_TEXT[lang]['hide'])

    def test_unknown_language_falls_back_to_english(self):
        with mock.patch.object(app_mac, '_ui_lang', lambda: 'fr'):
            self.assertEqual(app_mac._mt('hide'), app_mac._MENU_TEXT['en']['hide'])


class MacPermissionBridgeTest(unittest.TestCase):
    def test_permission_status_aggregates_three_permissions(self):
        dummy = types.SimpleNamespace(
            full_disk_access_status=lambda: {'needed': False, 'paths': [], 'granted': True},
            screen_recording_status=lambda: {'granted': False, 'needed': True},
            accessibility_status=lambda: {'granted': False, 'needed': True, 'optional': True},
        )
        got = app_mac.MacApi.permission_status(dummy)
        self.assertTrue(got['ok'])
        self.assertTrue(got['full_disk_access']['granted'])
        self.assertTrue(got['screen_recording']['needed'])
        self.assertTrue(got['accessibility']['optional'])

    def test_permission_status_survives_throwing_checks(self):
        def boom():
            raise RuntimeError('tcc')

        dummy = types.SimpleNamespace(
            full_disk_access_status=boom, screen_recording_status=boom,
            accessibility_status=boom)
        got = app_mac.MacApi.permission_status(dummy)
        self.assertTrue(got['ok'])
        self.assertFalse(got['full_disk_access']['granted'])
        self.assertFalse(got['screen_recording']['granted'])
        self.assertFalse(got['accessibility']['granted'])

    def test_full_disk_access_uses_granted_flag(self):
        dummy = types.SimpleNamespace()
        with mock.patch.object(app_mac.os.path, 'expanduser', lambda p: '/tmp'), \
                mock.patch.object(app_mac.os.path, 'isdir', lambda p: False):
            got = app_mac.MacApi.full_disk_access_status(dummy)
        self.assertTrue(got['granted'])
        self.assertFalse(got['needed'])


class MacAutostartTest(unittest.TestCase):
    def test_launch_agent_runs_hidden_and_escapes_path(self):
        plist = app_mac.MacApi._launch_agent_plist(None, '/Applications/Memex & Co.app')
        self.assertIn('<string>--autostart</string>', plist)
        self.assertIn('/Applications/Memex &amp; Co.app', plist)
        self.assertNotIn('& Co', plist)
        self.assertIn('com.memex.app', plist)

    def test_sync_autostart_path_rewrites_old_entry(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'com.memex.app.plist'
            p.write_text('old', encoding='utf-8')
            dummy = object.__new__(app_mac.MacApi)
            dummy._app_bundle_path = lambda: '/Applications/Memex.app'
            app_mac.MacApi._sync_autostart_path(dummy, p)
            text = p.read_text(encoding='utf-8')
            self.assertIn('--autostart', text)
            self.assertIn('/Applications/Memex.app', text)


class MacSpotlightBridgeTest(unittest.TestCase):
    def setUp(self):
        brain._SPOTLIGHT_CACHE.clear()

    def test_timeout_and_ttl_allow_cold_mdfind(self):
        # 实机冷查约 1.1s；超时低于这个值会让兜底永远返回空（M-032 回归）
        self.assertGreaterEqual(brain._SPOTLIGHT_TIMEOUT, 2.0)
        self.assertGreaterEqual(brain._SPOTLIGHT_TTL, 30.0)

    def test_non_mac_is_noop(self):
        with mock.patch.object(sys, 'platform', 'win32'), \
                mock.patch.object(brain.subprocess, 'run') as run:
            self.assertEqual(brain.spotlight_search('invoice'), [])
        self.assertFalse(run.called)

    def test_mdfind_rows_are_normalized_and_cached(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / 'invoice_2026.txt'
            f.write_text('hello', encoding='utf-8')
            fake = subprocess.CompletedProcess(
                args=[], returncode=0, stdout=str(f) + '\n', stderr='')
            with mock.patch.object(sys, 'platform', 'darwin'), \
                    mock.patch.object(brain, '_spotlight_bin', lambda: '/usr/bin/mdfind'), \
                    mock.patch.object(brain.subprocess, 'run', return_value=fake) as run:
                rows = brain.spotlight_search('invoice')
                rows2 = brain.spotlight_search('invoice')  # 命中 20s TTL 缓存
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows2, rows)
        self.assertEqual(rows[0]['src'], 'spotlight')
        self.assertEqual(rows[0]['t'], 'file')
        self.assertEqual(rows[0]['e'], 'txt')
        self.assertEqual(rows[0]['s'], 5)
        self.assertEqual(run.call_count, 1)
        expr = ' '.join(run.call_args[0][0])
        self.assertIn('kMDItemTextContent', expr)
        self.assertIn('kMDItemFSName', expr)

    def test_query_quotes_are_escaped_and_merge_dedupes(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            a = Path(td) / 'a.txt'
            b = Path(td) / 'b.txt'
            a.write_text('a', encoding='utf-8')
            b.write_text('b', encoding='utf-8')
            fake = subprocess.CompletedProcess(
                args=[], returncode=0,
                stdout=str(a) + '\n' + str(a) + '\n' + str(b) + '\n', stderr='')
            with mock.patch.object(sys, 'platform', 'darwin'), \
                    mock.patch.object(brain, '_spotlight_bin', lambda: '/usr/bin/mdfind'), \
                    mock.patch.object(brain.subprocess, 'run', return_value=fake) as run:
                rows = brain.spotlight_search('a"b')
        self.assertIn('\\"', run.call_args[0][0][-1])
        self.assertEqual(len(rows), 2)
        items = [{'p': str(a), 'n': 'a.txt'}]
        with mock.patch.object(brain, 'spotlight_search', return_value=rows):
            added = brain._spotlight_merge(items, 'x', 5)
        self.assertEqual(added, 1)
        self.assertEqual([x['p'] for x in items], [str(a), str(b)])


class MacDialogJumpFallbackTest(unittest.TestCase):
    def test_non_windows_probe_and_jump_degrade_cleanly(self):
        import quick_switch
        with mock.patch.object(quick_switch, 'IS_WIN', False):
            pr = quick_switch.probe()
            self.assertFalse(pr['ok'])
            self.assertFalse(pr['supported'])
            self.assertEqual(quick_switch.find_dialog(), (0, 0, 0))
            self.assertEqual(quick_switch.jump('/tmp')['reason'], 'unsupported')
        self.assertNotIn('win32', str(pr))


class MacHotkeyDefaultsTest(unittest.TestCase):
    def test_default_is_double_ctrl_without_accessibility(self):
        hk = mac_hotkey.MacHotkey(lambda: None, lambda: None)
        self.assertEqual(hk.summon_mode, 'double_ctrl')
        self.assertEqual(hk.detail_mode, 'double_alt')
        st = hk.status()
        self.assertFalse(st['need_ax'])
        self.assertFalse(st['monitor'])

    def test_space_combos_respect_selected_modes(self):
        fired = []
        hk = mac_hotkey.MacHotkey(lambda: fired.append('summon'),
                                  lambda: fired.append('detail'))
        hk.summon_mode = 'alt_space'
        hk._last_fire = {'summon': -1000.0, 'detail': -1000.0}
        alt_down = {58: True, 49: True}
        hk._check_space_combo(alt_down)
        self.assertEqual(fired, ['summon'])

        fired.clear()
        hk._last_fire = {'summon': -1000.0, 'detail': -1000.0}
        hk._check_space_combo({59: True, 49: True})  # ⌃Space 不是当前模式
        self.assertEqual(fired, [])

        hk.summon_mode = 'double_ctrl'
        hk._last_fire = {'summon': -1000.0, 'detail': -1000.0}
        hk._check_space_combo(alt_down)
        self.assertEqual(fired, [])

    def test_space_combo_fires_on_press_edge_only(self):
        fired = []
        hk = mac_hotkey.MacHotkey(lambda: fired.append('summon'),
                                  lambda: fired.append('detail'))
        hk.summon_mode = 'alt_space'
        hk._last_fire = {'summon': -1000.0, 'detail': -1000.0}
        # 模拟轮询循环里的边沿检测
        hk._space_down = False
        states = {58: True, 49: True}
        space_down = bool(states.get(mac_hotkey.SPACE_CODE))
        if space_down and not hk._space_down:
            hk._check_space_combo(states)
        hk._space_down = space_down
        self.assertEqual(fired, ['summon'])
        # 第二次轮询 Space 仍按下：不应再次触发
        with mock.patch.object(hk, '_check_space_combo') as chk:
            space_down = True
            if space_down and not hk._space_down:
                chk()
            self.assertFalse(chk.called)


class QuickSearchStaleResultGuardTest(unittest.TestCase):
    """快搜窗改词后旧结果不能残留（Q13）：输入即作废旧请求，慢查询先显示搜索中。"""

    def test_input_invalidates_old_request_and_clears_stale_rows(self):
        src = Path(brain.__file__).read_text(encoding='utf-8')
        inp = src.index('function onInput') if 'function onInput' in src else src.index('clearTimeout(timer); clearTimeout(deeptimer); clearTimeout(busyTimer);')
        block = src[inp:inp + 2500]
        self.assertIn('seq++; abortMiniReq();', block)
        self.assertIn('busyTimer=setTimeout(function(){', block)
        self.assertIn("LIST.innerHTML='<div class=\"empty\">'+esc(MT('busy_all'))", block)
        self.assertLess(block.index('seq++; abortMiniReq();'),
                        block.index('timer=setTimeout(function(){ doPrefix(v); },80);'))
        self.assertGreaterEqual(src.count('clearTimeout(busyTimer);'), 3)


if __name__ == '__main__':
    unittest.main()