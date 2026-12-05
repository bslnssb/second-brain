"""第 446 项：AI 要读文件时，弹一个像样的确认窗（照 Gety 的系统通知）。

Gety 的做法是右下角弹系统通知、上面直接有「允许 / 不允许」。做法上有两条路：
- Shell_NotifyIcon 气泡：系统只给一个「点我」的整块区域，塞不进两个按钮；
- 自己画一个置顶小窗：能有两个按钮、能显示倒计时，也不抢焦点。

这里走第二条：win32 原生小窗，pywin32 已有依赖，不开新坑。窗口在独立线程里
建、独立 PumpMessages，不占主线程；关掉设置页也能点。

设计约束（踩过的坑都在这）：
- 绝不能把主界面拽到前台 —— ShowWindow 用 SW_SHOWNOACTIVATE，不 SetForegroundWindow；
- 同一时刻可能有好几个请求，窗口往上摞（不重叠），关一个让一个；
- 超时自己点「不允许」，免得 brain 那边把线程悬着；
- 没有 pywin32 / 非 Windows 时 available() 为 False，调用方退回原来的设置页列表。
"""
import threading
import time

try:
    import win32api
    import win32con
    import win32gui
except Exception:                     # 没装 pywin32（极少见）或非 Windows
    win32api = win32con = win32gui = None

W, H = 404, 176
MARGIN = 12
GAP = 8

_WM_APP = win32con.WM_APP if win32con else 0x8000
WM_TICK = _WM_APP + 21

_CLASS = 'MemexAiAsk'
_ctx = {}                              # hwnd -> ctx
_live = []                             # 活着的 hwnd，用来算摞放位置
_lock = threading.Lock()
_class_ok = [False]
_class_lock = threading.Lock()


def available():
    return win32gui is not None


def show(pid, key_name, tool, query, client, timeout, on_decide):
    """弹一个确认窗。on_decide(pid, allow) 在用户点击/超时时调用（UI 线程里）。"""
    if not available():
        return False
    threading.Thread(target=_ui, args=(str(pid), str(key_name or ''), str(tool or ''),
                                       str(query or ''), str(client or ''),
                                       float(timeout or 45), on_decide),
                     daemon=True).start()
    return True


def _ensure_class():
    if _class_ok[0]:
        return True
    with _class_lock:
        if _class_ok[0]:
            return True
        try:
            wc = win32gui.WNDCLASS()
            wc.hInstance = win32api.GetModuleHandle(None)
            wc.lpszClassName = _CLASS
            wc.lpfnWndProc = _wndproc
            wc.hCursor = win32gui.LoadCursor(0, win32con.IDC_ARROW)
            wc.hbrBackground = win32gui.GetStockObject(win32con.WHITE_BRUSH)
            win32gui.RegisterClass(wc)
        except Exception:
            return False
        _class_ok[0] = True
    return True


def _font(size, bold=False):
    try:
        return win32gui.CreateFont(-size, 0, 0, 0,
                                   win32con.FW_SEMIBOLD if bold else win32con.FW_NORMAL,
                                   0, 0, 0, win32con.DEFAULT_CHARSET,
                                   win32con.OUT_DEFAULT_PRECIS, win32con.CLIP_DEFAULT_PRECIS,
                                   win32con.CLEARTYPE_QUALITY, win32con.DEFAULT_PITCH,
                                   'Microsoft YaHei')
    except Exception:
        return 0


def _work_area():
    try:
        r = ctypes_rect()
        win32gui.SystemParametersInfo(win32con.SPI_GETWORKAREA, 0, r, 0)
        return r[0], r[1], r[2], r[3]
    except Exception:
        return 0, 0, 1920, 1080


def ctypes_rect():
    import ctypes
    from ctypes import wintypes
    return wintypes.RECT()


