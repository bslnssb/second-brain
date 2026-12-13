#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Memex · macOS 薄壳入口（P6b 第一步）。

这里**不是**把 Windows 的 app_window.py 搬过来：
- Windows 窗口层有 6000+ 行、4 个 WinForms 覆盖窗、托盘/热键/Win32 消息循环；
- macOS 第一版只做「一个 pywebview 主窗 + 现有 brain HTTP 服务 + 现有 React UI」；
- 托盘、全局热键、截图浮层、悬浮球、快速切换按 P5 另做，不在这个文件里假装有。

用法：
    python app_mac.py                 # 打开主窗
    python app_mac.py --serve         # 只起后端（CI / 排障）
    python app_mac.py --port 8877 --data-dir /tmp/memex-data
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import traceback
import webbrowser
from pathlib import Path

APP_NAME = 'Memex'
BASE_PORT = 8765
PORT_TRIES = 12
IDLE_SLEEP = 3600

_MENU_INSTALLED = False


def _install_menu() -> None:
    """给 pywebview 补一个原生主菜单。

    macOS 上没有菜单就没有 Cmd+Q / Cmd+C / Cmd+V 的响应链：
    用户按 Cmd+Q 没反应，只能右键 Dock 退出。这里只补最小可用集。
    """
    global _MENU_INSTALLED
    if _MENU_INSTALLED:
        return
    try:
        from AppKit import NSApp, NSMenu, NSMenuItem

        main_menu = NSMenu.alloc().init()

        app_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(APP_NAME, None, '')
        main_menu.addItem_(app_item)
        app_menu = NSMenu.alloc().init()
        app_item.setSubmenu_(app_menu)
        quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            '退出 Memex', 'terminate:', 'q')
        quit_item.setTarget_(NSApp)
        app_menu.addItem_(quit_item)

        edit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_('编辑', None, '')
        main_menu.addItem_(edit_item)
        edit_menu = NSMenu.alloc().initWithTitle_('编辑')
        edit_item.setSubmenu_(edit_menu)
        for title, action, key in (
            ('撤销', 'undo:', 'z'),
            ('重做', 'redo:', 'Z'),
            ('剪切', 'cut:', 'x'),
            ('复制', 'copy:', 'c'),
            ('粘贴', 'paste:', 'v'),
            ('全选', 'selectAll:', 'a'),
        ):
            edit_menu.addItem_(
                NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, key))

        window_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_('窗口', None, '')
        main_menu.addItem_(window_item)
        window_menu = NSMenu.alloc().initWithTitle_('窗口')
        window_item.setSubmenu_(window_menu)
        window_menu.addItem_(
            NSMenuItem.alloc().initWithTitle_action_keyEquivalent_('关闭窗口', 'performClose:', 'w'))
        window_menu.addItem_(
            NSMenuItem.alloc().initWithTitle_action_keyEquivalent_('最小化', 'performMiniaturize:', 'm'))

        NSApp.setMainMenu_(main_menu)
        _MENU_INSTALLED = True
        _log('native menu installed')
    except Exception as e:
        _log('native menu 安装失败：%r' % (e,))

# macOS 打包后 OpenSSL 没有系统证书链：必须在 import brain / 发任何 HTTPS
# 请求之前把 certifi / /etc/ssl/cert.pem 指给 SSL。否则翻译、网搜、更新
# 全部 CERTIFICATE_VERIFY_FAILED，表现就是「所有引擎都无结果」。
try:
    from plat import certs as _certs
    _CA_BUNDLE = _certs.install()
except Exception:
    _CA_BUNDLE = ''


def _log(msg: str) -> None:
    line = '[memex-mac] %s' % msg
    print(line, flush=True)
    try:
        d = Path(os.environ.get('SB_DATA_DIR') or Path.home() / 'Library' / 'Application Support' / 'Memex')
        d.mkdir(parents=True, exist_ok=True)
        with open(d / 'memex-mac.log', 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), line))
    except Exception as e:
        print('[memex-mac] 日志写入失败：%r' % (e,), file=sys.stderr, flush=True)


def _port_free(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.4)
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


def _pick_port(start: int = BASE_PORT) -> int:
    for p in range(start, start + PORT_TRIES):
        if _port_free(p):
            return p
    raise RuntimeError('端口 %d~%d 都被占用' % (start, start + PORT_TRIES - 1))


