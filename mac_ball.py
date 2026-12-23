"""macOS 悬浮球：原生透明 NSWindow 画 assets/ball.png。

Windows 版是 WinForms 透明分层窗（floating_ball.py）；macOS 没有 WinForms，
这里用同一份 ball.png + 同一份右键菜单文案（floating_ball.ball_labels()），
交互对齐 Windows 版：
  - 左键单击：快搜窗没开就开（和双击 Ctrl 走同一个 show_quick），已显示就收起；
  - 按住拖动：移动球的位置，松手把坐标写回 settings（floating_ball_x/y）；
  - 右键：唤出快搜 / 详细搜索 / 屏幕截图 / 聚合翻译 / 设置 / 隐藏悬浮球；
  - 透明像素不接点击（按 PNG alpha 做 hitTest，和 Windows 的 Region 剪影一致）。

所有 AppKit 调用都必须在主线程；本模块只被 app_mac 在主线程/AppHelper.callAfter
里调用。任何异常只记日志，不弹窗、不拖垮主线程。
"""

import os
import sys

_state = {
    'window': None,
    'view': None,
    'target': None,
    'host': None,
    'size': 56.0,
    'alpha': None,   # (w, h, rows) 每行 bytes，alpha 值
}


def _log(msg):
    try:
        import app_mac
        app_mac._log('[ball] ' + str(msg))
    except Exception:
        try:
            sys.stderr.write('[ball] %s\n' % msg)
        except Exception:
            pass


def _ball_png_path():
    try:
        import floating_ball
        p = floating_ball._ball_png_path()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, getattr(sys, '_MEIPASS', '') or ''):
        p = os.path.join(base, 'assets', 'ball.png')
        if os.path.exists(p):
            return p
    return ''


def _load_alpha(path):
    """读 PNG 的 alpha 网格，给 hitTest 判断「点到透明像素」用。"""
    try:
        from PIL import Image
        im = Image.open(path).convert('RGBA')
        w, h = im.size
        a = im.getchannel('A')
        rows = []
        for y in range(h):
            rows.append(bytes(a.crop((0, y, w, y + 1)).tobytes()))
        return (w, h, rows)
    except Exception as e:
        _log('读 ball.png alpha 失败：%r' % (e,))
        return None


