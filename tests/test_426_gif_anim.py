# -*- coding: utf-8 -*-
"""第 426 项：详情栏/灯箱里的 GIF 要播放动画，不能只显示 /api/thumb 的静态首帧。"""

import io
import os
import unittest

import brain

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestGifAnim(unittest.TestCase):
    def test_raw_allows_gif(self):
        self.assertIn('gif', brain._RAW_OK_EXT)
        self.assertEqual(brain._RAW_MIME['gif'], 'image/gif')

    def test_frontend_gif_uses_raw(self):
        panel = io.open(os.path.join(ROOT, 'web/src/ui/panels.tsx'), encoding='utf-8').read()
        self.assertIn("const isAnimatedGif = thumbExt === 'gif'", panel)
        self.assertIn('/api/raw?p=${encodeURIComponent(row.p)}', panel)
        self.assertIn('/api/thumb?p=${encodeURIComponent(row.p)}&big=1', panel)


if __name__ == '__main__':
    unittest.main()
