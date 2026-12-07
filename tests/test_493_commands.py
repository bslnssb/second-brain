# -*- coding: utf-8 -*-
"""第 493 项：Listary 命令页 —— mkdir/touch、提权终端、系统命令的后端约束。"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import brain


class FsNewTest(unittest.TestCase):
    def test_mkdir_and_touch(self):
        with tempfile.TemporaryDirectory() as d:
            out = brain.fs_new('mkdir', d, '新文件夹')
            self.assertTrue(out['ok'], out)
            self.assertTrue(os.path.isdir(os.path.join(d, '新文件夹')))

            out = brain.fs_new('touch', d, '空文件.txt')
            self.assertTrue(out['ok'], out)
            self.assertTrue(os.path.isfile(os.path.join(d, '空文件.txt')))
            self.assertEqual(os.path.getsize(os.path.join(d, '空文件.txt')), 0)

    def test_existing_target_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, '已有'))
            out = brain.fs_new('mkdir', d, '已有')
            self.assertFalse(out['ok'])
            self.assertEqual(out['err'], 'exists')
            self.assertEqual(out['path'], os.path.join(d, '已有'))

    def test_rejects_path_separators_and_dotdot(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ('..', '../x', 'a/b', 'a\\b', '', 'a:b'):
                out = brain.fs_new('touch', d, name)
                self.assertFalse(out['ok'], name)
                self.assertEqual(out['err'], 'name', name)

    def test_missing_dir_defaults_to_home(self):
        out = brain.fs_new('bogus', '', 'x')
        self.assertEqual(out['err'], 'kind')


class ElevatedShellTest(unittest.TestCase):
    def setUp(self):
        self._old = brain._runas
        self.calls = []
        brain._runas = lambda exe, args='': self.calls.append((exe, args)) or ''

    def tearDown(self):
        brain._runas = self._old

    def test_cmda_runs_cd_in_new_window(self):
        d = os.path.dirname(os.path.abspath(__file__))
        out = brain.shell_open('cmda', d)
        self.assertTrue(out['ok'], out)
        self.assertEqual(self.calls[0][0], 'cmd.exe')
        self.assertIn('/k cd /d "', self.calls[0][1])
        self.assertIn(d, self.calls[0][1])

    def test_psha_escapes_single_quote(self):
        with tempfile.TemporaryDirectory() as d:
            weird = os.path.join(d, "a'b")
            os.mkdir(weird)
            out = brain.shell_open('psha', weird)
            self.assertTrue(out['ok'], out)
            self.assertEqual(self.calls[0][0], 'powershell.exe')
            self.assertIn("a''b", self.calls[0][1])
            self.assertIn('Set-Location -LiteralPath', self.calls[0][1])

    def test_uac_cancel_is_not_success(self):
        brain._runas = lambda exe, args='': 'uac'
        out = brain.shell_open('cmda', '')
        self.assertFalse(out['ok'])
        self.assertEqual(out['err'], 'uac')


class SysCmdTest(unittest.TestCase):
    def setUp(self):
        self._old = brain.subprocess.Popen
        self.calls = []
        brain.subprocess.Popen = lambda args, **kw: self.calls.append((list(args), kw)) or None
        self._old_start = getattr(brain.os, 'startfile', None)
        self.started = []
        brain.os.startfile = lambda p: self.started.append(p)

    def tearDown(self):
        brain.subprocess.Popen = self._old
        if self._old_start is None:
            del brain.os.startfile
        else:
            brain.os.startfile = self._old_start

    def test_shutdown_and_reboot(self):
        self.assertTrue(brain.sys_cmd('shutdown')['ok'])
        self.assertEqual(self.calls[-1][0], ['shutdown', '/s', '/t', '0'])
        self.assertTrue(brain.sys_cmd('reboot')['ok'])
        self.assertEqual(self.calls[-1][0], ['shutdown', '/r', '/t', '0'])

    def test_connections_opens_ncpa(self):
        self.assertTrue(brain.sys_cmd('connections')['ok'])
        self.assertEqual(self.started, ['ncpa.cpl'])

    def test_unknown_kind(self):
        self.assertEqual(brain.sys_cmd('bogus')['err'], 'kind')


if __name__ == '__main__':
    unittest.main()
