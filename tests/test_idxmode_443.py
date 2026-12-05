# -*- coding: utf-8 -*-
"""第 443 项：索引「暂停 / 全速」总闸。"""
import threading
import time
import unittest

import brain
import tray


class IndexMode443(unittest.TestCase):
    def setUp(self):
        brain.IDXMODE['pause'] = False
        brain.IDXMODE['fast'] = False

    def tearDown(self):
        brain.IDXMODE['pause'] = False
        brain.IDXMODE['fast'] = False

    def test_defaults_off(self):
        st = brain.idx_status()
        self.assertFalse(st['pause'])
        self.assertFalse(st['fast'])
        self.assertIn('body', st)

    def test_pause_and_fast_are_exclusive(self):
        brain.set_idx_fast(True)
        self.assertTrue(brain.IDXMODE['fast'])
        brain.set_idx_pause(True)
        self.assertFalse(brain.IDXMODE['fast'])
        self.assertTrue(brain.IDXMODE['pause'])
        brain.set_idx_fast(True)
        self.assertFalse(brain.IDXMODE['pause'])

    def test_gate_blocks_while_paused(self):
        done = []
        brain.set_idx_pause(True)
        t = threading.Thread(target=lambda: (brain.idx_gate(), done.append(1)), daemon=True)
        t.start()
        time.sleep(0.6)
        self.assertEqual(done, [])          # 暂停时卡在门口
        brain.set_idx_pause(False)
        t.join(3)
        self.assertEqual(done, [1])         # 解除后立刻放行

    def test_tray_labels_have_index_items(self):
        keys = ('idx_idle', 'idx_paused', 'idx_fast', 'idx_pending', 'idx_done',
                'idx_pause', 'idx_resume', 'idx_go_fast', 'idx_normal', 'idx_go_fast_done')
        for lang, lab in tray.TRAY_L.items():
            for k in keys:
                self.assertIn(k, lab, '%s 缺 %s' % (lang, k))
        self.assertEqual(tray.TRAY_L['zh']['idx_go_fast'], '全速完成剩余索引')


if __name__ == '__main__':
    unittest.main()
