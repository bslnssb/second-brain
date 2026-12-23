# -*- coding: utf-8 -*-
"""macOS 正文抽取入口回归（M-037）。

打包版曾因为 app_mac.main 不认 `_extract` 子命令，正文队列每篇 PDF
都在子进程里秒退，最后全部记成「解析失败」；RTF 又被 OLE 探测提前拦下。
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class MacExtractEntryTest(unittest.TestCase):
    def test_app_mac_routes_internal_extract_subcommand(self):
        src = (ROOT / 'app_mac.py').read_text(encoding='utf-8')
        self.assertIn("'_extract'", src)
        self.assertIn('brain.cli(argv)', src)

    def test_rtf_not_gated_by_ole_probe(self):
        import brain
        self.assertNotIn('.rtf', brain.OLE_EXTS)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'sample.rtf'
            p.write_bytes(rb'{\rtf1\ansi\ansicpg936 Hello Memex \par Second line}')
            text, why = brain.extract_text_safe(p)
            self.assertIsNone(why)
            self.assertIn('Hello Memex', text or '')

    def test_index_scope_check_keeps_original_path_case(self):
        """macOS 是大小写敏感路径：/Users 不能被 p.lower() 变成 /users。"""
        src = (ROOT / 'brain.py').read_text(encoding='utf-8')
        self.assertNotIn('_needs(p, p.lower()', src)
        self.assertIn('_needs(p, p, dry=True)', src)
        self.assertIn('if not _needs(p, p):', src)

    def test_update_retries_stale_mac_failures_once(self):
        src = (ROOT / 'brain.py').read_text(encoding='utf-8')
        self.assertIn('def _retry_stale_mac_failures()', src)
        self.assertIn('_retry_stale_mac_failures()\n', src)
        self.assertIn("reason='解析失败' OR reason LIKE '这种旧格式%'", src)

    def test_serve_mode_skips_delayed_tcc_rescan(self):
        """--serve 纯后端不能 12 秒后自己触发首启/TCC 扫描，覆盖显式 scope。"""
        src = (ROOT / 'app_mac.py').read_text(encoding='utf-8')
        self.assertIn('def _start_backend(port: int, headless: bool = False):', src)
        self.assertIn('headless=args.serve', src)
        self.assertIn('if not headless:', src)

    @unittest.skipUnless(sys.platform == 'darwin', 'textutil 只在 macOS 上存在')
    def test_mac_textutil_reads_doc_rtf(self):
        import brain
        with tempfile.TemporaryDirectory() as td:
            rtf = Path(td) / 't.rtf'
            rtf.write_bytes(rb'{\rtf1\ansi Hello Mac}')
            self.assertIn('Hello Mac', brain.extract_text_safe(rtf)[0] or '')


if __name__ == '__main__':
    unittest.main()