def _ui(pid, key_name, tool, query, client, timeout, on_decide):
    if not _ensure_class():
        on_decide(pid, False)
        return
    deadline = time.time() + timeout
    ctx = {'pid': pid, 'allow': None, 'on_decide': on_decide, 'deadline': deadline,
           'key_name': key_name, 'tool': tool, 'query': query, 'client': client}
    try:
        left, top, right, bottom = _work_area()
        with _lock:
            idx = len(_live)
        x = right - W - MARGIN
        y = bottom - H - MARGIN - idx * (H + GAP)
        if y < top + MARGIN:
            y = top + MARGIN
        hwnd = win32gui.CreateWindowEx(
            win32con.WS_EX_TOPMOST | win32con.WS_EX_TOOLWINDOW,
            _CLASS, 'Memex', win32con.WS_POPUP,
            x, y, W, H, 0, 0, win32api.GetModuleHandle(None), None)
    except Exception:
        on_decide(pid, False)
        return
    if not hwnd:
        on_decide(pid, False)
        return
    _ctx[hwnd] = ctx
    ctx['hwnd'] = hwnd
    with _lock:
        _live.append(hwnd)
    f_title = _font(15, True)
    f_body = _font(12)
    f_small = _font(11)
    try:
        def child(cls, text, style, cx, cy, cw, ch, fid=0, font=0):
            h = win32gui.CreateWindow(cls, text, win32con.WS_CHILD | win32con.WS_VISIBLE | style,
                                      cx, cy, cw, ch, hwnd, fid,
                                      win32api.GetModuleHandle(None), None)
            if font:
                win32gui.SendMessage(h, win32con.WM_SETFONT, font, 1)
            return h

        child('STATIC', 'Memex 有 AI 想读你的文件', win32con.SS_LEFT, 16, 14, W - 32, 22, 0, f_title)
        line = ('密钥：' + (key_name or '未命名')) + ('   来源：' + client if client else '')
        child('STATIC', line, win32con.SS_LEFT | win32con.SS_ENDELLIPSIS, 16, 42, W - 32, 18, 0, f_small)
        what = ('工具：' + tool) + ('   关键词：' + query if query else '')
        child('STATIC', what, win32con.SS_LEFT | win32con.SS_ENDELLIPSIS, 16, 62, W - 32, 18, 0, f_small)
        child('STATIC', '允许后它只会拿到这次检索的结果，文件内容不会离开本机。',
              win32con.SS_LEFT | win32con.SS_ENDELLIPSIS, 16, 82, W - 32, 18, 0, f_small)
        ctx['tick'] = child('STATIC', '', win32con.SS_RIGHT, 16, 106, W - 32, 18, 0, f_small)
        child('BUTTON', '允许', win32con.BS_DEFPUSHBUTTON | win32con.WS_TABSTOP,
              W - 16 - 88 * 2 - 8, H - 16 - 32, 88, 32, 1, f_body)
        child('BUTTON', '不允许', win32con.BS_PUSHBUTTON | win32con.WS_TABSTOP,
              W - 16 - 88, H - 16 - 32, 88, 32, 2, f_body)
    except Exception:
        try:
            win32gui.DestroyWindow(hwnd)
        except Exception:
            pass
        on_decide(pid, False)
        return
    try:
        win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)
        win32gui.SetTimer(hwnd, 1, 300, None)
    except Exception:
        pass
    win32gui.PumpMessages()


def _finish(hwnd, allow):
    ctx = _ctx.get(hwnd)
    if not ctx or ctx.get('allow') is not None:
        return
    ctx['allow'] = bool(allow)
    try:
        win32gui.KillTimer(hwnd, 1)
    except Exception:
        pass
    try:
        win32gui.DestroyWindow(hwnd)
    except Exception:
        pass


def _wndproc(hwnd, msg, wparam, lparam):
    if msg == win32con.WM_COMMAND:
        cid = wparam & 0xFFFF
        if cid == 1:
            _finish(hwnd, True)
            return 0
        if cid == 2:
            _finish(hwnd, False)
            return 0
    elif msg == WM_TICK:
        ctx = _ctx.get(hwnd)
        if ctx:
            left = int(max(0, ctx['deadline'] - time.time()))
            try:
                win32gui.SetWindowText(ctx.get('tick') or 0, '%d 秒后自动拒绝' % left)
            except Exception:
                pass
            if left <= 0:
                _finish(hwnd, False)
        return 0
    elif msg == win32con.WM_CLOSE:
        _finish(hwnd, False)
        return 0
    elif msg == win32con.WM_DESTROY:
        ctx = _ctx.pop(hwnd, None)
        with _lock:
            try:
                _live.remove(hwnd)
            except ValueError:
                pass
        if ctx and ctx.get('allow') is None:
            ctx['allow'] = False
            cb = ctx.get('on_decide')
            if cb:
                try:
                    cb(ctx['pid'], False)
                except Exception:
                    pass
        elif ctx:
            cb = ctx.get('on_decide')
            if cb:
                try:
                    cb(ctx['pid'], bool(ctx.get('allow')))
                except Exception:
                    pass
        try:
            win32gui.PostQuitMessage(0)
        except Exception:
            pass
        return 0
    return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)