def _single_instance_lock():
    """mac 用 flock 做单实例；失败返回 None（不阻止启动，第一版宁可多开也别打不开）。"""
    try:
        import fcntl
        d = Path(os.environ.get('SB_DATA_DIR') or Path.home() / 'Library' / 'Application Support' / 'Memex')
        d.mkdir(parents=True, exist_ok=True)
        fh = open(d / 'memex-mac.lock', 'a+')
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            return None
        return fh
    except Exception:
        return None


def _prefer_ipv4() -> None:
    """macOS 上优先用 IPv4 解析外网域名。

    QEMU / 部分路由器只给 IPv4，但 macOS 的 getaddrinfo 会先返回 AAAA。
    Python 的 socket.create_connection 没有浏览器的 Happy Eyeballs，会先
    在不可达的 IPv6 地址上耗完超时，表现为「Terminal 里 curl 秒开，应用里
    翻译/更新全部超时」。这里只调整顺序：有 IPv4 就只返回 IPv4，没有就
    原样返回 IPv6，纯 IPv6 网络不受影响。"""
    try:
        import socket as _socket
        if getattr(_socket.getaddrinfo, '_memex_ipv4_first', False):
            return
        orig = _socket.getaddrinfo

        def _gai(host, port, family=0, type=0, proto=0, flags=0):
            # 关键：不要先用 AF_UNSPEC 去解析。AF_UNSPEC 会同时查 AAAA，
            # QEMU / 无 IPv6 的网络上这一步本身就可能卡满整个翻译预算。
            # 调用方没指定 family 时，直接只查 IPv4；失败再回退原始逻辑。
            if family in (0, _socket.AF_UNSPEC):
                try:
                    infos = orig(host, port, _socket.AF_INET, type, proto, flags)
                    if infos:
                        return infos
                except _socket.gaierror:
                    pass
            return orig(host, port, family, type, proto, flags)

        _gai._memex_ipv4_first = True
        _socket.getaddrinfo = _gai
        _log('network: IPv4-first DNS enabled')
    except Exception as e:
        _log('network: IPv4-first DNS 设置失败：%r' % (e,))


def _start_backend(port: int):
    import brain
    # macOS 用系统标题栏（左上角红黄绿）。Windows 那套自绘按钮在 WKWebView
    # 里没有 pywebview 桥，点下去只会像坏按钮；这里直接把自绘标题栏关掉。
    try:
        brain.TITLEBAR_ACTIVE = False
    except Exception as e:
        _log('关闭自绘标题栏失败：%r' % (e,))
    srv = brain.make_server(port)
    t = threading.Thread(target=srv.serve_forever, daemon=True, name='memex-http')
    t.start()
    # 桌面进程里不弹 AI 确认小窗；mac 第一版没有对应窗口。
    try:
        brain.AI_POPUP = False
    except Exception as e:
        _log('设置 AI_POPUP 失败：%r' % (e,))
    return srv


