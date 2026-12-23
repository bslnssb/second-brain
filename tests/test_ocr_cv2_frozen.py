# -*- coding: utf-8 -*-
"""macOS 冻结包里 cv2 装载顺序的回归（M-048）。

PyInstaller onedir 包里 `Frameworks/cv2/` 包目录排在 sys.path 前面，
OpenCV 自己的 bootstrap 再次 import cv2 时又命中包目录，抛
「recursion is detected during loading of cv2」，OCR 由此静默失效。
"""
import sys
import types
import unittest
from unittest import mock

import ocr_engine


class FrozenCv2Test(unittest.TestCase):
    def test_preloads_bundled_extension_directly_when_frozen_on_mac(self):
        fake_mod = types.ModuleType('cv2')
        fake_mod.imdecode = object()
        fake_spec = mock.MagicMock()
        fake_spec.loader = mock.MagicMock()
        dumped = []

        def fake_exec(mod):
            dumped.append(mod)

        with mock.patch.dict(sys.modules, {}, clear=False):
            sys.modules.pop('cv2', None)
            with mock.patch.object(ocr_engine.sys, 'platform', 'darwin'), \
                    mock.patch.object(ocr_engine.sys, 'frozen', True, create=True), \
                    mock.patch.object(ocr_engine.sys, 'executable',
                                      '/Applications/Memex.app/Contents/MacOS/Memex'), \
                    mock.patch('glob.glob',
                               return_value=['/Applications/Memex.app/Contents/Resources/cv2/cv2.abi3.so']), \
                    mock.patch('importlib.util.spec_from_file_location', return_value=fake_spec), \
                    mock.patch('importlib.util.module_from_spec', return_value=fake_mod), \
                    mock.patch.object(fake_spec.loader, 'exec_module', side_effect=fake_exec):
                ocr_engine._ensure_frozen_cv2()
            self.assertIs(sys.modules.get('cv2'), fake_mod)
            self.assertEqual(dumped, [fake_mod])

    def test_noop_in_source_running(self):
        with mock.patch.dict(sys.modules, {}, clear=False):
            sentinel = mock.MagicMock(imdecode=object())
            sys.modules['cv2'] = sentinel
            with mock.patch.object(ocr_engine.sys, 'frozen', False, create=True):
                ocr_engine._ensure_frozen_cv2()
            self.assertIs(sys.modules.get('cv2'), sentinel)


if __name__ == '__main__':
    unittest.main()