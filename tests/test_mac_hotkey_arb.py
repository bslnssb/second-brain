# -*- coding: utf-8 -*-
"""热键身份仲裁（M-033）回归断言：instance.json + ps lstart 存活判定。

在 Windows 上也能跑：ps / AppKit 相关部分全部用桩替换，只验仲裁逻辑本身。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app_mac  # noqa: E402


class HotkeyArbitrationTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.dir = Path(self.td.name)
        self.env = mock.patch.dict(os.environ, {'MEMEX_INSTANCES_DIR': str(self.dir)})
        self.env.start()
        os.environ.pop('MEMEX_HOTKEY_FORCE', None)
        app_mac._instance_file_path = None
        app_mac._hotkey_force_inproc = False
        self.starts = {}     # pid -> start_epoch（模拟 ps lstart）
        self.alive = set()   # 活着的 pid
        self.addCleanup(self.td.cleanup)

    def tearDown(self):
        self.env.stop()
        app_mac._instance_file_path = None
        app_mac._hotkey_force_inproc = False

    def _patch_proc(self, kind='dev', me_start=2000, app_pids=()):
        me = os.getpid()
        self.starts[me] = me_start
        self.alive.add(me)

        def start_epoch(pid):
            return self.starts.get(int(pid))

        def alive(pid):
            return int(pid) in self.alive

        patches = [
            mock.patch.object(app_mac, '_my_instance_kind', lambda: kind),
            mock.patch.object(app_mac, '_proc_start_epoch', start_epoch),
            mock.patch.object(app_mac, '_pid_alive', alive),
            mock.patch.object(app_mac, '_running_app_pids', lambda: list(app_pids)),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def _write_peer(self, pid, start_epoch, kind='dev', port=9001, uid=None):
        rec = {'pid': pid, 'start_epoch': start_epoch, 'kind': kind,
               'port': port, 'uuid': uid or ('u%d' % pid)}
        (self.dir / ('%s.json' % rec['uuid'])).write_text(json.dumps(rec), encoding='utf-8')
        self.starts[pid] = start_epoch
        self.alive.add(pid)
        return rec

    # ---- 注册 / 清理 ----
    def test_register_and_unregister(self):
        self._patch_proc(kind='dev', me_start=1234)
        rec = app_mac.register_instance(8877)
        files = list(self.dir.glob('*.json'))
        self.assertEqual(len(files), 1)
        got = json.loads(files[0].read_text(encoding='utf-8'))
        self.assertEqual(set(got.keys()), {'pid', 'start_epoch', 'kind', 'port', 'uuid'})
        self.assertEqual(got['pid'], os.getpid())
        self.assertEqual(got['start_epoch'], 1234)
        self.assertEqual(got['kind'], 'dev')
        self.assertEqual(got['port'], 8877)
        self.assertTrue(got['uuid'])
        self.assertEqual(rec['uuid'], got['uuid'])
        # 再调一次只刷新 port，不换 uuid
        app_mac.register_instance(8888)
        files2 = list(self.dir.glob('*.json'))
        self.assertEqual(len(files2), 1)
        fh = open(files2[0], encoding='utf-8')
        try:
            got2 = json.load(fh)
        finally:
            fh.close()
        self.assertEqual(got2['port'], 8888)
        self.assertEqual(got2['uuid'], got['uuid'])
        app_mac.unregister_instance()
        self.assertEqual(list(self.dir.glob('*.json')), [])

    # ---- 存活判定 ----
    def test_alive_requires_pid_and_lstart_match(self):
        rec = {'pid': 4242, 'start_epoch': 1000, 'kind': 'dev', 'port': 1, 'uuid': 'x'}
        with mock.patch.object(app_mac, '_proc_start_epoch', lambda p: self.starts.get(int(p))), \
                mock.patch.object(app_mac, '_pid_alive', lambda p: int(p) in self.alive):
            # pid 在、lstart 对得上 -> 活
            self.starts[4242] = 1000
            self.alive.add(4242)
            self.assertTrue(app_mac._instance_alive(rec))
            # pid 被复用：lstart 对不上 -> 死
            self.starts[4242] = 5000
            self.assertFalse(app_mac._instance_alive(rec))
            # pid 不在了 -> 死
            self.alive.discard(4242)
            self.assertFalse(app_mac._instance_alive(rec))
            # 容差 1s 内算同一个进程
            self.alive.add(4242)
            self.starts[4242] = 1001
            self.assertTrue(app_mac._instance_alive(rec))
            # 查不到 lstart -> 死
            self.starts.pop(4242)
            self.assertFalse(app_mac._instance_alive(rec))

    def test_stale_file_is_swept(self):
        self._patch_proc(kind='dev', me_start=2000)
        self._write_peer(pid=3333, start_epoch=100, kind='app', uid='stale')
        # 模拟 pid 复用：进程还在但启动时刻变了
        self.starts[3333] = 999
        mine, owner = app_mac.hotkey_arbitration()
        self.assertTrue(mine)
        self.assertIsNone(owner)
        names = [p.name for p in self.dir.glob('*.json')]
        self.assertEqual(names, ['%s.json' % app_mac._INSTANCE_UUID])

    # ---- 优先级 ----
    def test_dev_yields_to_app_even_if_app_started_later(self):
        self._patch_proc(kind='dev', me_start=1000)
        self._write_peer(pid=4444, start_epoch=5000, kind='app', port=18765)
        mine, owner = app_mac.hotkey_arbitration()
        self.assertFalse(mine)
        self.assertEqual(owner['pid'], 4444)
        self.assertEqual(owner['kind'], 'app')
        self.assertEqual(owner['port'], 18765)

    def test_app_beats_earlier_dev(self):
        self._patch_proc(kind='app', me_start=5000)
        self._write_peer(pid=4444, start_epoch=1000, kind='dev')
        mine, owner = app_mac.hotkey_arbitration()
        self.assertTrue(mine)
        self.assertIsNone(owner)

    def test_earlier_same_kind_owner_wins(self):
        self._patch_proc(kind='dev', me_start=5000)
        self._write_peer(pid=4444, start_epoch=4000, kind='dev', port=8765)
        mine, owner = app_mac.hotkey_arbitration()
        self.assertFalse(mine)
        self.assertEqual(owner['pid'], 4444)
        self.assertEqual(owner['kind'], 'dev')

    def test_later_peer_does_not_steal(self):
        self._patch_proc(kind='dev', me_start=1000)
        self._write_peer(pid=4444, start_epoch=4000, kind='dev')
        mine, owner = app_mac.hotkey_arbitration()
        self.assertTrue(mine)
        self.assertIsNone(owner)

    def test_nsrunningapp_signal_adds_app_peer(self):
        # 一个打包版没写 instance.json（旧版），只有 NSRunningApplication 看得见
        self._patch_proc(kind='dev', me_start=1000, app_pids=[5555])
        self.starts[5555] = 3000
        self.alive.add(5555)
        mine, owner = app_mac.hotkey_arbitration()
        self.assertFalse(mine)
        self.assertEqual(owner['pid'], 5555)
        self.assertEqual(owner['kind'], 'app')

    def test_force_takeover(self):
        self._patch_proc(kind='dev', me_start=1000)
        self._write_peer(pid=4444, start_epoch=5000, kind='app')
        with mock.patch.object(app_mac, '_hotkey_force_inproc', True):
            mine, owner = app_mac.hotkey_arbitration()
        self.assertTrue(mine)
        self.assertIsNone(owner)
        with mock.patch.dict(os.environ, {'MEMEX_HOTKEY_FORCE': '1'}):
            mine, owner = app_mac.hotkey_arbitration()
        self.assertTrue(mine)
        self.assertIsNone(owner)


if __name__ == '__main__':
    unittest.main()