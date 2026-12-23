# -*- coding: utf-8 -*-
"""macOS 全局热键（系统键态轮询，不需要辅助功能权限）。

Windows 的 hotkey.py 依赖低级键盘钩子和 RegisterHotKey，macOS 没有对应实现。
这里统一轮询系统键态（CGEventSourceKeyState），修饰键和 Space 都能读：

    double_ctrl   双击 Control → 唤出快搜（默认，与 Windows/官网宣传统一）
    alt_space     ⌥Space       → 可选（符合 Mac 习惯）
    double_alt    双击 Option  → 唤出详细搜索
    ctrl_space    ⌃Space       → 可选（注意可能与系统切换输入法冲突）

不安装 NSEvent 全局事件监视器，因此不依赖 TCC/辅助功能授权；轮询由后台线程
完成，回调仍切回主线程执行。
"""
from __future__ import annotations

import ctypes
import threading
import time
import traceback

CONTROL_CODES = (59, 62)      # 左 / 右 Control
OPTION_CODES = (58, 61)       # 左 / 右 Option
SPACE_CODE = 49

COMMAND_CODES = (55, 54)
SHIFT_CODES = (56, 60)

DOUBLE_GAP = 0.60             # 两次按下之间最长间隔（macOS 默认双击速度约 0.5s，留一点余量）
FIRE_COOLDOWN = 0.45
POLL_INTERVAL = 0.025         # 25ms 轮询，双击手感足够，CPU 几乎为零

# CGEventSourceCounterForEventType 的 eventType：kCGEventKeyDown。
# 用它数「两次 Ctrl 之间有没有按过别的键」：轮询只看得到修饰键，
# 看不到 A/C/V 这些字母键，导致 Ctrl+A 连按两次会被当成双击 Ctrl。
KEYDOWN_EVENT = 10


