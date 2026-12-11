# -*- coding: utf-8 -*-
"""第 553 项：OCR 加速运行时包管理（不启动真实 worker）。"""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import ocr_accel


class _FakeClient:
    def __init__(self):
        self.stopped = 0

    def stop(self):
        self.stopped += 1

    def status(self):
        return {'running': False, 'ready': False, 'pack': ''}


class OcrAccelPackTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        self.fake = _FakeClient()
        self.p = mock.patch.multiple(
            ocr_accel,
            app_dir=lambda: self.root,
            _client_obj=lambda: self.fake,
            ensure_worker_async=lambda: True,
            # 这组用例验证的是「包安装/状态机」本身，不是当前宿主平台；
            # 固定成 Windows 才能在 mac/linux CI 上跑同一套断言。
            platform_key=lambda: 'windows',
            arch_key=lambda: 'x64',
        )
        self.p.start()
        self.addCleanup(self.p.stop)
        self.addCleanup(self.td.cleanup)
        ocr_accel._gpu_cache = (0.0, None)
        ocr_accel._last_error = ''
        ocr_accel._retry_after = 0.0

    def _zip(self, name='dml-test.1', manifest=None, extra=None):
        p = self.root / 'pack.zip'
        files = {
            'manifest.json': json.dumps(manifest or {
                'name': name, 'provider': 'dml', 'version': 'test'}),
            'site-packages/onnxruntime/capi/onnxruntime.dll': b'x',
            'site-packages/onnxruntime/capi/DirectML.dll': b'x',
        }
        files.update(extra or {})
        with zipfile.ZipFile(p, 'w') as z:
            for k, v in files.items():
                z.writestr(k, v)
        return p

    def test_install_keeps_manifest_at_pack_root(self):
        out = ocr_accel.install_zip(self._zip())
        self.assertTrue(out['ok'])
        self.assertTrue(out['accel']['installed'])
        target = self.root / 'ocr_runtime' / 'dml-test.1'
        self.assertTrue((target / 'manifest.json').is_file())
        self.assertTrue((target / 'site-packages' / 'onnxruntime' / 'capi' /
                         'onnxruntime.dll').is_file())
        # 不能把新包塞进旧目录
        self.assertFalse(list(target.glob('.install-*')))
        self.assertGreaterEqual(self.fake.stopped, 1)

    def test_reinstall_replaces_old_pack(self):
        z = self._zip()
        ocr_accel.install_zip(z)
        old = self.root / 'ocr_runtime' / 'dml-test.1' / 'old.txt'
        old.write_text('old', encoding='utf-8')
        out = ocr_accel.install_zip(z)
        self.assertTrue(out['ok'])
        target = self.root / 'ocr_runtime' / 'dml-test.1'
        self.assertFalse((target / 'old.txt').exists())
        self.assertTrue((target / 'manifest.json').is_file())

    def test_reject_provider_and_traversal(self):
        with self.assertRaises(Exception):
            ocr_accel.install_zip(self._zip(manifest={
                'name': 'dml-test.1', 'provider': 'cuda', 'version': 'x'}))
        with self.assertRaises(Exception):
            ocr_accel.install_zip(self._zip(extra={
                '../evil.txt': b'x'}))

    def test_manifest_os_arch_are_second_locks(self):
        with mock.patch.object(ocr_accel, 'arch_key', return_value='x64'):
            with self.assertRaises(Exception):
                ocr_accel.install_zip(self._zip(manifest={
                    'name': 'dml-test.1', 'provider': 'dml', 'version': 'x',
                    'os': 'macos'}))
            with self.assertRaises(Exception):
                ocr_accel.install_zip(self._zip(manifest={
                    'name': 'dml-test.1', 'provider': 'dml', 'version': 'x',
                    'arch': 'arm64'}))

    def test_non_windows_has_no_default_pack_and_is_not_supported(self):
        with mock.patch.object(ocr_accel, 'platform_key', return_value='macos'), \
                mock.patch.object(ocr_accel, 'gpu_info', return_value={}):
            out = ocr_accel.status()
        self.assertFalse(out['supported'])
        self.assertFalse(out['can_install'])
        self.assertEqual('', out['pack'])
        self.assertEqual('macOS', out['platform_label'])

    def test_windows_status_keeps_directml_default(self):
        with mock.patch.object(ocr_accel, 'platform_key', return_value='windows'), \
                mock.patch.object(ocr_accel, 'gpu_info', return_value={}):
            out = ocr_accel.status()
        self.assertTrue(out['supported'])
        self.assertTrue(out['can_install'])
        self.assertEqual(ocr_accel.DEFAULT_PACK, out['pack'])
        self.assertEqual('windows', out['platform'])

    def test_gpu_info_prefers_real_card_over_virtual(self):
        raw = json.dumps([
            {'Name': 'OrayIddDriver Device', 'DriverVersion': '1'},
            {'Name': 'Intel(R) Arc(TM) B580 Graphics', 'DriverVersion': '2'},
        ])
        r = mock.Mock(stdout=raw)
        with mock.patch.object(ocr_accel.subprocess, 'run', return_value=r):
            info = ocr_accel.gpu_info(force=True)
        self.assertIn('Arc', info['name'])
        self.assertEqual(info['vendor'], 'intel')


if __name__ == '__main__':
    unittest.main()
