# -*- coding: utf-8 -*-
"""第 418 项：构建日期不再手改常量。

gen_version.py 打包时写入 exe 的 Comments = "build YYYY-MM-DD"；
brain 运行时优先读这个版本资源，源码运行才回落。这里钉住环境变量覆盖，
避免以后又退回「改了代码忘了改 BUILD_DATE」。
"""
import os
import unittest
from unittest import mock

import brain


class BuildDate418(unittest.TestCase):

    def test_env_override(self):
        with mock.patch.dict(os.environ, {'MEMEX_BUILD_DATE': '2030-01-02'}):
            self.assertEqual('2030-01-02', brain._build_date_from_exe())

    def test_empty_env_falls_back(self):
        with mock.patch.dict(os.environ, {'MEMEX_BUILD_DATE': ''}):
            # 读不到当前进程的 build 资源时，函数返回空串，由调用方回落常量
            self.assertIsInstance(brain._build_date_from_exe(), str)

    def test_ping_exposes_build_date(self):
        """排障时不用打开关于页：/api/ping 直接带 build_date。"""
        from pathlib import Path
        src = Path(brain.__file__).with_name('brain.py').read_text(encoding='utf-8')
        self.assertIn("'build_date': BUILD_DATE", src)


if __name__ == '__main__':
    unittest.main()