def _build_classes():
    """延迟创建 PyObjC 子类（Windows 单测 import 本模块时不会碰 AppKit）。"""
    import objc
    from AppKit import NSView, NSObject, NSMenu, NSMenuItem

    class BallView(NSView):
        def isOpaque(self):
            return False

        def acceptsFirstMouse_(self, event):
            return True

        def drawRect_(self, rect):
            host = getattr(self, '_host', None)
            img = getattr(host, '_ball_img', None) if host is not None else None
            if img is None:
                return
            b = self.bounds()
            from Foundation import NSMakeRect
            img.drawInRect_fromRect_operation_fraction_(
                b, NSMakeRect(0, 0, 0, 0), 2, 1.0)  # 2 = NSCompositingOperationSourceOver

        def hitTest_(self, point):
            try:
                p = self.convertPoint_fromView_(point, self.superview())
                grid = _state.get('alpha')
                if grid:
                    w, h, rows = grid
                    b = self.bounds()
                    bw = max(1.0, float(b.size.width))
                    bh = max(1.0, float(b.size.height))
                    ix = int(p.x / bw * w)
                    iy = h - 1 - int(p.y / bh * h)
                    if ix < 0 or ix >= w or iy < 0 or iy >= h:
                        return None
                    if rows[iy][ix] < 40:
                        return None
            except Exception:
                pass
            return self

        def mouseDown_(self, event):
            from AppKit import NSEvent
            try:
                self._drag_start = NSEvent.mouseLocation()
                self._win_start = self.window().frame().origin
                self._dragging = False
                self._drag_ok = True
            except Exception as e:
                _log('mouseDown 异常：%r' % (e,))
                self._drag_ok = False

        def mouseDragged_(self, event):
            try:
                if not getattr(self, '_drag_ok', False):
                    return
                from AppKit import NSEvent
                from Foundation import NSMakePoint
                cur = NSEvent.mouseLocation()
                dx = cur.x - self._drag_start.x
                dy = cur.y - self._drag_start.y
                if not self._dragging and (abs(dx) + abs(dy)) > 3:
                    self._dragging = True
                if self._dragging:
                    self.window().setFrameOrigin_(NSMakePoint(
                        self._win_start.x + dx, self._win_start.y + dy))
            except Exception as e:
                _log('mouseDragged 异常：%r' % (e,))

        def mouseUp_(self, event):
            host = getattr(self, '_host', None)
            try:
                dragging = bool(getattr(self, '_dragging', False))
                self._drag_ok = False
                if dragging:
                    o = self.window().frame().origin
                    if host is not None:
                        host.on_ball_pos(float(o.x), float(o.y))
                else:
                    if host is not None:
                        host.on_ball_action('search')
            except Exception as e:
                _log('mouseUp 异常：%r' % (e,))

        def _build_menu(self):
            host = getattr(self, '_host', None)
            if host is None:
                return None
            labels = host.ball_labels()
            menu = NSMenu.alloc().init()
            menu.setAutoenablesItems_(False)
            items = [
                ('search', labels.get('search', 'Search')),
                ('detail', labels.get('detail', 'Detail')),
                ('snip', labels.get('snip', 'Screenshot')),
                None,
                ('translate', labels.get('translate', 'Translate')),
                None,
                ('settings', labels.get('settings', 'Settings')),
                ('hide', labels.get('hide', 'Hide')),
            ]
            target = host.ball_menu_target()
            for it in items:
                if it is None:
                    menu.addItem_(NSMenuItem.separatorItem())
                    continue
                key, title = it
                mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                    title, b'act:', '')
                mi.setTarget_(target)
                mi.setTag_(host.ball_action_tag(key))
                menu.addItem_(mi)
            return menu

        def menuForEvent_(self, event):
            """右键菜单：系统右键 / Ctrl-click 会先来问这里。"""
            try:
                _log('menuForEvent 进入')
                menu = self._build_menu()
                if menu is not None:
                    _log('右键菜单已构建（%d 项）' % len(menu.itemArray()))
                return menu
            except Exception as e:
                _log('右键菜单异常：%r' % (e,))
                return None

        def rightMouseDown_(self, event):
            """无焦点/不激活的悬浮窗直接手动弹菜单，避免默认派发丢事件。"""
            try:
                _log('rightMouseDown 进入')
                menu = self._build_menu()
                if menu is None:
                    return
                log_len = len(menu.itemArray())
                _log('右键菜单弹出（%d 项）' % log_len)
                NSMenu.popUpContextMenu_withEvent_forView_(menu, event, self)
            except Exception as e:
                _log('右键菜单异常：%r' % (e,))

    class BallMenuTarget(NSObject):
        def initWithHost_(self, host):
            self = objc.super(BallMenuTarget, self).init()
            if self is None:
                return None
            self._host = host
            return self

        def act_(self, sender):
            try:
                host = getattr(self, '_host', None)
                if host is not None:
                    host.on_ball_action(host.ball_action_key(sender.tag()))
            except Exception as e:
                _log('菜单动作异常：%r' % (e,))

    return BallView, BallMenuTarget


def _screen_info():
    from AppKit import NSScreen
    scr = NSScreen.mainScreen()
    if scr is None:
        return None
    f = scr.frame()
    vf = scr.visibleFrame()
    return f, vf


