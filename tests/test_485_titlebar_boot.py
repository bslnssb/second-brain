"""第 485 项：首屏标题栏状态注入。

安装版 Python 摘掉系统标题栏后，前端如果等 /api/ping 才画 TitleBar，ping 慢一拍
或失败一次就会先渲染成「没有标题栏」的死窗口（动作按钮全掉到搜索框下面）。
这里直接验证 index.html 注入逻辑：有明确状态才写，None 不写。
"""
import unittest

import brain


HTML = '<!doctype html><html><head><meta charset="utf-8"></head><body>x</body></html>'


class TitlebarBootTest(unittest.TestCase):
    def tearDown(self):
        brain.TITLEBAR_ACTIVE = None

    def test_true_injects_true(self):
        brain.TITLEBAR_ACTIVE = True
        out = brain._inject_titlebar_flag(HTML)
        self.assertIn('window.__SB_TITLEBAR__=true;', out)
        self.assertLess(out.index('__SB_TITLEBAR__'), out.index('</head>'))

    def test_false_injects_false(self):
        brain.TITLEBAR_ACTIVE = False
        out = brain._inject_titlebar_flag(HTML)
        self.assertIn('window.__SB_TITLEBAR__=false;', out)

    def test_unknown_leaves_html_alone(self):
        brain.TITLEBAR_ACTIVE = None
        self.assertEqual(brain._inject_titlebar_flag(HTML), HTML)

    def test_idempotent(self):
        brain.TITLEBAR_ACTIVE = True
        once = brain._inject_titlebar_flag(HTML)
        twice = brain._inject_titlebar_flag(once)
        self.assertEqual(once, twice)

    def test_settings_api_defaults_titlebar_true(self):
        """旧 settings.json 没有 titlebar 键时，设置页也必须显示已勾选。

        运行时 _titlebar_enabled() 默认 True；如果 /api/settings 用
        bool(st.get('titlebar')) 返回 False，界面就会显示未勾选，但窗口已经
        摘掉系统标题栏 —— 用户看到标题栏消失，还以为要手动勾一次。
        """
        import io
        import os
        with io.open(os.path.join(os.path.dirname(brain.__file__), 'brain.py'),
                     encoding='utf-8') as f:
            src = f.read()
        self.assertIn("'titlebar': bool(st.get('titlebar', True))", src)


if __name__ == '__main__':
    unittest.main()
