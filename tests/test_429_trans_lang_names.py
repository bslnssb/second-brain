# -*- coding: utf-8 -*-
"""第 429 项：翻译目标语言在中文界面要能看懂（原生名 + 中文备注），并显示当前选择。"""

import io
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    path = os.path.join(ROOT, rel)
    with io.open(path, encoding='utf-8') as f:
        return f.read()


class TestTransLangNames(unittest.TestCase):
    def test_mini_has_chinese_notes_and_current_hint(self):
        src = read('brain.py')
        for name in ('意大利语', '西班牙语', '葡萄牙语', '越南语', '阿拉伯语'):
            self.assertIn("'" + name + "'", src)
        self.assertIn('opt.textContent = TRANS_LANG_CN[opt.value] + \' \' + opt.dataset.native;', src)
        self.assertIn("note.textContent = '当前：' + (cn || native);", src)
        self.assertIn('id="tbLangNote"', src)
        # 只在中文界面加备注，别把中文塞进英/西/葡/印界面
        self.assertIn("if(UI_CODE !== 'zh-CN'){ note.style.display = 'none'; return; }", src)
        self.assertIn("if(UI_CODE === 'zh-CN' && TRANS_LANG_CN[opt.value]){", src)
        # UI 语言由后端注入，不能留占位符
        self.assertIn(".replace('__UI_CODE__', _ml)", src)

    def test_web_shared_label_helper(self):
        helper = read('web/src/lib/transLangNames.ts')
        self.assertIn("it: '意大利语'", helper)
        self.assertIn("if (!cn || getLang() !== 'zh') return native", helper)
        self.assertIn('return `${cn} ${native}`', helper)

    def test_both_target_selects_use_helper(self):
        modal = read('web/src/ui/TranslateModal.tsx')
        panels = read('web/src/ui/panels.tsx')
        self.assertIn("transLangLabel(opt.code, opt.label)", modal)
        self.assertIn("transLangLabel(opt.code, opt.label)", panels)
        self.assertIn("from '../lib/transLangNames'", modal)
        self.assertIn("from '../lib/transLangNames'", panels)


if __name__ == '__main__':
    unittest.main()
