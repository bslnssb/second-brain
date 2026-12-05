# -*- coding: utf-8 -*-
"""第 454 项：设置里自定义快捷键 —— 组合键解析/归一化/拒绝非法组合。

真正注册（RegisterHotKey）依赖桌面会话，CI/无头跑不了；这里只钉纯逻辑：
存进 settings.json 的必须是规范写法，抢系统键或单独 Shift 的组合必须在入口就被拒。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import hotkey


class TestChordParse(unittest.TestCase):
    def test_normalize_order_and_case(self):
        cases = {
            'chord:ctrl+shift+space': 'Ctrl+Shift+Space',
            'chord:ALT+CTRL+M': 'Ctrl+Alt+M',
            'chord:win+f8': 'Win+F8',
            'chord:Shift+Alt+1': 'Alt+Shift+1',
            'chord:Ctrl+;': 'Ctrl+;',
            'Ctrl+Alt+M': 'Ctrl+Alt+M',          # 不带前缀也认（旧配置/手写）
        }
        for raw, want in cases.items():
            self.assertEqual(want, hotkey.parse_chord(raw)[0], raw)

    def test_vk_values(self):
        self.assertEqual(0x4D, hotkey.parse_chord('chord:Ctrl+M')[2])
        self.assertEqual(0x20, hotkey.parse_chord('chord:Ctrl+Space')[2])
        self.assertEqual(0x77, hotkey.parse_chord('chord:Ctrl+F8')[2])

    def test_reject_bad(self):
        for raw in ('chord:', 'chord:A', 'chord:Shift+A', 'chord:Ctrl',
                    'chord:Ctrl+Alt+M+N', 'chord:Ctrl+F25', 'chord:Ctrl+Alt+Delete',
                    'chord:Alt+Tab', 'chord:Ctrl+Shift+Esc', 'chord:Alt+Space',
                    'chord:Win+L'):
            with self.assertRaises(ValueError, msg=raw):
                hotkey.parse_chord(raw)

    def test_is_chord_and_pretty(self):
        self.assertTrue(hotkey.is_chord('chord:Ctrl+K'))
        self.assertFalse(hotkey.is_chord('double_ctrl'))
        self.assertEqual('Ctrl + Alt + M', hotkey.pretty_chord('chord:Ctrl+Alt+M'))


if __name__ == '__main__':
    unittest.main()
