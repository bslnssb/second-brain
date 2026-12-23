# -*- coding: utf-8 -*-
"""M-034：macOS 命令页 —— 平台动作计划与落地（不真的关机/不真的开系统设置）。"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import brain


class MacSysPlanTest(unittest.TestCase):
    def test_mac_sys_plan_covers_all_system_commands(self):
        self.assertEqual(
            brain._mac_sys_cmd('shutdown'),
            ['osascript', '-e', 'tell application "System Events" to shut down'])
        self.assertEqual(
            brain._mac_sys_cmd('reboot'),
            ['osascript', '-e', 'tell application "System Events" to restart'])
        self.assertEqual(brain._mac_sys_cmd('uninstall'), ['open', '/Applications'])
        plan = brain._mac_sys_cmd('connections')
        self.assertEqual(plan[0], 'open')
        self.assertIn('Network-Settings', plan[1])
        self.assertIsNone(brain._mac_sys_cmd('bogus'))

    def test_hosts_plan_and_script(self):
        temp_path = None
        hosts = '/etc/hosts'
        if not os.path.isfile(hosts):
            # Windows 本机跑单测时 /etc/hosts 不存在，用临时文件验脚本形状
            with tempfile.NamedTemporaryFile('w', delete=False) as f:
                temp_path = hosts = f.name
        try:
            plan = brain._mac_sys_cmd('hosts', hosts=hosts)
        finally:
            if temp_path:
                os.unlink(temp_path)
        self.assertIsNotNone(plan)
        self.assertEqual(plan[0], '__term_script__')
        self.assertTrue(plan[1].startswith('sudo /usr/bin/'))
        self.assertIn(hosts, plan[1])

    def test_hosts_missing_reports_err(self):
        out = brain._mac_run_sys('hosts', hosts='Z:\\definitely\\no\\hosts')
        self.assertFalse(out['ok'])
        self.assertEqual(out['err'], 'hosts')

    def test_osascript_failure_is_reported(self):
        r = mock.Mock(returncode=1, stderr='execution error: Not authorized (-1743)')
        with mock.patch.object(brain.subprocess, 'run', return_value=r):
            out = brain._mac_run_sys('shutdown')
        self.assertFalse(out['ok'])
        self.assertIn('1743', out['err'])

    def test_shell_open_mac_only_allows_cmd(self):
        with mock.patch.object(brain.subprocess, 'Popen') as popen:
            out = brain._mac_shell_open('cmd', '/tmp')
        self.assertTrue(out['ok'])
        self.assertEqual(out['dir'], '/tmp')
        self.assertEqual(popen.call_args[0][0], ['open', '-a', 'Terminal', '/tmp'])
        for k in ('cmda', 'psh', 'psha', 'bogus'):
            self.assertEqual(brain._mac_shell_open(k, '/tmp')['err'], 'kind')

    def test_hosts_term_command_is_executable(self):
        with tempfile.TemporaryDirectory() as d:
            hosts = os.path.join(d, 'hosts')
            with open(hosts, 'w', encoding='utf-8') as f:
                f.write('127.0.0.1 localhost\n')
            with mock.patch.object(brain.subprocess, 'Popen') as popen:
                out = brain._mac_run_sys('hosts', hosts=hosts)
            self.assertTrue(out['ok'], out)
            self.assertEqual(out['path'], hosts)
            argv = popen.call_args[0][0]
            self.assertEqual(argv[0], 'open')
            self.assertTrue(argv[1].endswith('.command'))
            with open(argv[1], encoding='utf-8') as f:
                body = f.read()
            self.assertIn('#!/bin/bash', body)
            self.assertIn('sudo ', body)
            self.assertIn(hosts, body)
            try:
                os.unlink(argv[1])
            except OSError:
                pass


if __name__ == '__main__':
    unittest.main()