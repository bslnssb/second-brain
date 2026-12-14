# -*- coding: utf-8 -*-
"""M-001 / M-002 的回归断言（2026-12-14）。

这两条都已经在 VM 上手工验过，但一直没进单测——下次谁动一下 `_quick_names`
或 `server_bind`，就只能靠「Mac 上启动好像又变慢了」来发现。这里把它们钉住：

* M-002：`_QuietServer.server_bind` 不许走 `socket.getfqdn()`。
  VM 里那次反查实测 35 秒，占满整个后端启动时间。断言方式是「把 getfqdn
  换成一被调用就炸的桩」——真调用了就会抛异常，不会静默通过。
* M-001：`_quick_names` 遇到 `.app` 只收包本身，不进去扫 `Contents/`。
  否则一个 Memex.app 就能塞进上万个 Frameworks 路径，还会触发 macOS 的
  「想访问其他 App 的数据」授权框。
"""
from __future__ import annotations

import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import brain  # noqa: E402


class QuietServerBindTest(unittest.TestCase):
    """M-002：绑定监听地址时不做反查。"""

    def test_bind_skips_getfqdn(self):
        def _boom(*a, **k):
            raise AssertionError('server_bind 不该调用 socket.getfqdn')

        with mock.patch.object(socket, 'getfqdn', _boom):
            srv = brain._QuietServer(('127.0.0.1', 0), brain.Handler if hasattr(brain, 'Handler') else None)
            try:
                host, port = srv.server_address[:2]
                self.assertEqual(host, '127.0.0.1')
                self.assertGreater(port, 0)
                self.assertEqual(srv.server_name, host)
                self.assertEqual(srv.server_port, port)
            finally:
                srv.server_close()

    def test_daemon_threads_on(self):
        """单线程会把界面卡住（一个不发完的请求拖死全部），必须是多线程。"""
        self.assertTrue(brain._QuietServer.daemon_threads)


class QuickNamesAppPruneTest(unittest.TestCase):
    """M-001：首启把 .app 当文件收，不进去扫。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='memex_qn_')
        # 造一个假 .app：包本身 + Contents/MacOS 里的可执行文件
        app = os.path.join(self.root, 'Fake.app')
        macos = os.path.join(app, 'Contents', 'MacOS')
        os.makedirs(macos)
        for p in (os.path.join(macos, 'Fake'), os.path.join(app, 'Contents', 'Info.plist')):
            with open(p, 'wb') as f:
                f.write(b'x')
        with open(os.path.join(self.root, '普通文件.txt'), 'wb') as f:
            f.write(b'hi')

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def _walked(self):
        """跑一遍 _quick_names 会走到的目录集合（不写库：只取它 os.walk 的路径）。"""
        seen = []
        real_walk = os.walk

        def spy(top, *a, **k):
            for row in real_walk(top, *a, **k):
                seen.append(row[0])
                yield row

        rows = []
        real_stat_rows = getattr(brain, '_insert_files', None)
        with mock.patch.object(brain.os, 'walk', spy), \
                mock.patch.object(brain, 'init_db', lambda *a, **k: _FakeCon(rows)), \
                mock.patch.object(brain, '_insert_files', real_stat_rows, create=True):
            brain._quick_names([self.root], budget=10 ** 6, max_files=10 ** 6)
        return seen, rows

    def test_app_not_descended(self):
        seen, rows = self._walked()
        joined = '\n'.join(seen)
        self.assertNotIn('Contents', joined, '不该走进 .app/Contents')
        self.assertIn(self.root, seen)

    def test_app_itself_listed(self):
        _seen, rows = self._walked()
        paths = [str(r[0]) for r in rows if r]
        self.assertTrue(any(p.endswith('Fake.app') for p in paths), paths)

    def test_plain_file_listed(self):
        _seen, rows = self._walked()
        names = [str(r[0]) for r in rows if r]
        self.assertTrue(any('普通文件.txt' in p for p in names), names)


class _FakeCon(object):
    """只吞 SQL，不落盘：_quick_names 写库那一层对这两条断言无意义。"""

    def __init__(self, rows):
        self.rows = rows

    def execute(self, *a, **k):
        if len(a) > 1 and isinstance(a[1], (list, tuple)):
            self.rows.append(a[1])
        return self

    def executemany(self, sql, seq):
        for item in seq or []:
            self.rows.append(item)
        return self

    def commit(self):
        return None

    def close(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


if __name__ == '__main__':
    unittest.main()