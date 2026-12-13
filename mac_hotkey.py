# -*- coding: utf-8 -*-
"""macOS 全局双击修饰键（P6g）。

Windows 的 hotkey.py 依赖低级键盘钩子和 RegisterHotKey，macOS 没有对应实现。
这里用 AppKit 的全局事件监视器，只做 Memex 真正需要的手感：

    double_ctrl  双击 Control  → 唤出主窗并聚焦搜索
    double_alt   双击 Option   → 唤出主窗（详细搜索）

不安装辅助功能权限时，macOS 不会把全局按键交给应用，监视器拿不到事件；
start() 会主动弹一次系统授权提示，设置页也给出状态。
"""
from __future__ import annotations

import time
import traceback

CONTROL_CODES = (59, 62)      # 左 / 右 Control
OPTION_CODES = (58, 61)       # 左 / 右 Option
SPACE_CODE = 49

DOUBLE_GAP = 0.48             # 两次按下之间最长间隔
FIRE_COOLDOWN = 0.35


class MacHotkey:
    def __init__(self, on_summon, on_detail, log=None):
        self.on_summon = on_summon
        self.on_detail = on_detail
        self.log = log or (lambda _m: None)
        self.summon_mode = 'double_ctrl'
        self.detail_mode = 'double_alt'
        self._monitor = None
        self._state = {}
        self._last_fire = {'summon': 0.0, 'detail': 0.0}
        self._permission_prompted = False
        self._trusted = False

    # ------------------------------------------------ 生命周期
    def start(self, summon_mode='double_ctrl', detail_mode='double_alt'):
        self.summon_mode = str(summon_mode or 'double_ctrl')
        self.detail_mode = str(detail_mode or 'double_alt')
        self._request_permission()
        try:
            from AppKit import (
                NSEvent,
                NSEventMaskFlagsChanged,
                NSEventMaskKeyDown,
            )
            mask = int(NSEventMaskFlagsChanged) | int(NSEventMaskKeyDown)
            self._monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                mask, self._on_event)
            self.log('hotkey monitor installed: %r trusted=%r' % (self._monitor, self._trusted))
            return {'ok': self._monitor is not None, 'trusted': self._trusted}
        except Exception as e:
            self.log('hotkey monitor 安装失败：%r' % (e,))
            self.log(traceback.format_exc())
            return {'ok': False, 'trusted': self._trusted, 'err': str(e)}

    def stop(self):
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
        return {'ok': True, 'trusted': self._trusted, 'monitor': self._monitor is not None}

    def status(self):
        # 用户可能刚在系统设置里把 Memex 勾上；每次查询都重新读一次，
        # 不要拿启动时那一次 False 一直骗界面。
        try:
            from ApplicationServices import AXIsProcessTrusted
            self._trusted = bool(AXIsProcessTrusted())
        except Exception:
            pass
        return {
            'ok': True,
            'trusted': bool(self._trusted),
            'monitor': self._monitor is not None,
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
            self.log('辅助功能授权弹窗失败：%r' % (e,))
            return False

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

    def _modifier(self, code, down, now):
        st = self._state.setdefault(code, {'down': False, 'press': 0.0, 'release': 0.0})
        if down and not st['down']:
            st['down'] = True
            # 第一次抬起后，第二次按下必须落在 DOUBLE_GAP 内
            if st['press'] and st['release'] and (now - st['release']) <= DOUBLE_GAP \
                    and (now - st['press']) <= DOUBLE_GAP * 2:
                st['press'] = 0.0
                self._fire_for_modifier(code)
            else:
                st['press'] = now
        elif (not down) and st['down']:
            st['down'] = False
            st['release'] = now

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
            return
        self._last_fire[which] = now
        try:
            if which == 'summon':
                self.on_summon()
            else:
                self.on_detail()
        except Exception as e:
            self.log('hotkey 回调失败：%r' % (e,))
