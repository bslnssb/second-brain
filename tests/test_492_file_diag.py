"""第 492 项：单个文件诊断（Gety 式文件诊断融合进「为什么搜不到」弹窗）。

只测后端的纯诊断函数：给一个具体路径，判断它有没有进文件名索引、
被哪条扫描规则挡住、正文为什么没进。真实索引库只读，不写任何数据。
"""

import os
import tempfile
import unittest

import brain


class TestFileDiag(unittest.TestCase):
    def test_requires_path_or_name(self):
        out = brain.file_diag()
        self.assertFalse(out['ok'])
        self.assertIn('选择文件', out['err'])

    def test_missing_file_reports_exists_fail(self):
        out = brain.file_diag(os.path.join(tempfile.gettempdir(), 'memex-no-such-492.txt'))
        self.assertTrue(out['ok'])
        rows = {c['id']: c for c in out['checks']}
        self.assertEqual(rows['exists']['status'], 'fail')
        self.assertEqual(out['summary']['level'], 'fail')

    def test_temp_txt_is_blocked_by_appdata_rule(self):
        fd, p = tempfile.mkstemp(suffix='.txt', prefix='memex-diag-492-')
        os.close(fd)
        try:
            out = brain.file_diag(p)
            self.assertTrue(out['ok'])
            rows = {c['id']: c for c in out['checks']}
            self.assertEqual(rows['exists']['status'], 'ok')
            self.assertFalse(out['in_index'])
            self.assertEqual(out['summary']['level'], 'fail')
            self.assertIn('filename_rule', rows)
            self.assertEqual(rows['filename_rule']['status'], 'fail')
        finally:
            try:
                os.remove(p)
            except OSError:
                pass

    def test_under_roots(self):
        self.assertTrue(brain._file_diag_under(r'D:\docs\a.txt', ['D:\\docs']))
        self.assertFalse(brain._file_diag_under(r'D:\docs2\a.txt', ['D:\\docs']))
        self.assertTrue(brain._file_diag_under(r'D:\docs2\a.txt', ['D:\\']))


if __name__ == '__main__':
    unittest.main()
