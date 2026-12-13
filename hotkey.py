#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""hotkey.py — 全局「双击 Ctrl」热键（纯 ctypes，不引第三方库）

为什么不用 RegisterHotKey：那个 API 只认「修饰键 + 主键」的固定组合，
双击同一个键不在它的表达能力里。所以这里挂 WH_KEYBOARD_LL 低级键盘钩子，
自己判断「两次干净的 Ctrl 抬起」。

代价是钩子必须在 LowLevelHooksTimeout（默认 300ms）内返回，否则系统会把钩子
静默摘掉——所以回调里只做时间戳比较，真正的活儿（显示窗口）丢进队列由另一个线程做。

「干净」的定义：从按下 Ctrl 到抬起之间，没有按过任何别的键。
否则 Ctrl+C、Ctrl+V 之后紧跟一次单击 Ctrl 就会被误判成双击。
打字打断时把上一次的计时清零，这样「Ctrl、Ctrl+C、Ctrl」不会连成一次双击。
"""
import plat.win  # noqa: F401  ← 第 382 项：非 Windows 上给 ctypes 补 Win32 占位，
# 让模块「能 import」；功能本身仍要靠 P3~P5 的真实现，现在调用等于空转。
import ctypes
import ctypes.wintypes as wt
import queue
import threading
import time

# 第 277 项：热键埋点。低级键盘钩子被杀软拦掉时只会静默 return None。
try:
    import feature_metrics as _metrics
except Exception:                                     # pragma: no cover
    _metrics = None


# 第 564 项：程序自己模拟的 Alt/Ctrl 轻点（抢前台用的「Alt 解锁」）会被自己的
# 低级键盘钩子当成真按键。开机后前台被通知区占着时，抢前台会连着失败 → 连补两下
# Alt → 钩子判成「双击 Alt」→ 详情页自己弹出来；show_main 再抢前台失败、再补 Alt，
# 于是连弹三次（debug.log 15:01:40/41/42 三条 detail hotkey 就是这么来的）。
# 注入前调一下 `self_key_inject()`，钩子在随后这小段时间里**不认带「模拟」标记的按键**
# （LLKHF_INJECTED=0x10）。真实的物理按键不带这个标记，双击热键照常可用；
# 别的软件模拟的按键也只是在这 0.6 秒内不参与双击计数。
_INJECT_IGNORE_SEC = 0.6
_ignore_injected_until = 0.0


def self_key_inject(seconds=_INJECT_IGNORE_SEC):
    """接下来的 seconds 秒内，本钩子忽略「模拟按键」。自己 keybd_event/SendInput 之前调。"""
    global _ignore_injected_until
    _ignore_injected_until = time.monotonic() + max(0.0, float(seconds))


def _is_own_inject(kb, now):
    return bool(kb.flags & 0x10) and now < _ignore_injected_until


def _hk(status, mode=None, err=''):
    if _metrics is None:
        return
    try:
        _metrics.add('hotkey', status, sub=str(mode or '')[:12], err=str(err)[:120])
    except Exception:
        pass

WH_KEYBOARD_LL = 13
WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101
WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0104, 0x0105
VK_CONTROL, VK_LCONTROL, VK_RCONTROL = 0x11, 0xA2, 0xA3
VK_SPACE = 0x20
VK_MENU, VK_LMENU, VK_RMENU = 0x12, 0xA4, 0xA5
HC_ACTION = 0

# ---- 自定义组合键（第 454 项）------------------------------------------
# 老三种模式靠低级键盘钩子自己判断；自定义组合键交给 RegisterHotKey：
# 被别的程序占用时能当场失败并报出来（钩子方案只能静默无反应），
# 也不占 WH_KEYBOARD_LL 那 300ms 的预算。
# 限制：必须「修饰键 + 一个主键」，且不能是系统保留的组合。
CHORD_PREFIX = 'chord:'
MOD_ALT, MOD_CTRL, MOD_SHIFT, MOD_WIN = 0x0001, 0x0002, 0x0004, 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
HOTKEY_ID = 0xB10F                       # 进程内唯一即可，取个不会和别的模块撞的数
# 第 456 项：动作快捷键只留屏幕截图一个 id，仍留足间隔不撞别的模块
HOTKEY_ID_ACTIONS = {'snip': 0xB120}
ERR_HOTKEY_ALREADY_REGISTERED = 1409     # ERROR_HOTKEY_ALREADY_REGISTERED

_MODS = {'ctrl': MOD_CTRL, 'control': MOD_CTRL, 'alt': MOD_ALT,
         'shift': MOD_SHIFT, 'win': MOD_WIN, 'meta': MOD_WIN, 'super': MOD_WIN}
_MOD_CANON = [(MOD_CTRL, 'Ctrl'), (MOD_ALT, 'Alt'), (MOD_SHIFT, 'Shift'), (MOD_WIN, 'Win')]
_KEYS = {
    'space': ('Space', 0x20), 'enter': ('Enter', 0x0D), 'return': ('Enter', 0x0D),
    'tab': ('Tab', 0x09), 'esc': ('Esc', 0x1B), 'escape': ('Esc', 0x1B),
    'backspace': ('Backspace', 0x08), 'delete': ('Delete', 0x2E), 'del': ('Delete', 0x2E),
    'insert': ('Insert', 0x2D), 'ins': ('Insert', 0x2D),
    'home': ('Home', 0x24), 'end': ('End', 0x23),
    'pageup': ('PageUp', 0x21), 'pagedown': ('PageDown', 0x22),
    'up': ('Up', 0x26), 'down': ('Down', 0x28), 'left': ('Left', 0x25), 'right': ('Right', 0x27),
    ',': (',', 0xBC), '.': ('.', 0xBE), '/': ('/', 0xBF), ';': (';', 0xBA),
    "'": ("'", 0xDE), '[': ('[', 0xDB), ']': (']', 0xDD), '\\': ('\\', 0xDC),
    '-': ('-', 0xBD), '=': ('=', 0xBB), '`': ('`', 0xC0),
}
# 系统保留 / 抢了会出事的组合：注册前就拒掉，别等系统答应一半
_RESERVED = {'Ctrl+Alt+Delete', 'Ctrl+Shift+Esc', 'Ctrl+Esc', 'Alt+Tab',
             'Alt+Esc', 'Alt+F4', 'Alt+Space', 'Win+L'}

LAST_ERROR = ''      # 最近一次 start 失败原因，给设置页回显用

# 预设的几种唤出方式。快搜窗默认 double_ctrl，详细搜索默认 double_alt；
# 两处设置各存一个字段，后端注册前会拒绝两边填成同一个。
PRESET_MODES = ('double_ctrl', 'double_alt', 'alt_space', 'ctrl_space')


def is_chord(mode):
    return str(mode or '').strip().lower().startswith(CHORD_PREFIX)


def normalize_mode(mode, default='double_ctrl'):
    """把 settings 里的唤出方式归一化：预设原样返回，chord 归一化成规范写法。

    未知值不抛错，回 default —— 手改 settings.json 写了个垃圾值时，
    程序仍应有一个能用的唤出键，而不是整个功能静默消失。
    """
    m = str(mode or '').strip()
    if m in PRESET_MODES:
        return m
    if m.lower().startswith(CHORD_PREFIX):
        try:
            return CHORD_PREFIX + parse_chord(m)[0]
        except ValueError:
            return default
    return default


def parse_chord(spec):
    """'chord:Ctrl+Alt+M' → ('Ctrl+Alt+M', mods, vk)。不合法抛 ValueError(code)。

    只认「修饰键 + 一个主键」：Ctrl/Alt/Shift/Win、A-Z、0-9、F1-F24、常用功能键与标点。
    Shift 单独带字母等于抢大写输入，所以必须至少带 Ctrl / Alt / Win 之一。
    """
    s = str(spec or '').strip()
    if s.lower().startswith(CHORD_PREFIX):
        s = s[len(CHORD_PREFIX):]
    parts = [p.strip() for p in s.split('+')]
    if not s or any(not p for p in parts):
        raise ValueError('bad-chord')
    mods, key = 0, None
    for p in parts:
        low = p.lower()
        if low in _MODS:
            mods |= _MODS[low]
            continue
        if key is not None:
            raise ValueError('too-many-keys')
        if len(low) == 1 and low.isascii() and (low.isalpha() or low.isdigit()):
            key = (low.upper(), ord(low.upper()))
        elif low in _KEYS:
            key = _KEYS[low]
        elif low.startswith('f') and low[1:].isdigit() and 1 <= int(low[1:]) <= 24:
            n = int(low[1:])
            key = ('F%d' % n, 0x70 + n - 1)
        else:
            raise ValueError('bad-key')
    if key is None:
        raise ValueError('no-key')
    if mods == 0:
        raise ValueError('need-modifier')
    if not (mods & (MOD_CTRL | MOD_ALT | MOD_WIN)):
        raise ValueError('need-ctrl-alt')
    canon = '+'.join([n for bit, n in _MOD_CANON if mods & bit] + [key[0]])
    if canon in _RESERVED:
        raise ValueError('reserved')
    return canon, mods, key[1]


def pretty_chord(spec):
    """给界面/日志用的可读写法：'chord:Ctrl+Alt+M' → 'Ctrl + Alt + M'。"""
    s = str(spec or '').strip()
    if s.lower().startswith(CHORD_PREFIX):
        s = s[len(CHORD_PREFIX):]
    return s.replace('+', ' + ')


ACTION_KEYS = ('snip',)


def normalize_actions(raw):
    """第 456 项：把 settings 里的 hotkey_actions 归一化成 {'snip': 'chord:...'}。

    非 dict 抛 ValueError('bad-actions')；只认屏幕截图一个动作，
    snip_ocr / snip_tr 等旧键忽略并在保存时自然清掉；
    空串 / 缺省表示不设置，不写进结果。
    """
    if not isinstance(raw, dict):
        raise ValueError('bad-actions')
    out = {}
    for k in ACTION_KEYS:
        v = str(raw.get(k) or '').strip()
        if not v:
            continue
        try:
            out[k] = CHORD_PREFIX + parse_chord(v)[0]
        except ValueError as e:
            raise ValueError('%s:%s' % (k, e))
    return out


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [('vkCode', wt.DWORD), ('scanCode', wt.DWORD), ('flags', wt.DWORD),
                ('time', wt.DWORD), ('dwExtraInfo', ctypes.c_size_t)]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)

if hasattr(ctypes, 'WinDLL'):
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    # 64 位下 HHOOK / HMODULE 是指针：不声明 restype 会被截成 int32，
    # 后面 UnhookWindowsHookEx 拿到一个坏句柄，钩子就永远留在系统里。
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wt.DWORD]
    user32.SetWindowsHookExW.restype = ctypes.c_void_p
    user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM]
    user32.CallNextHookEx.restype = ctypes.c_ssize_t
    user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
    user32.UnhookWindowsHookEx.restype = wt.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), ctypes.c_void_p, wt.UINT, wt.UINT]
    user32.GetMessageW.restype = wt.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.restype = ctypes.c_ssize_t
    # 第 454 项：自定义组合键走 RegisterHotKey（hwnd=NULL → WM_HOTKEY 投到本线程队列），
    # 注销必须由注册它的同一个线程做，所以 stop() 走 PostThreadMessageW(WM_QUIT) 让它自己收尾。
    user32.RegisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int, wt.UINT, wt.UINT]
    user32.RegisterHotKey.restype = wt.BOOL
    user32.UnregisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.UnregisterHotKey.restype = wt.BOOL
    user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.PostThreadMessageW.restype = wt.BOOL
    kernel32.GetCurrentThreadId.restype = wt.DWORD
    kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    kernel32.GetModuleHandleW.restype = ctypes.c_void_p
else:                                    # 非 Windows：导入即可，start() 会直接返回 None
    user32 = kernel32 = None


class GlobalHotkey:
    """启动后常驻：全局热键 → callback()。

    支持四种唤出模式：
    - 'double_ctrl': 双击 Ctrl（快搜窗默认）
    - 'double_alt': 双击 Alt（详细搜索默认）
    - 'alt_space': Alt + Space（拦截系统菜单）
    - 'ctrl_space': Ctrl + Space

    双击 Alt 比双击 Ctrl 多一个坑：Windows 把「轻点 Alt」当成激活菜单。
    这里**不再吞掉 Alt 抬起**：低级钩子只拦抬起、不拦按下，会让豆包等
    客户端以为 Alt 一直按着（按 A 就触发 Alt+A 快捷键）。菜单可能闪一下，
    但不会污染全局修饰键状态；长按 Alt、Alt+Tab、Alt+F4 也照常放行。
    """

    def __init__(self, callback, mode='double_ctrl', gap=0.5, cooldown=0.35, tap_max=0.4):
        self.callback = callback
        self.mode = mode or 'double_ctrl'
        self.gap = gap
        self.cooldown = cooldown
        self.tap_max = tap_max
        self._q = queue.SimpleQueue()
        self._hook = None
        self._proc = None                  # 必须留引用：回调对象被回收后系统会崩
        self._tid = 0                      # 第 454 项：stop 时用它 PostThreadMessageW(WM_QUIT) 收线程
        self._state = {'ctrl': False, 'alt': False, 'dirty': False,
                       'last': 0.0, 'fired': 0.0, 'alt_down': 0.0}
        self.ok = False
        self.error = ''

    def set_mode(self, mode):
        self.mode = mode or 'double_ctrl'
        self._state = {'ctrl': False, 'alt': False, 'dirty': False,
                       'last': 0.0, 'fired': 0.0, 'alt_down': 0.0}

    def _double_alt_key(self, vk, wParam, now):
        """双击 Alt 的状态机；返回 True 表示这个按键要吞掉（只吞干净轻点的抬起）。

        单独拆出来是为了能在测试里用假时间戳跑，不用真装钩子、真按键。
        """
        st = self._state
        if vk in (VK_MENU, VK_LMENU, VK_RMENU):
            if wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                if not st['alt']:
                    st['alt'] = True
                    st['dirty'] = False
                    st['alt_down'] = now
            elif wParam in (WM_KEYUP, WM_SYSKEYUP) and st['alt']:
                st['alt'] = False
                clean = not st['dirty']
                quick = 0 <= now - st['alt_down'] <= self.tap_max
                if clean and quick:
                    # 只记状态、触发双击；绝不吞抬起，否则别的客户端会以为
                    # Alt 一直按着（豆包按 A 就触发 Alt+A）。
                    if 0 < now - st['last'] <= self.gap:
                        st['last'] = 0.0
                        if now - st['fired'] > self.cooldown:
                            st['fired'] = now
                            self._q.put(1)
                    else:
                        st['last'] = now
                    return False
                st['last'] = 0.0
        elif wParam in (WM_KEYDOWN, WM_SYSKEYDOWN) and st['alt']:
            st['dirty'] = True
        return False

    # ---- 钩子回调（必须在 1ms 级返回） ----
    def _on_key(self, nCode, wParam, lParam):
        try:
            if nCode == HC_ACTION:
                kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = kb.vkCode
                st = self._state
                now = time.monotonic()
                mode = self.mode

                if mode in ('double_ctrl', 'double_alt') and _is_own_inject(kb, now):
                    # 第 564 项：自己模拟的 Alt/Ctrl 轻点不参与双击判定，也不改状态机
                    return user32.CallNextHookEx(None, nCode, wParam, lParam)

                if mode == 'alt_space':
                    # Alt+Space 检测
                    if vk == VK_SPACE and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        alt_down = bool(kb.flags & 0x20) or bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)
                        if alt_down:
                            if now - st['fired'] > self.cooldown:
                                st['fired'] = now
                                self._q.put(1)
                            return 1  # 拦截 Alt+Space，防止触发系统窗口菜单

                elif mode == 'ctrl_space':
                    # Ctrl+Space 检测
                    if vk == VK_SPACE and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        ctrl_down = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
                        if ctrl_down:
                            if now - st['fired'] > self.cooldown:
                                st['fired'] = now
                                self._q.put(1)
                            return 1  # 拦截 Ctrl+Space

                elif mode == 'double_alt':
                    if self._double_alt_key(vk, wParam, now):
                        return 1

                else:
                    # 默认 'double_ctrl'
                    if vk in (VK_CONTROL, VK_LCONTROL, VK_RCONTROL):
                        if wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                            if not st['ctrl']:
                                st['dirty'] = False
                            st['ctrl'] = True
                        elif wParam in (WM_KEYUP, WM_SYSKEYUP) and st['ctrl']:
                            st['ctrl'] = False
                            if st['dirty']:
                                st['last'] = 0.0          # 中间打过字，这一对不算
                            else:
                                if 0 < now - st['last'] <= self.gap:
                                    st['last'] = 0.0
                                    if now - st['fired'] > self.cooldown:
                                        st['fired'] = now
                                        self._q.put(1)
                                else:
                                    st['last'] = now
                    elif wParam in (WM_KEYDOWN, WM_SYSKEYDOWN) and st['ctrl']:
                        st['dirty'] = True
        except Exception:
            pass                          # 钩子里绝不能抛异常，否则整条输入链都会受影响
        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    def _run(self):
        """安装 + 泵消息必须在**同一个长期存活的线程**里。

        低级键盘钩子的回调由系统投递到「安装钩子的那个线程」的消息队列；
        安装线程一退出，钩子就静默失效（SetWindowsHookEx 当时仍然返回成功，
        所以要过一会儿按键没反应才发现）。最初把安装放在调用者线程、消息泵放子线程，
        在命令行里跑得好好的，一进 GUI 程序（安装线程是 pywebview 的一次性回调线程）
        就再也收不到事件。"""
        try:
            self._tid = kernel32.GetCurrentThreadId()
            self._proc = HOOKPROC(self._on_key)
            self._hook = user32.SetWindowsHookExW(
                WH_KEYBOARD_LL, self._proc, kernel32.GetModuleHandleW(None), 0)
        except Exception as e:
            self.error = f'{type(e).__name__}: {e}'
            self._ready.set()
            return
        if not self._hook:
            self.error = f'set-hook-failed ({ctypes.get_last_error()})'
            self._ready.set()
            return
        self.ok = True
        self._ready.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        self.ok = False

    def _consume(self):
        while True:
            self._q.get()
            try:
                self.callback()
            except Exception:
                import traceback
                traceback.print_exc()

    def start(self):
        if user32 is None:
            self.error = 'not-windows'
            _hk('fail', self.mode, 'not-windows')
            return None
        self._ready = threading.Event()
        threading.Thread(target=self._run, daemon=True, name='hk-hook').start()
        self._ready.wait(3.0)
        if not self.ok:
            # 第 277 项：装不上低级键盘钩子（被杀软拦、别的程序抢先）是静默失败，
            # 用户只会觉得「双击 Ctrl 没反应」。
            _hk('fail', self.mode, self.error or 'hook-failed')
            return None
        threading.Thread(target=self._consume, daemon=True, name='hk-fire').start()
        _hk('ok', self.mode)
        return self

    def stop(self):
        if self._hook:
            try:
                user32.UnhookWindowsHookEx(self._hook)
            except Exception:
                pass
            self._hook = None
        # 第 454 项：切换热键要能重建，把泵消息的线程一并收掉，否则每切一次多一个常驻线程
        if self._tid and user32 is not None:
            try:
                user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            except Exception:
                pass
            self._tid = 0
        self.ok = False


class ChordHotkey:
    """自定义组合键（第 454 项）：RegisterHotKey + 独立消息泵线程。

    mode 固定写成 'chord:Ctrl+Alt+M'，app_window 的轮询靠它判断"配置变了没"。
    与 GlobalHotkey 的差别：这里不装钩子，由系统保证独占；注册失败能立刻报错。
    """

    def __init__(self, callback, canon, mods, vk, hotkey_id=HOTKEY_ID):
        self.callback = callback
        self.canon = canon
        self.mode = CHORD_PREFIX + canon
        self._mods, self._vk = mods, vk
        self.hotkey_id = hotkey_id
        self._q = queue.SimpleQueue()
        self._tid = 0
        self._ready = threading.Event()
        self.ok = False
        self.error = ''

    def _run(self):
        global LAST_ERROR
        self._tid = kernel32.GetCurrentThreadId()
        try:
            ok = user32.RegisterHotKey(None, self.hotkey_id, self._mods | MOD_NOREPEAT, self._vk)
        except Exception as e:
            self.error = 'register-exc:%s' % e
            LAST_ERROR = self.error
            self._ready.set()
            return
        if not ok:
            err = ctypes.get_last_error()
            self.error = 'conflict' if err == ERR_HOTKEY_ALREADY_REGISTERED else 'register-failed(%s)' % err
            LAST_ERROR = self.error
            self._ready.set()
            return
        self.ok = True
        self._ready.set()
        msg = wt.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and int(msg.wParam) == self.hotkey_id:
                    self._q.put(1)
        finally:
            try:
                user32.UnregisterHotKey(None, self.hotkey_id)
            except Exception:
                pass
            self.ok = False

    def _consume(self):
        while True:
            self._q.get()
            try:
                self.callback()
            except Exception:
                import traceback
                traceback.print_exc()

    def start(self):
        if user32 is None:
            self.error = 'not-windows'
            _hk('fail', self.mode, self.error)
            return None
        threading.Thread(target=self._run, daemon=True, name='hk-chord').start()
        self._ready.wait(3.0)
        if not self.ok:
            _hk('fail', self.mode, self.error or 'register-failed')
            return None
        threading.Thread(target=self._consume, daemon=True, name='hk-fire').start()
        _hk('ok', self.mode)
        return self

    def stop(self):
        if self._tid and user32 is not None:
            try:
                user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            except Exception:
                pass
            self._tid = 0
        self.ok = False

    def set_mode(self, mode):
        """组合键不能就地改（要重新注册），由 app_window 重建对象。"""
        return None


DoubleCtrl = GlobalHotkey


def start_hotkey(callback, mode='double_ctrl', gap=0.5):
    """便捷入口：装好全局热键并返回句柄；装不上返回 None（调用方忽略即可，不影响其他功能）。

    mode 除了三种老模式，还接受 'chord:Ctrl+Alt+M' 这种自定义组合键（第 454 项）；
    组合键不合法时抛 ValueError，注册失败（被别的程序占了）返回 None 且 LAST_ERROR 有原因。
    """
    global LAST_ERROR
    LAST_ERROR = ''
    if is_chord(mode):
        try:
            canon, mods, vk = parse_chord(mode)
        except ValueError as e:
            LAST_ERROR = 'bad-chord:%s' % e
            _hk('fail', mode, LAST_ERROR)
            raise
        return ChordHotkey(callback, canon, mods, vk).start()
    return GlobalHotkey(callback, mode=mode, gap=gap).start()


def start_chord(callback, spec, hotkey_id=HOTKEY_ID):
    """第 456 项：给动作快捷键装一个独立组合键。

    spec 必须是 chord:...；hotkey_id 由调用方从 HOTKEY_ID_ACTIONS 取，互不重复。
    非法抛 ValueError；被占用返回 None，LAST_ERROR 写原因。
    """
    global LAST_ERROR
    LAST_ERROR = ''
    try:
        canon, mods, vk = parse_chord(spec)
    except ValueError as e:
        LAST_ERROR = 'bad-chord:%s' % e
        raise
    return ChordHotkey(callback, canon, mods, vk, hotkey_id=hotkey_id).start()
