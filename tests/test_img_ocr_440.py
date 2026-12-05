"""第 440 项：只给能 OCR 的类型 OCR 开关；图片默认关，打开才算「要正文」。"""
import unittest

import brain


CFG_OFF = {g['id']: {'on': True, 'body': g['id'] != 'image', 'ocr': False}
           for g in brain.FILE_TYPES}
CFG_IMG_ON = {k: dict(v) for k, v in CFG_OFF.items()}
CFG_IMG_ON['image']['ocr'] = True


class ImgOcrTest(unittest.TestCase):
    def setUp(self):
        self._old = brain._file_types_cfg

    def tearDown(self):
        brain._file_types_cfg = self._old

    def test_defaults_image_ocr_off(self):
        d = brain.FILE_TYPE_DEFAULTS
        self.assertFalse(d['image']['ocr'])
        self.assertFalse(d['image']['body'])

    def test_body_wanted_needs_ocr_for_image(self):
        brain._file_types_cfg = lambda *a, **k: CFG_OFF
        self.assertFalse(brain._body_wanted('.jpg'))
        self.assertFalse(brain._body_wanted('.png'))
        self.assertTrue(brain._body_wanted('.pdf'))     # PDF 的正文开关还开着
        self.assertIn('.jpg', brain._body_off_exts())

        brain._file_types_cfg = lambda *a, **k: CFG_IMG_ON
        self.assertTrue(brain._body_wanted('.jpg'))
        self.assertNotIn('.jpg', brain._body_off_exts())

    def test_image_exts_are_ocr_capable(self):
        self.assertIn('.png', brain.IMG_OCR_EXTS)
        self.assertIn('.jpg', brain.IMG_OCR_EXTS)
        self.assertNotIn('.heic', brain.IMG_OCR_EXTS)    # PIL 读不利索的不进
        self.assertLessEqual(brain.IMG_OCR_EXTS, brain.BODY_EXTS)

    def test_throttle_gap_exists(self):
        """两张图之间必须留间隔，否则 2.6 万张图会把前台拖卡。"""
        self.assertGreaterEqual(brain.IMG_OCR_GAP, 1.0)
        self.assertLessEqual(brain.IMG_OCR_MAX_PX, 2000)


if __name__ == '__main__':
    unittest.main()
