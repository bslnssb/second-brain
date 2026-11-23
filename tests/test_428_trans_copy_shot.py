# -*- coding: utf-8 -*-
"""第 428 项：快搜窗翻译结果可复制；翻译面板打开时截图/失焦不退回搜索页。"""

import io
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    path = os.path.join(ROOT, name)
    with io.open(path, encoding='utf-8') as f:
        return f.read()


class TestQuickTransCopyShot(unittest.TestCase):
    def test_translation_card_uses_robust_copy(self):
        html = read('brain.py')
        self.assertIn('data-text="\' + esc(r.text) + \'"', html)
        self.assertIn('onclick="copyTransText(this.dataset.text, event)"', html)
        # 第 428 项根因：JSON.stringify 的双引号会截断 onclick 属性
        self.assertNotIn("copyTransText(' + JSON.stringify(r.text)", html)
        self.assertIn("copyText(txt, '__U_trans_copied__')", html)
        self.assertIn('.tb-card-text{font-size:12.5px;line-height:1.4;color:rgb(var(--sb-ink));user-select:text}', html)

    def test_blur_keeps_translation_panel(self):
        html = read('brain.py')
        self.assertIn("var trOpen = !!(trBox && !trBox.classList.contains('hide'));", html)
        self.assertIn('if(!trOpen) closeTransPanel();', html)
        self.assertIn('API.blurred(trOpen);', html)
        self.assertIn('else if(!trOpen&&API&&API.hide)API.hide();', html)

    def test_host_accepts_keep_on_blur(self):
        src = read('app_window.py')
        self.assertIn('def blurred(self, keep=False):', src)
        self.assertIn('if keep:', src)
        self.assertIn('blur → 翻译面板打开，保持显示', src)


if __name__ == '__main__':
    unittest.main()
