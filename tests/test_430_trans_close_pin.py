# -*- coding: utf-8 -*-
"""第 430 项：翻译面板默认点外面就收起；截图时用「固定」保持显示。"""

import io
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    path = os.path.join(ROOT, rel)
    with io.open(path, encoding='utf-8') as f:
        return f.read()


class TestTransCloseAndPin(unittest.TestCase):
    def test_pin_button_and_state(self):
        html = read('brain.py')
        self.assertIn('id="tbPinBtn"', html)
        self.assertIn('onclick="toggleTransPin(event)"', html)
        self.assertIn('__U_trans_pin_hint__', html)
        self.assertIn('var transPinned = false;', html)
        self.assertIn("b.classList.toggle('on', transPinned);", html)
        self.assertIn('setTransPin(!transPinned);', html)

    def test_blur_only_keeps_when_pinned(self):
        html = read('brain.py')
        self.assertIn("var trKeep = trOpen && transPinned;", html)
        self.assertIn('if(!trKeep) closeTransPanel();', html)
        self.assertIn('API.blurred(trKeep);', html)
        # 旧行为（翻译面板一开就永不收起）必须清掉
        self.assertNotIn('API.blurred(trOpen);', html)

    def test_click_inside_mini_outside_panel_closes(self):
        html = read('brain.py')
        self.assertIn("if(!box || box.classList.contains('hide')) return;", html)
        self.assertIn('if(box.contains(t)) return;', html)
        self.assertIn("t.closest('#btnTrans')", html)
        self.assertIn('closeTransPanel();', html)

    def test_close_resets_pin(self):
        html = read('brain.py')
        block = html[html.index('function closeTransPanel(e){'):html.index('function closeTransPanel(e){') + 600]
        self.assertIn('setTransPin(false);', block)

    def test_pin_copy_in_all_ui_languages(self):
        html = read('brain.py')
        self.assertEqual(html.count("'trans_pin':"), 5)
        self.assertEqual(html.count("'trans_pin_hint':"), 5)


if __name__ == '__main__':
    unittest.main()
