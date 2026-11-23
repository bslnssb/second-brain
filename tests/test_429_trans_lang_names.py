# -*- coding: utf-8 -*-
"""第 429/431 项：翻译目标语言按界面语言本地化，并始终显示当前选择。"""

import io
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    path = os.path.join(ROOT, rel)
    with io.open(path, encoding='utf-8') as f:
        return f.read()


class TestTransLangNames(unittest.TestCase):
    def test_mini_localizes_all_ui_languages(self):
        src = read('brain.py')
        for name in ('意大利语', '西班牙语', '葡萄牙语', '越南语', '阿拉伯语'):
            self.assertIn("'" + name + "'", src)
        for loc in ("'Inglés'", "'Japonés'", "'Chinês (simplificado)'", "'अंग्रेज़ी'"):
            self.assertIn(loc, src)
        self.assertIn('var TRANS_LANG_NAMES = {', src)
        self.assertIn("var TRANS_CURRENT = {'zh-CN': '当前', 'en': 'Current', 'es': 'Actual', 'pt': 'Atual', 'hi': 'वर्तमान'};", src)
        self.assertIn("if(loc && loc.toLowerCase() !== opt.dataset.native.toLowerCase()){", src)
        self.assertIn("note.textContent = cur + (UI_CODE === 'zh-CN' ? '：' : ': ') + (loc || native);", src)
        # 不能只给中文界面加注；也不能留 UI 语言占位符
        self.assertNotIn("note.style.display = 'none'", src)
        self.assertIn(".replace('__UI_CODE__', _ml)", src)

    def test_web_shared_label_helper_all_languages(self):
        helper = read('web/src/lib/transLangNames.ts')
        self.assertIn("it: '意大利语'", helper)
        self.assertIn("it: 'Italian'", helper)
        self.assertIn("it: 'Italiano'", helper)
        self.assertIn("it: 'इतालवी'", helper)
        self.assertIn('const names = TRANS_LANG_NAMES[getLang()] || TRANS_LANG_NAMES.zh', helper)
        self.assertIn('loc.toLowerCase() === native.toLowerCase()', helper)
        self.assertIn('return `${loc} ${native}`', helper)

    def test_both_target_selects_use_helper(self):
        modal = read('web/src/ui/TranslateModal.tsx')
        panels = read('web/src/ui/panels.tsx')
        self.assertIn("transLangLabel(opt.code, opt.label)", modal)
        self.assertIn("transLangLabel(opt.code, opt.label)", panels)
        self.assertIn("from '../lib/transLangNames'", modal)
        self.assertIn("from '../lib/transLangNames'", panels)


if __name__ == '__main__':
    unittest.main()
