# -*- coding: utf-8 -*-
"""第 458 项：双击 Alt 唤出详细搜索 —— 状态机与模式归一化。

真正装低级键盘钩子/抢注册依赖桌面会话，CI 跑不了；这里钉纯逻辑：
- 两次干净轻点才触发；
- 单次轻点不触发、也不吞抬起（吞抬起会让豆包等客户端以为 Alt 卡住）；
- 两次间隔超过 gap 不算双击；
- 模式和自定义组合键的归一化。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import hotkey


class TestDoubleAlt(unittest.TestCase):
    def setUp(self):
        self.hk = hotkey.GlobalHotkey(lambda: None, mode='double_alt')

    def _tap(self, t0, dur=0.1):
        """模拟一次 Alt 按下/抬起，返回抬起是否被吞（修复后恒为 False）。"""
        self.hk._double_alt_key(hotkey.VK_MENU, hotkey.WM_SYSKEYDOWN, t0)
        return self.hk._double_alt_key(hotkey.VK_MENU, hotkey.WM_SYSKEYUP, t0 + dur)

    def test_two_clean_taps_fire(self):
        self.assertFalse(self._tap(10.0))
        self.assertTrue(self.hk._q.empty())
        self.assertFalse(self._tap(10.3))
        self.assertFalse(self.hk._q.empty())

    def test_single_tap_not_fired(self):
        self.assertFalse(self._tap(20.0))
        self.assertTrue(self.hk._q.empty())

    def test_alt_plus_other_key_is_not_swallowed(self):
        self.hk._double_alt_key(hotkey.VK_MENU, hotkey.WM_SYSKEYDOWN, 30.0)
        self.hk._double_alt_key(0x09, hotkey.WM_KEYDOWN, 30.05)   # Tab
        self.hk._double_alt_key(0x09, hotkey.WM_KEYUP, 30.06)
        self.assertFalse(self.hk._double_alt_key(hotkey.VK_MENU, hotkey.WM_SYSKEYUP, 30.1))
        self.assertTrue(self.hk._q.empty())

    def test_long_hold_is_not_swallowed(self):
        self.assertFalse(self._tap(40.0, dur=0.5))
        self.assertTrue(self.hk._q.empty())

    def test_gap_too_long_does_not_fire(self):
        self.assertFalse(self._tap(50.0))
        self.assertFalse(self._tap(51.0))
        self.assertTrue(self.hk._q.empty())

    def test_cooldown_blocks_immediate_retrigger(self):
        self.assertFalse(self._tap(60.0))
        self.assertFalse(self._tap(60.3))
        self.assertFalse(self.hk._q.empty())
        self.hk._q.get()
        # 60.4 刚触发，60.8 前再双击一次仍在 0.35s 冷却里
        self.assertFalse(self._tap(60.5))
        self.assertFalse(self._tap(60.6))
        self.assertTrue(self.hk._q.empty())


class TestModes(unittest.TestCase):
    def test_presets(self):
        for m in ('double_ctrl', 'double_alt', 'alt_space', 'ctrl_space'):
            self.assertEqual(m, hotkey.normalize_mode(m))

    def test_chord_normalized(self):
        self.assertEqual('chord:Ctrl+Alt+M', hotkey.normalize_mode('chord:ctrl+alt+m'))

    def test_unknown_falls_back(self):
        self.assertEqual('double_alt', hotkey.normalize_mode('not-a-mode', 'double_alt'))
        self.assertEqual('double_alt', hotkey.normalize_mode('chord:A', 'double_alt'))


if __name__ == '__main__':
    unittest.main()