class MacHotkey:
    def __init__(self, on_summon, on_detail, log=None):
        self.on_summon = on_summon
        self.on_detail = on_detail
        self.log = log or (lambda _m: None)
        self.summon_mode = 'double_ctrl'
        self.detail_mode = 'double_alt'
        self._space_down = False
        self._monitor = None
        self._poll_thread = None
        self._poll_stop = threading.Event()
        self._poll_api = None
        self._state = {}
        self._last_fire = {'summon': 0.0, 'detail': 0.0}
        self._permission_prompted = False
        self._trusted = False

    # ------------------------------------------------ 生命周期
    def start(self, summon_mode='double_ctrl', detail_mode='double_alt'):
        self.summon_mode = str(summon_mode or 'double_ctrl')
        self.detail_mode = str(detail_mode or 'double_alt')
        # 所有模式（包括 ⌥Space / ⌃Space）都由轮询完成：CGEventSourceKeyState
        # 既能读修饰键也能读 Space，不需要辅助功能权限，也就不会出现「没授权
        # 所以热键完全没反应」的坑。monitor 字段保留为 False 兼容旧前端。
        self._start_polling()
        self.log('hotkey poll-only mode (summon=%s detail=%s, no Accessibility)' % (
            self.summon_mode, self.detail_mode))
        return {'ok': self._polling(), 'trusted': self._trusted,
                'polling': self._polling(), 'monitor': False, 'need_ax': False}

    def _polling(self) -> bool:
        return bool(self._poll_thread is not None and self._poll_thread.is_alive())

    def _start_polling(self):
        if self._polling():
            return
        try:
            cg = ctypes.CDLL(
                '/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
            cg.CGEventSourceKeyState.restype = ctypes.c_bool
            cg.CGEventSourceKeyState.argtypes = [ctypes.c_int, ctypes.c_uint16]
            try:
                # 普通按键累计计数。修饰键走 flagsChanged、不进这个计数，
                # 所以两次 Ctrl 之间差值 > 0 就说明用户按过字母键。
                cg.CGEventSourceCounterForEventType.restype = ctypes.c_uint64
                cg.CGEventSourceCounterForEventType.argtypes = [
                    ctypes.c_uint32, ctypes.c_uint32]
            except Exception as e:
                self.log('按键计数 API 不可用，双击修饰键退回原判定：%r' % (e,))
            self._poll_api = cg
        except Exception as e:
            self.log('hotkey polling 初始化失败：%r' % (e,))
            return
        self._poll_stop.clear()
        self._poll_thread = threading.Thread(
            target=self._poll_loop, name='memex-hotkey-poll', daemon=True)
        self._poll_thread.start()
        self.log('hotkey polling started (no Accessibility needed)')

    def _poll_loop(self):
        codes = CONTROL_CODES + OPTION_CODES + COMMAND_CODES + SHIFT_CODES
        first = True
        last_state_log = 0.0
        while not self._poll_stop.is_set():
            states = {}
            kcount = None
            try:
                for code in codes + (SPACE_CODE,):
                    # kCGEventSourceStateHIDSystemState(=1) 读的是硬件层键态，
                    # 在前台/后台、窗口不是 key window 时都比 CombinedSession(=0)
                    # 更可靠；两者 OR 一下，任意一个说按下就算按下。
                    states[code] = bool(
                        self._poll_api.CGEventSourceKeyState(1, code)
                        or self._poll_api.CGEventSourceKeyState(0, code))
                try:
                    kcount = int(self._poll_api.CGEventSourceCounterForEventType(
                        1, KEYDOWN_EVENT))
                except Exception:
                    kcount = None
                if first:
                    self.log('hotkey polling ready: ctrl=%r alt=%r' % (
                        states.get(59) or states.get(62),
                        states.get(58) or states.get(61)))
                    first = False
                now0 = time.monotonic()
                downs = [n for n, cs in (
                    ('ctrl', CONTROL_CODES), ('alt', OPTION_CODES),
                    ('cmd', COMMAND_CODES), ('shift', SHIFT_CODES))
                    if any(states.get(c) for c in cs)]
                if downs and now0 - last_state_log > 1.0:
                    last_state_log = now0
                    self.log('modifier state down: %s' % (','.join(downs),))
            except Exception as e:
                self.log('hotkey polling 读取失败：%r' % (e,))
                time.sleep(0.5)
                continue
            now = time.monotonic()
            # 组合键（⌥Space / ⌃Space）与双击修饰键共用同一套轮询：检测 Space
            # 从抬起到按下的边沿，同时看当前修饰键状态。不依赖事件监视器。
            space_down = bool(states.get(SPACE_CODE, False))
            if space_down and not self._space_down:
                try:
                    self._check_space_combo(states)
                except Exception as e:
                    self.log('组合热键处理异常（线程继续）：%r' % (e,))
            self._space_down = space_down
            for code in CONTROL_CODES + OPTION_CODES:
                down = states.get(code, False)
                if down:
                    # 带 Shift/Cmd 的组合键不当作「单独双击修饰键」，避免误触。
                    if code in CONTROL_CODES:
                        others = any(states.get(c) for c in
                                     OPTION_CODES + COMMAND_CODES + SHIFT_CODES)
                    else:
                        others = any(states.get(c) for c in
                                     CONTROL_CODES + COMMAND_CODES + SHIFT_CODES)
                    if others:
                        continue
                # 这一句原来直接抛在 while 里：_modifier 一旦遇到任何异常
                # （写日志失败、状态机被异常输入弄坏），轮询线程会静默退出，
                # 之后双击 Ctrl / Alt 完全没有反应，界面看起来像"热键失灵"。
                # 包一层，线程永不死。
                try:
                    self._modifier(code, down, now, kcount)
                except Exception as e:
                    self.log('热键状态处理异常（线程继续）：%r' % (e,))
            time.sleep(POLL_INTERVAL)
        self.log('hotkey polling 线程退出')

    def _check_space_combo(self, states):
        ctrl = any(states.get(c) for c in CONTROL_CODES)
        alt = any(states.get(c) for c in OPTION_CODES)
        if alt and self.summon_mode == 'alt_space':
            self._fire('summon')
        elif ctrl and self.summon_mode == 'ctrl_space':
            self._fire('summon')
        elif alt and self.detail_mode == 'alt_space':
            self._fire('detail')
        elif ctrl and self.detail_mode == 'ctrl_space':
            self._fire('detail')

    def stop(self):
        self._space_down = False
        self._poll_stop.set()
        if self._poll_thread is not None:
            try:
                self._poll_thread.join(timeout=1.0)
            except Exception:
                pass
            self._poll_thread = None
        try:
            if self._monitor is not None:
                from AppKit import NSEvent
                NSEvent.removeMonitor_(self._monitor)
        except Exception as e:
            self.log('hotkey monitor 移除失败：%r' % (e,))
        finally:
            self._monitor = None

    def set_modes(self, summon=None, detail=None):
        if summon is not None:
            self.summon_mode = str(summon or 'double_ctrl')
        if detail is not None:
            self.detail_mode = str(detail or 'double_alt')
        self.log('hotkey modes: summon=%s detail=%s' % (self.summon_mode, self.detail_mode))
        return {'ok': True, 'trusted': self._trusted, 'monitor': self._monitor is not None,
                'polling': self._polling()}

    def _ax_trusted(self):
        """读辅助功能信任状态。

        打包后 `import ApplicationServices` 在部分 PyInstaller/pyobjc 组合里
        会 ModuleNotFoundError，但同一个框架用 ctypes 依然能调，且不会因为
        一个 Python 包装层缺失就把设置页永久显示成「未授权」。
        """
        try:
            fw = ctypes.CDLL(
                '/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
            fw.AXIsProcessTrusted.restype = ctypes.c_bool
            return bool(fw.AXIsProcessTrusted())
        except Exception:
            return bool(self._trusted)

    def status(self):
        # 用户可能刚在系统设置里把 Memex 勾上；每次查询都重新读一次，
        # 不要拿启动时那一次 False 一直骗界面。
        self._trusted = self._ax_trusted()
        return {
            'ok': True,
            'trusted': bool(self._trusted),
            'need_ax': False,
            'monitor': self._monitor is not None,
            'polling': self._polling(),
            'summon': self.summon_mode,
            'detail': self.detail_mode,
        }

    def request_permission(self):
        """主动弹系统「辅助功能」授权框；已授权则直接返回 True。"""
        try:
            from ApplicationServices import (
                AXIsProcessTrusted,
                AXIsProcessTrustedWithOptions,
                kAXTrustedCheckOptionPrompt,
            )
            self._trusted = bool(AXIsProcessTrusted())
            if not self._trusted:
                # 每次点按钮都允许再弹一次：用户可能上次点了「稍后」。
                AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
            self.log('accessibility prompt trusted=%r' % (self._trusted,))
            return bool(self._trusted)
        except Exception as e:
            # 包装层缺失时仍然返回真实信任状态；系统设置页由调用方打开。
            self._trusted = self._ax_trusted()
            self.log('辅助功能授权弹窗失败（改用 ctypes 读状态 trusted=%r）：%r' % (
                self._trusted, e))
            return bool(self._trusted)

    # ------------------------------------------------ 权限
    def _request_permission(self):
        if not self._permission_prompted:
            self._permission_prompted = True
            self.request_permission()

    # ------------------------------------------------ 事件
    def _on_event(self, event):
        try:
            from AppKit import NSEventTypeFlagsChanged, NSEventTypeKeyDown
            etype = event.type()
            if etype == NSEventTypeFlagsChanged:
                code = int(event.keyCode())
                flags = int(event.modifierFlags())
                if code in CONTROL_CODES:
                    self._modifier(code, bool(flags & (1 << 18)), time.monotonic())
                elif code in OPTION_CODES:
                    self._modifier(code, bool(flags & (1 << 19)), time.monotonic())
            elif etype == NSEventTypeKeyDown:
                if int(event.keyCode()) != SPACE_CODE:
                    return
                flags = int(event.modifierFlags())
                ctrl = bool(flags & (1 << 18))
                alt = bool(flags & (1 << 19))
                if ctrl and self.summon_mode == 'ctrl_space':
                    self._fire('summon')
                elif alt and self.summon_mode == 'alt_space':
                    self._fire('summon')
                elif ctrl and self.detail_mode == 'ctrl_space':
                    self._fire('detail')
                elif alt and self.detail_mode == 'alt_space':
                    self._fire('detail')
        except Exception as e:
            self.log('hotkey event 处理失败：%r' % (e,))

    def _modifier(self, code, down, now, kcount=None):
        st = self._state.setdefault(
            code, {'down': False, 'press': 0.0, 'release': 0.0, 'kcount': None})
        if down and not st['down']:
            st['down'] = True
            # 第一次抬起后，第二次按下必须落在 DOUBLE_GAP 内
            gap_rel = (now - st['release']) if st['release'] else -1.0
            gap_press = (now - st['press']) if st['press'] else -1.0
            # 两次 Ctrl 之间如果按过字母键（Ctrl+A / Ctrl+C 连按），不算双击。
            # 轮询只看得到修饰键，没有这一步的话「Ctrl+A、Ctrl+A」必然误触。
            keys_between = None
            if kcount is not None and st['kcount'] is not None:
                keys_between = kcount - st['kcount']
            combo_used = bool(keys_between)   # None / 0 都按「没按过」处理
            if st['press'] and st['release'] and gap_rel <= DOUBLE_GAP \
                    and gap_press <= DOUBLE_GAP * 2 and not combo_used:
                st['press'] = 0.0
                st['kcount'] = kcount
                self.log('double modifier detected: code=%s gap=%.3f press_gap=%.3f mode=%s/%s' % (
                    code, gap_rel, gap_press, self.summon_mode, self.detail_mode))
                self._fire_for_modifier(code)
            else:
                if combo_used:
                    # 中间夹了别的键：把它当成「一次性组合键」，直接重新开始计数。
                    st['release'] = 0.0
                st['press'] = now
                st['kcount'] = kcount
                self.log('modifier down: code=%s gap=%.3f press_gap=%.3f combo=%r mode=%s/%s' % (
                    code, gap_rel, gap_press, keys_between, self.summon_mode, self.detail_mode))
        elif (not down) and st['down']:
            st['down'] = False
            st['release'] = now
            self.log('modifier up: code=%s' % (code,))

    def _fire_for_modifier(self, code):
        if code in CONTROL_CODES:
            if self.summon_mode == 'double_ctrl':
                self._fire('summon')
            elif self.detail_mode == 'double_ctrl':
                self._fire('detail')
        elif code in OPTION_CODES:
            if self.summon_mode == 'double_alt':
                self._fire('summon')
            elif self.detail_mode == 'double_alt':
                self._fire('detail')

    def _fire(self, which):
        now = time.monotonic()
        if now - self._last_fire.get(which, 0.0) < FIRE_COOLDOWN:
            self.log('hotkey fire suppressed (cooldown): %s' % (which,))
            return
        self._last_fire[which] = now
        self.log('hotkey fire: %s' % (which,))
        cb = self.on_summon if which == 'summon' else self.on_detail
        try:
            # 轮询线程不是主线程；窗口 show/activate 必须回主线程，
            # 否则 macOS 会卡住或直接忽略。本来就在主线程（测试、旧事件路径）
            # 时直接调用，避免 AppHelper 在测试里排进无人消费的 runloop 队列。
            if threading.current_thread() is threading.main_thread():
                cb()
                return
            from PyObjCTools import AppHelper
            AppHelper.callAfter(cb)
        except Exception:
            try:
                cb()
            except Exception as e:
                self.log('hotkey 回调失败：%r' % (e,))