class MacApi:
    """给前端补上 macOS 真正能用的 pywebview 桥。

    Windows 的 app_window 暴露了 titlebar_cmd / pick_folder / read_clipboard_image
    等一串方法；pywebview 不写 js_api 时 window.pywebview.api 是 undefined，
    前端所有 `bridge()?.xxx` 都会静默失败。这里只实现 Mac 第一版真正需要的，
    不假装有托盘/热键/截图浮层。
    """

    def __init__(self) -> None:
        self.window = None
        self.hotkey = None

    # ------------------------------------------------ P6g：macOS 全局双击
    def start_hotkeys(self):
        try:
            import brain
            import mac_hotkey
            if self.hotkey is not None:
                return self.hotkey.status()
            st = brain._settings_read() or {}
            self.hotkey = mac_hotkey.MacHotkey(
                on_summon=lambda: self._show_main(focus_search=True),
                on_detail=lambda: self._show_main(focus_search=False),
                log=_log,
            )
            r = self.hotkey.start(st.get('hotkey_mode') or 'double_ctrl',
                                  st.get('detail_hotkey_mode') or 'double_alt')
            brain.HOTKEY_APPLIER = self.set_summon_mode
            brain.DETAIL_HOTKEY_APPLIER = self.set_detail_mode
            _log('hotkeys: %r' % (r,))
            return r
        except Exception as e:
            _log('hotkeys 启动失败：%r' % (e,))
            _log(traceback.format_exc())
            return {'ok': False, 'err': str(e)}

    def _force_front(self):
        """把主窗真正置前并激活进程。

        pywebview 的 Window.show() 只是 AppHelper.callAfter 排一个
        makeKeyAndOrderFront；热键回调本身就在主线程时，这个排队动作
        可能被后面同在主线程的 evaluate_js 死锁卡住，表现为菜单栏已是
        Memex、窗口却仍被 Terminal 盖住。这里直接操作 pywebview 暴露的
        native NSWindow，不再经过 show()/restore() 的排队。
        """
        native = getattr(self.window, 'native', None)
        try:
            from AppKit import NSApp, NSRunningApplication
            try:
                NSApp.unhide_(None)
            except Exception:
                pass
            # 3 = NSApplicationActivateAllWindows | NSApplicationActivateIgnoringOtherApps
            try:
                NSRunningApplication.currentApplication().activateWithOptions_(3)
            except Exception:
                try:
                    NSApp.activateIgnoringOtherApps_(True)
                except Exception:
                    pass
            wins = []
            if native is not None:
                wins.append(native)
            else:
                wins = [w for w in NSApp.windows() if w.title() == APP_NAME]
            for w in wins:
                try:
                    if w.isMiniaturized():
                        w.deminiaturize_(None)
                    w.makeKeyAndOrderFront_(None)
                    try:
                        w.orderFrontRegardless()
                    except Exception:
                        pass
                except Exception:
                    pass
            _log('front: native=%r windows=%r' % (
                native is not None,
                [(w.title(), bool(w.isVisible()), bool(w.isKeyWindow()))
                 for w in NSApp.windows()]))
        except Exception as e:
            _log('主窗置前失败：%r' % (e,))

    def _show_main(self, focus_search=False):
        _log('show main: focus_search=%r' % (focus_search,))
        if getattr(self.window, 'native', None) is not None:
            self._force_front()
        else:
            try:
                self.window.show()
            except Exception:
                pass
            try:
                self.window.restore()
            except Exception:
                pass
            self._force_front()
        if focus_search:
            # pywebview 的 evaluate_js 会 AppHelper.callAfter 后 event.wait()；
            # 在主线程调用等于自己等自己，直接把整个 App 卡死。必须放后台线程。
            def _focus_search():
                try:
                    self.window.evaluate_js(
                        "var el=document.querySelector('input[data-memex-search]');"
                        "if(el){el.focus();el.select();}")
                    _log('搜索框已聚焦')
                except Exception as e:
                    _log('聚焦搜索框失败：%r' % (e,))
            threading.Thread(target=_focus_search, daemon=True,
                             name='memex-focus-search').start()

    def set_summon_mode(self, mode):
        if self.hotkey is None:
            return {'ok': True}
        return self.hotkey.set_modes(summon=mode)

    def set_detail_mode(self, mode):
        if self.hotkey is None:
            return {'ok': True}
        return self.hotkey.set_modes(detail=mode)

    def hotkey_status(self):
        if self.hotkey is None:
            return {'ok': False, 'trusted': False, 'monitor': False}
        return self.hotkey.status()

    def open_accessibility(self):
        try:
            # 先弹系统授权框（AXIsProcessTrustedWithOptions），再打开设置页。
            # 只打开设置页而不弹框，用户经常找不到要勾哪一项。
            if self.hotkey is not None:
                try:
                    self.hotkey.request_permission()
                except Exception:
                    pass
            import subprocess
            subprocess.Popen([
                'open',
                'x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility',
            ])
            return True
        except Exception as e:
            _log('打开辅助功能设置失败：%r' % (e,))
            return False

    def titlebar_cmd(self, cmd: str):
        try:
            if cmd == 'min':
                self.window.minimize()
            elif cmd == 'max':
                self.window.maximize()
            elif cmd == 'restore':
                self.window.restore()
            elif cmd == 'close':
                self.window.destroy()
            return {'ok': True}
        except Exception as e:
            return {'ok': False, 'err': str(e)}

    def pick_folder(self):
        try:
            import webview
            r = self.window.create_file_dialog(webview.FileDialog.FOLDER, allow_multiple=False)
            return (r[0] if r else '') or ''
        except Exception as e:
            _log('pick_folder 失败：%r' % (e,))
            return ''

    def pick_file(self):
        try:
            import webview
            r = self.window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False)
            return (r[0] if r else '') or ''
        except Exception as e:
            _log('pick_file 失败：%r' % (e,))
            return ''

    def read_clipboard_image(self):
        """从 macOS 剪贴板读图片；优先 AppKit，失败再退回 PIL。"""
        try:
            import base64
            import io

            # AppKit 是 macOS 自带，pywebview 依赖里已经有 pyobjc；直接读 pasteboard
            # 比 ImageGrab 稳定，也不依赖 screencapture 的屏幕录制权限。
            try:
                from AppKit import NSPasteboard, NSPasteboardTypePNG, NSPasteboardTypeTIFF
                pb = NSPasteboard.generalPasteboard()
                data = pb.dataForType_(NSPasteboardTypePNG) or pb.dataForType_(NSPasteboardTypeTIFF)
                if data:
                    raw = bytes(data)
                    from PIL import Image
                    im = Image.open(io.BytesIO(raw))
                    buf = io.BytesIO()
                    im.convert('RGB').save(buf, format='PNG')
                    return {'has_image': True,
                            'data_url': 'data:image/png;base64,' +
                                        base64.b64encode(buf.getvalue()).decode('ascii')}
            except Exception as e:
                _log('AppKit 读剪贴板失败，改试 PIL：%r' % (e,))

            from PIL import ImageGrab
            im = ImageGrab.grabclipboard()
            if im is None or not hasattr(im, 'save'):
                return {'has_image': False}
            buf = io.BytesIO()
            im.convert('RGB').save(buf, format='PNG')
            return {'has_image': True,
                    'data_url': 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')}
        except Exception as e:
            _log('read_clipboard_image 失败：%r' % (e,))
            return {'has_image': False}

    def hide_main(self):
        try:
            self.window.hide()
            return True
        except Exception:
            return False

    def reveal(self, p: str):
        """在 Finder 中显示。Windows 版用 explorer /select，这里用 open -R。"""
        try:
            if not p or not os.path.exists(p):
                return False
            import subprocess
            subprocess.Popen(['open', '-R', p])
            return True
        except Exception as e:
            _log('reveal 失败：%r' % (e,))
            return False

    def set_dark(self, _dark: bool, _bg: str | None = None):
        # macOS 用系统原生标题栏，窗口外框由系统画；前端调这个只是保持接口一致。
        return True

    def open_mini(self):
        # P5 的独立快搜窗还没搬；返回 False，前端会留在主窗。
        return False

    def set_tray_visible(self, _visible: bool):
        # macOS 第一版没有托盘；设置页已按平台隐藏。
        return False

    def restart_app(self):
        """设置里的「立即重启」在 Mac 上也要真的能用。"""
        try:
            import subprocess
            app_path = '/Applications/Memex.app'
            if not os.path.exists(app_path):
                exe = os.path.realpath(sys.executable)
                idx = exe.find('/Contents/MacOS/')
                app_path = exe[:idx] if idx > 0 else '/Applications/Memex.app'
            subprocess.Popen(['open', '-n', app_path])
            threading.Timer(0.6, lambda: os._exit(0)).start()
            return {'ok': True}
        except Exception as e:
            _log('重启失败：%r' % (e,))
            return {'ok': False, 'err': str(e)}


def _open_window(url: str) -> None:
    import webview
    api = MacApi()
    window = webview.create_window(
        APP_NAME,
        url,
        width=1280,
        height=850,
        min_size=(900, 600),
        resizable=True,
        text_select=True,
        focus=True,
        js_api=api,
    )
    api.window = window

    def _activate_on_main():
        """把窗口真正变成 key window。

        pywebview 在部分 macOS/Python 组合下只把窗口画出来，进程没有拿到
        前台激活权：窗口看得见，但鼠标点击和键盘全被 Terminal / Finder
        吃掉。这里显式 setActivationPolicy + activate + makeKey。
        """
        try:
            from AppKit import NSApp
            from PyObjCTools import AppHelper

            def _do():
                try:
                    _install_menu()
                    NSApp.setActivationPolicy_(0)  # NSApplicationActivationPolicyRegular
                    api._force_front()
                except Exception as e:
                    _log('窗口激活失败：%r' % (e,))

            AppHelper.callAfter(_do)
        except Exception as e:
            _log('窗口激活调度失败：%r' % (e,))

    def _hotkeys_on_main():
        # NSEvent.addGlobalMonitorForEventsMatchingMask_handler_ 必须在主线程
        # 安装。之前用 threading.Timer 直接调，AppKit 在后台线程里把主事件
        # 循环卡死，表现为窗口能画出来但完全不响应点击/键盘。
        try:
            from PyObjCTools import AppHelper
            AppHelper.callAfter(api.start_hotkeys)
        except Exception as e:
            _log('热键主线程调度失败：%r' % (e,))
            try:
                api.start_hotkeys()
            except Exception as e2:
                _log('热键启动失败：%r' % (e2,))

    window.events.loaded += lambda *a: _activate_on_main()
    threading.Timer(1.2, _activate_on_main).start()
    threading.Timer(2.0, _hotkeys_on_main).start()
    webview.start(debug=False)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or '--pdf-worker' not in argv:
        _log('ca bundle: %s' % (_CA_BUNDLE or '(system default)'))
    # 打包后 pdf_ipc 会用同一个 .app 二进制拉 PDF 子进程：
    #   Memex --pdf-worker 127.0.0.1:<port> <token>
    # 必须在 argparse 之前截住，否则会被当成未知参数直接退出。
    if '--pdf-worker' in argv:
        import pdf_worker
        return pdf_worker.main(argv[argv.index('--pdf-worker') + 1:])

    # Claude Desktop / 任意 MCP 客户端会直接用同一个 .app 二进制拉 stdio 桥；
    # 不截住的话 argparse 会把它当未知参数，AI 接入在 Mac 上会是「启动了但立刻退出」。
    if '--mcp-stdio' in argv:
        import brain
        return brain.ai_stdio_bridge()

    # 体检页的「质量自检」用同一个二进制起 selftest 子命令；Mac 上不能
    # 因为 argparse 不认识就把这次自检直接判失败。
    if argv and argv[0] in ('selftest', 'eval'):
        import selftest
        ok = selftest.run_all(verbose=True, write_report=True)
        return 0 if ok else 1

    ap = argparse.ArgumentParser(prog='Memex')
    ap.add_argument('--serve', action='store_true', help='只起后端，不开窗口')
    ap.add_argument('--port', type=int, default=BASE_PORT)
    ap.add_argument('--data-dir', default='')
    ap.add_argument('--no-browser', action='store_true')
    args = ap.parse_args(argv)

    if args.data_dir:
        os.environ['SB_DATA_DIR'] = str(Path(args.data_dir).expanduser().resolve())
    # 第一版不做 Windows USN 那种实时监听；手动更新/启动建索引仍可用。
    os.environ.setdefault('SB_NO_WATCH', '1')

    port = _pick_port(args.port)
    url = 'http://127.0.0.1:%d/web/' % port
    _prefer_ipv4()
    lock = None if args.serve else _single_instance_lock()
    if lock is None and not args.serve:
        _log('已有实例或无法加锁，直接打开浏览器：%s' % url)
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    srv = None
    try:
        srv = _start_backend(port)
        _log('backend ready: %s' % url)
        if args.serve:
            # CI 用它判断“后端真的起来了”，不要依赖窗口。
            print('READY %s' % url, flush=True)
            while True:
                time.sleep(IDLE_SLEEP)
        if args.no_browser:
            _log('no-browser: %s' % url)
            while True:
                time.sleep(IDLE_SLEEP)
        try:
            _open_window(url)
        except Exception as e:
            _log('pywebview 启动失败，降级浏览器：%r' % (e,))
            _log(traceback.format_exc())
            webbrowser.open(url)
            while True:
                time.sleep(IDLE_SLEEP)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception as e:
                _log('HTTP 服务关闭失败：%r' % (e,))
        if lock is not None:
            try:
                lock.close()
            except Exception as e:
                _log('单实例锁释放失败：%r' % (e,))


if __name__ == '__main__':
    raise SystemExit(main())
