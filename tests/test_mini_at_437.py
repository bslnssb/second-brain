"""第 437 项：快搜窗 @ 选择「文件类型 / 文件夹」。

这里只守住三件容易回退的事：
1. mini 模板里真有弹层节点和脚本入口（别被后续改版顺手删了）；
2. 五语言都有 at_ 文案，15 个类型 id 一个不缺；
3. 文件夹插入串的规则与 parse_qsyn 对得上（反斜杠结尾、含空格加引号）。
"""
import re
import unittest

import brain


class MiniAtPanelTest(unittest.TestCase):
    def test_template_has_popup_and_hooks(self):
        tpl = brain.MINI_TPL
        self.assertIn('id="atPop"', tpl)
        self.assertIn('.at-pop', tpl)
        for fn in ('atToken', 'atLoad', 'atRender', 'atPick', 'atClose', 'atUpdate', 'atKey'):
            self.assertIn('function %s(' % fn, tpl)
        # 输入与键盘都要先过弹层
        self.assertIn('atUpdate();', tpl)
        self.assertIn('if(AT.open && atKey(e)) return;', tpl)
        # 高度要算进去，否则 mini 窗口不会为弹层撑开
        self.assertRegex(tpl, r"getElementById\('atPop'\)[^\n]*acc\+=")

    def test_labels_cover_all_types_in_every_language(self):
        langs = ['zh', 'en', 'es', 'pt', 'hi']
        ids = [g['id'] for g in brain.FILE_TYPES]
        self.assertEqual(len(ids), 15)
        for lang in langs:
            d = brain.MINI_L.get(lang) or {}
            for k in ('at_types', 'at_dirs', 'at_none', 'at_loading'):
                self.assertTrue(d.get(k), '%s 缺 %s' % (lang, k))
            for tid in ids:
                self.assertTrue(d.get('at_t_' + tid), '%s 缺 at_t_%s' % (lang, tid))

    def test_script_keeps_qsyn_compatible_shapes(self):
        tpl = brain.MINI_TPL
        # 类型写 ext:，扩展名去点逗号连接
        self.assertIn("ins: 'ext:' + exts.join(',')", tpl)
        # 文件夹：去尾部分隔符后补一个反斜杠，含空格加引号
        self.assertIn("replace(/[\\\\/]+$/, '')", tpl)
        self.assertIn('/[\\s\\u3000]/.test(s) ? \'"\' + s + \'"\' : s', tpl)

    def test_at_token_ignores_emails(self):
        """模板里的正则：邮箱不弹层，中文后的 @ 要弹。"""
        src = r"/(^|[^\w.@%+\-])@([^\s\u3000]*)$/"
        self.assertIn(src, brain.MINI_TPL)
        pat = re.compile(src[1:-1], re.ASCII)  # JS 的 \\w 只认 ASCII，Python 要显式关掉 Unicode
        self.assertIsNone(pat.search('user@example.com'))
        self.assertIsNone(pat.search('a@'))
        self.assertTrue(pat.search('@'))
        self.assertTrue(pat.search('报告@'))
        self.assertTrue(pat.search('foo @pd'))
        self.assertEqual(pat.search('报告@pd').group(2), 'pd')
        self.assertIsNone(pat.search('@pd 后面还有字'))

if __name__ == '__main__':
    unittest.main()

