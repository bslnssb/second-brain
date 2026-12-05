# -*- coding: utf-8 -*-
"""第 456 项：截图动作快捷键 —— 只保留屏幕截图。

真注册（RegisterHotKey）要桌面会话，这里只钉纯逻辑；冲突回滚由 app_window 承担。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import hotkey


class TestActionSpecs(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(
            {'snip': 'chord:Ctrl+Alt+Z'},
            hotkey.normalize_actions({'snip': 'ctrl+alt+z'}),
        )

    def test_obsolete_actions_dropped(self):
        self.assertEqual(
            {'snip': 'chord:Ctrl+Alt+Z'},
            hotkey.normalize_actions({
                'snip': 'chord:Ctrl+Alt+Z',
                'snip_ocr': 'chord:Ctrl+Alt+X',
                'snip_tr': 'chord:Ctrl+Alt+C',
            }),
        )

    def test_unknown_action_ignored(self):
        self.assertEqual({}, hotkey.normalize_actions({'nope': 'chord:Ctrl+Alt+X'}))

    def test_empty_means_unset(self):
        self.assertEqual({}, hotkey.normalize_actions({'snip': ''}))
        self.assertEqual({}, hotkey.normalize_actions({}))

    def test_reject_bad(self):
        for raw in ([], 'chord:Ctrl+Alt+M',
                    {'snip': 'chord:A'}, {'snip': 'chord:Alt+Tab'},
                    {'snip': 'chord:Ctrl+Alt+Delete'}):
            with self.assertRaises(ValueError, msg=repr(raw)):
                hotkey.normalize_actions(raw)

    def test_reject_names_action(self):
        with self.assertRaises(ValueError) as cm:
            hotkey.normalize_actions({'snip': 'chord:A'})
        self.assertTrue(str(cm.exception).startswith('snip:'))

    def test_hotkey_ids_distinct(self):
        ids = list(hotkey.HOTKEY_ID_ACTIONS.values())
        self.assertEqual(1, len(ids))
        self.assertNotIn(hotkey.HOTKEY_ID, ids)

    def test_start_chord_callable(self):
        self.assertTrue(callable(hotkey.start_chord))


if __name__ == '__main__':
    unittest.main()