def show_ball(host, x=None, y=None, size=56.0):
    """创建（首次）或显示悬浮球。必须主线程调用。"""
    try:
        from AppKit import (
            NSWindow, NSColor, NSImage, NSWindowStyleMaskBorderless,
            NSBackingStoreBuffered,
        )
        from Foundation import NSMakeRect, NSMakePoint
    except Exception as e:
        _log('导入 AppKit 失败：%r' % (e,))
        return False
    if sys.platform != 'darwin':
        return False
    sinfo = _screen_info()
    if sinfo is None:
        _log('无显示器，跳过悬浮球')
        return False
    screen_f, vf = sinfo
    s = float(size or 56.0)
    _state['size'] = s
    try:
        x = float(x) if x is not None else None
        y = float(y) if y is not None else None
    except Exception:
        x = y = None
    # 坐标默认（0,0）或越界时 → 贴屏幕右边、垂直居中偏下
    if not x or not y or abs(x) < 1 or abs(y) < 1:
        x = float(vf.origin.x + vf.size.width - s - 10)
        y = float(vf.origin.y + vf.size.height * 0.42)
    # 夹回可见区域，防止换显示器后球跑丢
    minx = float(vf.origin.x)
    miny = float(vf.origin.y)
    maxx = float(vf.origin.x + vf.size.width - s)
    maxy = float(vf.origin.y + vf.size.height - s)
    x = max(minx, min(maxx, x))
    y = max(miny, min(maxy, y))

    win = _state.get('window')
    if win is None:
        try:
            BallView, BallMenuTarget = _build_classes()
            win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                NSMakeRect(x, y, s, s),
                NSWindowStyleMaskBorderless,
                NSBackingStoreBuffered,
                False,
            )
            win.setOpaque_(False)
            win.setBackgroundColor_(NSColor.clearColor())
            win.setHasShadow_(False)
            win.setLevel_(25)  # NSStatusWindowLevel：盖过普通窗口，右键菜单(101)仍在其上
            win.setHidesOnDeactivate_(False)
            win.setReleasedWhenClosed_(False)
            # 所有空间可见、不参与 Cmd+Tab 轮换、全屏应用上也能浮着
            try:
                win.setCollectionBehavior_(1 | 16 | 64 | 256)
            except Exception:
                pass
            view = BallView.alloc().initWithFrame_(NSMakeRect(0, 0, s, s))
            view._host = host
            win.setContentView_(view)
            _state['window'] = win
            _state['view'] = view
            _state['target'] = BallMenuTarget.alloc().initWithHost_(host)
            _state['host'] = host
        except Exception as e:
            _log('创建悬浮球窗口失败：%r' % (e,))
            return False
    else:
        _state['host'] = host
        try:
            _state['target'].setHost_(host) if hasattr(_state['target'], 'setHost_') else None
        except Exception:
            pass

    # 加载图标 + alpha 剪影
    p = _ball_png_path()
    img = None
    if p:
        img = NSImage.alloc().initWithContentsOfFile_(p)
    if img is None and win is not None:
        _log('找不到 ball.png（%r），用兜底圆形' % (p,))
    host._ball_img = img
    if _state.get('alpha') is None and p:
        _state['alpha'] = _load_alpha(p)

    try:
        win.setFrame_display_(NSMakeRect(x, y, s, s), True)
        win.orderFrontRegardless()
        try:
            from AppKit import NSApp
            NSApp.activateIgnoringOtherApps_(True)
        except Exception:
            pass
        _log('悬浮球已显示 %.0f,%.0f %.0fpx' % (x, y, s))
        return True
    except Exception as e:
        _log('显示悬浮球失败：%r' % (e,))
        return False


def hide_ball():
    win = _state.get('window')
    if win is None:
        return False
    try:
        win.orderOut_(None)
        _log('悬浮球已隐藏')
        return True
    except Exception as e:
        _log('隐藏悬浮球失败：%r' % (e,))
        return False


def is_visible():
    win = _state.get('window')
    try:
        return bool(win is not None and win.isVisible())
    except Exception:
        return False


def move_ball(x, y):
    win = _state.get('window')
    if win is None:
        return False
    try:
        from Foundation import NSMakePoint
        win.setFrameOrigin_(NSMakePoint(float(x), float(y)))
        return True
    except Exception as e:
        _log('移动悬浮球失败：%r' % (e,))
        return False


def ball_origin():
    win = _state.get('window')
    if win is None:
        return None
    try:
        o = win.frame().origin
        return (float(o.x), float(o.y))
    except Exception:
        return None