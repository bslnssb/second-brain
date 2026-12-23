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
import json
import os
import socket
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from pathlib import Path

APP_NAME = 'Memex'
QUICK_W = 820          # 快搜窗固定宽（高由 /mini 的 API.resize 决定）
# 快搜窗高度完全交给页面：/mini 的 height() 会按 bar/结果/提示条实测求和，
# 空态约 120。这里只保留一个下限兜住「页面还没量出高度」的一瞬，
# 绝不能像早期那样硬钉 430 —— 那会在空态留出大半屏白。
QUICK_MIN_H = 120
QUICK_H_FALLBACK = 430  # 只在页面完全没报到高度时用
BASE_PORT = 8765
PORT_TRIES = 12
IDLE_SLEEP = 3600

_MENU_INSTALLED = False
_MENU_TARGETS = []

# M-015：pywebview 默认的菜单项是英文；这里按界面语言本地化，不再写死中文。
_MENU_TEXT = {
    'zh': {
        'about': '关于 Memex', 'hide': '隐藏 Memex', 'hide_others': '隐藏其他',
        'show_all': '全部显示', 'quit': '退出 Memex', 'cut': '剪切', 'copy': '拷贝',
        'paste': '粘贴', 'select_all': '全选', 'dictation': '开始听写…',
        'emoji': '表情与符号', 'fullscreen': '进入全屏幕', 'minimize': '最小化',
        'zoom': '缩放', 'arrange': '前置全部窗口', 'settings': '设置…',
        'show_main': '显示主窗口', 'edit': '编辑', 'view': '显示', 'window': '窗口',
        'help': '帮助', 'manual': 'Memex 使用手册', 'quick_search': '快速搜索',
        'show': '显示 Memex', 'services': '服务', 'zoom_in': '放大',
        'zoom_out': '缩小', 'actual_size': '实际大小',
    },
    'en': {
        'about': 'About Memex', 'hide': 'Hide Memex', 'hide_others': 'Hide Others',
        'show_all': 'Show All', 'quit': 'Quit Memex', 'cut': 'Cut', 'copy': 'Copy',
        'paste': 'Paste', 'select_all': 'Select All', 'dictation': 'Start Dictation…',
        'emoji': 'Emoji & Symbols', 'fullscreen': 'Enter Full Screen', 'minimize': 'Minimize',
        'zoom': 'Zoom', 'arrange': 'Bring All to Front', 'settings': 'Settings…',
        'show_main': 'Show Main Window', 'edit': 'Edit', 'view': 'View', 'window': 'Window',
        'help': 'Help', 'manual': 'Memex Manual', 'quick_search': 'Quick Search',
        'show': 'Show Memex', 'services': 'Services', 'zoom_in': 'Zoom In',
        'zoom_out': 'Zoom Out', 'actual_size': 'Actual Size',
    },
    'es': {
        'about': 'Acerca de Memex', 'hide': 'Ocultar Memex', 'hide_others': 'Ocultar otros',
        'show_all': 'Mostrar todo', 'quit': 'Salir de Memex', 'cut': 'Cortar', 'copy': 'Copiar',
        'paste': 'Pegar', 'select_all': 'Seleccionar todo', 'dictation': 'Iniciar dictado…',
        'emoji': 'Emoji y símbolos', 'fullscreen': 'Pantalla completa', 'minimize': 'Minimizar',
        'zoom': 'Zoom', 'arrange': 'Traer todo al frente', 'settings': 'Ajustes…',
        'show_main': 'Mostrar ventana principal', 'edit': 'Edición', 'view': 'Visualización',
        'window': 'Ventana', 'help': 'Ayuda', 'manual': 'Manual de Memex',
        'quick_search': 'Búsqueda rápida', 'show': 'Mostrar Memex', 'services': 'Servicios',
        'zoom_in': 'Ampliar', 'zoom_out': 'Reducir', 'actual_size': 'Tamaño real',
    },
    'pt': {
        'about': 'Sobre o Memex', 'hide': 'Ocultar Memex', 'hide_others': 'Ocultar outros',
        'show_all': 'Mostrar tudo', 'quit': 'Sair do Memex', 'cut': 'Recortar', 'copy': 'Copiar',
        'paste': 'Colar', 'select_all': 'Selecionar tudo', 'dictation': 'Iniciar ditado…',
        'emoji': 'Emojis e símbolos', 'fullscreen': 'Tela cheia', 'minimize': 'Minimizar',
        'zoom': 'Zoom', 'arrange': 'Trazer tudo para frente', 'settings': 'Ajustes…',
        'show_main': 'Mostrar janela principal', 'edit': 'Editar', 'view': 'Visualizar',
        'window': 'Janela', 'help': 'Ajuda', 'manual': 'Manual do Memex',
        'quick_search': 'Pesquisa rápida', 'show': 'Mostrar Memex', 'services': 'Serviços',
        'zoom_in': 'Ampliar', 'zoom_out': 'Reduzir', 'actual_size': 'Tamanho real',
    },
    'hi': {
        'about': 'Memex के बारे में', 'hide': 'Memex छिपाएं', 'hide_others': 'अन्य छिपाएं',
        'show_all': 'सभी दिखाएं', 'quit': 'Memex बंद करें', 'cut': 'कट करें', 'copy': 'कॉपी करें',
        'paste': 'पेस्ट करें', 'select_all': 'सभी चुनें', 'dictation': 'डिक्टेशन शुरू करें…',
        'emoji': 'इमोजी और प्रतीक', 'fullscreen': 'पूर्ण स्क्रीन', 'minimize': 'मिनिमाइज़ करें',
        'zoom': 'ज़ूम', 'arrange': 'सभी को सामने लाएं', 'settings': 'सेटिंग्स…',
        'show_main': 'मुख्य विंडो दिखाएं', 'edit': 'संपादन', 'view': 'देखें',
        'window': 'विंडो', 'help': 'सहायता', 'manual': 'Memex मैनुअल',
        'quick_search': 'त्वरित खोज', 'show': 'Memex दिखाएं', 'services': 'सेवाएं',
        'zoom_in': 'ज़ूम इन', 'zoom_out': 'ज़ूम आउट', 'actual_size': 'वास्तविक आकार',
    },
}


def _ui_lang() -> str:
    """读取 Memex 当前界面语言（与前端 i18n 保持一致），失败时回退系统语言。"""
    lang = ''
    try:
        import brain
        st = brain._settings_read() or {}
        lang = str(st.get('lang') or '').strip().lower()
        if not lang:
            lang = str(brain.system_ui_lang() or '').lower()
    except Exception:
        lang = ''
    lang = lang.replace('_', '-').split('-')[0]
    if lang not in _MENU_TEXT:
        lang = 'en'
    return lang


def _mt(key: str) -> str:
    d = _MENU_TEXT.get(_ui_lang()) or _MENU_TEXT['en']
    return d.get(key, _MENU_TEXT['en'].get(key, key))


def _menu_action_text() -> dict:
    return {
        'orderFrontStandardAboutPanel:': _mt('about'),
        'hide:': _mt('hide'),
        'hideOtherApplications:': _mt('hide_others'),
        'unhideAllApplications:': _mt('show_all'),
        'terminate:': _mt('quit'),
        'cut:': _mt('cut'),
        'copy:': _mt('copy'),
        'paste:': _mt('paste'),
        'selectAll:': _mt('select_all'),
        'startDictation:': _mt('dictation'),
        'orderFrontCharacterPalette:': _mt('emoji'),
        'toggleFullScreen:': _mt('fullscreen'),
        'performMiniaturize:': _mt('minimize'),
        'performZoom:': _mt('zoom'),
        'arrangeInFront:': _mt('arrange'),
    }


def _set_menu_item_title(item, title) -> None:
    """改菜单项标题：AppKit 显示走 attributedTitle，光 setTitle_ 可能不生效。"""
    try:
        item.setTitle_(title)
    except Exception:
        pass
    try:
        from AppKit import NSAttributedString
        item.setAttributedTitle_(NSAttributedString.alloc().initWithString_(title))
    except Exception:
        pass


def _localize_menu_tree(menu) -> int:
    """递归把菜单树里已知的英文项改成中文，返回改动条数。"""
    changed = 0
    try:
        n = int(menu.numberOfItems())
    except Exception:
        return 0
    for i in range(n):
        it = menu.itemAtIndex_(i)
        if it is None:
            continue
        try:
            act = str(it.action() or '')
            cur = str(it.title() or '')
        except Exception:
            act, cur = '', ''
        new = _menu_action_text().get(act)
        # Services 是带子菜单的动态项，action 是 submenuAction:，只能按标题认。
        if new is None and act == 'submenuAction:' and cur in ('Services', '服务'):
            new = _mt('services')
        if new and cur != new:
            _set_menu_item_title(it, new)
            changed += 1
        sub = it.submenu()
        if sub is not None:
            changed += _localize_menu_tree(sub)
    return changed


def _install_menu(api=None) -> None:
    """在 pywebview 默认菜单上补齐 Mac 用户期待的原生项。

    pywebview 6.2 已经自带 About / Services / Hide / Quit / View / Edit；
    v0.9.94 之前用 ``setMainMenu_`` 整个覆盖，反而把这些全丢了，菜单栏
    只剩「Memex 编辑 窗口」。这里改成只追加：
      · 应用菜单：设置…（Cmd+,）、显示主窗口
      · 窗口菜单：最小化 / 缩放 / 前置全部窗口
      · 帮助菜单：使用手册
    """
    global _MENU_INSTALLED
    if _MENU_INSTALLED:
        return
    try:
        from AppKit import NSApp, NSMenu, NSMenuItem, NSObject

        main_menu = NSApp.mainMenu()
        if main_menu is None:
            return

        target = None
        if api is not None:
            class _MenuTarget(NSObject):
                def openSettings_(self, _sender):
                    self.api.open_settings()

                def openManual_(self, _sender):
                    self.api.open_manual()

                def showMain_(self, _sender):
                    self.api.show_main()

                def zoomIn_(self, _sender):
                    self.api.zoom_ui(10)

                def zoomOut_(self, _sender):
                    self.api.zoom_ui(-10)

                def zoomReset_(self, _sender):
                    self.api.zoom_reset()

            target = _MenuTarget.alloc().init()
            target.api = api
            _MENU_TARGETS.append(target)

        def has_title(menu, title):
            try:
                return any(str(it.title()) == title for it in menu.itemArray())
            except Exception:
                return False

        # 应用菜单（第一项）已经由 pywebview 建好 About/Services/Hide/Quit。
        app_item = main_menu.itemAtIndex_(0)
        app_menu = app_item.submenu() if app_item is not None else None
        if app_item is not None:
            # 菜单栏左上角显示的是进程名（源码版是 Python），统一成产品名。
            _set_menu_item_title(app_item, 'Memex')
        if app_menu is not None:
            try:
                app_menu.setTitle_('Memex')
            except Exception:
                pass
        if app_menu is not None and not has_title(app_menu, _mt('settings')):
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('settings'), 'openSettings:', ',')
            if target is not None:
                item.setTarget_(target)
            app_menu.insertItem_atIndex_(item, 1)
            app_menu.insertItem_atIndex_(NSMenuItem.separatorItem(), 2)
            if target is not None and not has_title(app_menu, _mt('show_main')):
                show = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                    _mt('show_main'), 'showMain:', '')
                show.setTarget_(target)
                app_menu.addItem_(show)

        # 窗口菜单：默认菜单里没有，补最小化 / 缩放 / 前置全部窗口。
        if not any(str(main_menu.itemAtIndex_(i).title()) in ('窗口', 'Window', 'Ventana', 'Janela', 'विंडो')
                   for i in range(main_menu.numberOfItems())
                   if main_menu.itemAtIndex_(i) is not None):
            win_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(_mt('window'), None, '')
            main_menu.addItem_(win_item)
            win_menu = NSMenu.alloc().initWithTitle_(_mt('window'))
            win_item.setSubmenu_(win_menu)
            win_menu.addItem_(NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('minimize'), 'performMiniaturize:', 'm'))
            win_menu.addItem_(NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('zoom'), 'performZoom:', ''))
            win_menu.addItem_(NSMenuItem.separatorItem())
            win_menu.addItem_(NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('arrange'), 'arrangeInFront:', ''))

        # 显示菜单：补 Mac 用户习惯的 Cmd+= / Cmd+- / Cmd+0。
        # pywebview 自带的「View」菜单里只有刷新/开发者工具，没有缩放。
        #
        # 注意：pywebview 建的顶层菜单项 title() 读回来是 "NSMenuItem"（objc
        # 桥的怪癖，5 个顶层项里官方那 3 个全这样），按标题找永远匹配不上，
        # 所以改成按子项 action 认——View 菜单一定有 toggleFullScreen:。
        view_menu = None
        for i in range(int(main_menu.numberOfItems())):
            it = main_menu.itemAtIndex_(i)
            if it is None:
                continue
            sub = it.submenu()
            if sub is None:
                continue
            acts = []
            for j in range(int(sub.numberOfItems())):
                c = sub.itemAtIndex_(j)
                if c is not None:
                    acts.append(str(c.action() or ''))
            if 'toggleFullScreen:' in acts:
                view_menu = sub
                break
        if view_menu is not None and target is not None:
            if not has_title(view_menu, _mt('zoom_in')):
                view_menu.insertItem_atIndex_(
                    NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                        _mt('zoom_in'), 'zoomIn:', '='), 0)
                view_menu.insertItem_atIndex_(
                    NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                        _mt('zoom_out'), 'zoomOut:', '-'), 1)
                view_menu.insertItem_atIndex_(
                    NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                        _mt('actual_size'), 'zoomReset:', '0'), 2)
                view_menu.insertItem_atIndex_(NSMenuItem.separatorItem(), 3)
                for j in range(4):
                    item = view_menu.itemAtIndex_(j)
                    if item is not None and str(item.title()) in (_mt('zoom_in'), _mt('zoom_out'), _mt('actual_size')):
                        item.setTarget_(target)

        # 帮助菜单
        if not any(str(main_menu.itemAtIndex_(i).title()) in ('帮助', 'Help', 'Ayuda', 'Ajuda', 'सहायता')
                   for i in range(main_menu.numberOfItems())
                   if main_menu.itemAtIndex_(i) is not None):
            help_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(_mt('help'), None, '')
            main_menu.addItem_(help_item)
            help_menu = NSMenu.alloc().initWithTitle_(_mt('help'))
            help_item.setSubmenu_(help_menu)
            manual = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('manual'), 'openManual:', '')
            if target is not None:
                manual.setTarget_(target)
            help_menu.addItem_(manual)

        # pywebview 自带的 Edit / View 顶层项是英文，混在中文的「窗口 / 帮助」
        # 里很扎眼；而它们的 title() 读回来是 "NSMenuItem"（objc 桥怪癖），
        # 按标题找不到，只能按子菜单里的 action 认出来再改标题。
        def _retitle(probes, title):
            for i in range(int(main_menu.numberOfItems())):
                it = main_menu.itemAtIndex_(i)
                sub = it.submenu() if it is not None else None
                if sub is None:
                    continue
                acts = [str(sub.itemAtIndex_(j).action() or '')
                        for j in range(int(sub.numberOfItems()))
                        if sub.itemAtIndex_(j) is not None]
                if any(p in acts for p in probes):
                    if str(it.title()) in ('', 'NSMenuItem', 'Edit', 'View', '编辑', '显示'):
                        _set_menu_item_title(it, title)
                        # 顶层菜单栏实际可能读子菜单标题（pywebview 建的是
                        # NSMenu(title='Edit'/'View')），两处一起改才看得出来。
                        try:
                            sub.setTitle_(title)
                        except Exception:
                            pass
                    return True
            return False

        # pywebview 的 Edit 菜单没有 undo/redo，只有剪切复制粘贴全选，所以按这组 action 认。
        _retitle(('cut:', 'copy:', 'paste:', 'selectAll:'), _mt('edit'))
        _retitle(('toggleFullScreen:',), _mt('view'))

        # M-015：叶子菜单项也中文化（About / Services / Hide / Cut / 全屏…）。
        changed = _localize_menu_tree(main_menu)
        _log('native menu localized: %d items' % changed)

        NSApp.setMainMenu_(main_menu)
        _MENU_INSTALLED = True
        _log('native menu augmented: %d top-level items' % main_menu.numberOfItems())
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


def _img_alpha_ratio(img, size: int = 18) -> float:
    """量一下图标有多少像素是实心的。

    菜单栏图标“看不见”最常见的原因是图全透明，或者黑色 symbol 画在深色
    菜单栏上。把图渲进一张 RGBA 位图数一下非零 alpha 的占比，就能客观判断
    到底是“没画出来”还是“画出来了但和背景同色”。
    返回 -1 表示取样失败。
    """
    try:
        from AppKit import (NSBitmapImageRep, NSGraphicsContext, NSMakeRect,
                            NSDeviceRGBColorSpace)
        img.setSize_((size, size))
        rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
            None, size, size, 8, 4, True, False, NSDeviceRGBColorSpace, 0, 0)
        ctx = NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.setCurrentContext_(ctx)
        img.drawInRect_(NSMakeRect(0, 0, size, size))
        NSGraphicsContext.restoreGraphicsState()
        data = bytes(rep.bitmapData())
        if not data:
            return -1.0
        hit = 0
        for i in range(3, len(data), 4):
            if data[i] > 8:
                hit += 1
        return round(hit / float(size * size), 3)
    except Exception:
        return -1.0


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


# ------------------------------------------------ 跨实例热键身份仲裁
# 双击修饰键走的是 CGEventSourceKeyState 轮询，不占系统独占热键，所以
# 每多一个 Memex 进程就多一个「听到」双击的人：用户双击 Ctrl 会同时把
# 所有实例的窗口都弹出来。单实例锁是按数据目录加的（多索引集要允许并
# 存），管不到这里。
#
# 挡路的是「身份」不是锁：每个 GUI 实例启动后往共享目录写
#   ~/Library/Application Support/Memex/instances/<uuid>.json
#   {pid, start_epoch, kind, port, uuid}
# 存活 = kill(pid, 0) 还在 且 `ps -o lstart= -p <pid>` 解析出的启动时刻
# 与记录里的 start_epoch 相等（±1.5s）。lstart 解决 pid 复用：旧记录里的
# pid 被系统分给了别的进程，启动时刻对不上就当死记录清掉。dev（源码版）
# 与 app（打包版）走同一条判定路，进程退出/崩溃后最多残留一个文件、下次
# 启动自动清掉。
# 优先级：打包版（app）> 源码实例（dev）；同类先启动者优先。
# NSRunningApplication(bundle id com.memex.app) 只作 app 类的加权信号：
# 旧版打包实例或还没写 instance.json 的打包实例只能靠它看见；它抓不到源码
# 版，也不承担存活判定。dev 让出时前端显示「热键由打包版接管（pid X）」，
# 可点「强制接管」（等价 MEMEX_HOTKEY_FORCE=1）。

INSTANCE_KIND_APP = 'app'
INSTANCE_KIND_DEV = 'dev'
HOTKEY_APP_BUNDLE_ID = 'com.memex.app'
_INSTANCE_UUID = uuid.uuid4().hex
_instance_file_path = None
_hotkey_force_inproc = False


def _instances_dir() -> Path:
    # 不跟数据目录走：打包版与 dev 的数据目录不同，但争的是同一个全局热键。
    override = (os.environ.get('MEMEX_INSTANCES_DIR') or '').strip()
    if override:
        return Path(override)
    return Path.home() / 'Library' / 'Application Support' / 'Memex' / 'instances'


def _my_instance_kind():
    try:
        exe = os.path.realpath(sys.executable)
    except Exception:
        return INSTANCE_KIND_DEV
    return INSTANCE_KIND_APP if '/Contents/MacOS/Memex' in exe else INSTANCE_KIND_DEV


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _proc_start_epoch(pid: int):
    """ps -o lstart= 拿进程启动时刻（epoch 秒）；拿不到返回 None。

    lstart 是 1 秒分辨率、按系统时区输出；显式带 LC_ALL=C，否则 ps 会把
    星期/月份输出成本地化文本导致 strptime 失败。
    """
    try:
        import subprocess
        env = dict(os.environ)
        env['LC_ALL'] = 'C'
        out = subprocess.run(['ps', '-o', 'lstart=', '-p', str(int(pid))],
                             capture_output=True, text=True, timeout=5,
                             env=env).stdout
        s = ' '.join(out.split())
        if not s:
            return None
        # 形如 "Tue Dec 16 17:45:44 2026"
        return int(time.mktime(time.strptime(s, '%a %b %d %H:%M:%S %Y')))
    except Exception:
        return None


def _read_instance_file(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            rec = json.load(f)
        if not isinstance(rec, dict):
            return None
        if not isinstance(rec.get('pid'), int):
            return None
        if not isinstance(rec.get('start_epoch'), (int, float)):
            return None
        return rec
    except Exception:
        return None


def _instance_alive(rec) -> bool:
    if not rec:
        return False
    pid = rec.get('pid')
    if not isinstance(pid, int) or not _pid_alive(pid):
        return False
    cur = _proc_start_epoch(pid)
    if cur is None:
        # 拿不到 lstart 时当作不活：正常 GUI 进程一定查得到；误当活会让热键
        # 永久让给一个查不到的 pid。
        return False
    try:
        return abs(float(cur) - float(rec.get('start_epoch'))) <= 1.5
    except Exception:
        return False


def register_instance(port: int = 0) -> dict:
    """写/刷新本实例的 instance.json（原子替换），返回记录。"""
    global _instance_file_path
    rec = None
    if _instance_file_path is not None:
        rec = _read_instance_file(_instance_file_path)
    if not rec or rec.get('pid') != os.getpid():
        rec = None
    d = _instances_dir()
    d.mkdir(parents=True, exist_ok=True)
    me = os.getpid()
    if rec is None:
        st = _proc_start_epoch(me)
        if st is None:
            st = int(time.time())
        rec = {'pid': me, 'start_epoch': int(st), 'kind': _my_instance_kind(),
               'port': int(port or 0), 'uuid': _INSTANCE_UUID}
    elif port:
        rec['port'] = int(port)
    p = d / ('%s.json' % _INSTANCE_UUID)
    tmp = d / ('.%s.json.tmp' % _INSTANCE_UUID)
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(rec, f)
        os.replace(tmp, p)
        _instance_file_path = p
    except Exception as e:
        _log('写 instance.json 失败：%r' % (e,))
    return rec


def unregister_instance() -> None:
    global _instance_file_path
    p = _instance_file_path
    _instance_file_path = None
    if p:
        try:
            os.unlink(p)
        except OSError:
            pass


def _live_instances():
    """扫描 instances 目录，返回仍存活的记录，顺手清理死记录/坏文件。"""
    live = []
    d = _instances_dir()
    try:
        files = sorted(d.glob('*.json'))
    except Exception:
        files = []
    for p in files:
        rec = _read_instance_file(p)
        if rec is None or not _instance_alive(rec):
            try:
                p.unlink()
            except OSError:
                pass
            continue
        live.append(rec)
    return live


def _running_app_pids():
    """NSRunningApplication 加权信号：正在跑的 com.memex.app 进程 pid（不含自己）。

    只用于 app 类的优先级加权，不参与存活判定；非 macOS / 没有 PyObjC 返回 []。
    """
    if sys.platform != 'darwin':
        return []
    try:
        from AppKit import NSRunningApplication
        apps = NSRunningApplication.runningApplicationsWithBundleIdentifier_(HOTKEY_APP_BUNDLE_ID) or []
        me = os.getpid()
        out = []
        for a in apps:
            try:
                ap = int(a.processIdentifier())
            except Exception:
                continue
            if ap > 0 and ap != me:
                out.append(ap)
        return out
    except Exception:
        return []


def hotkey_arbitration():
    """本实例是否该注册全局热键；返回 (mine: bool, owner: dict|None)。

    owner = {'pid','kind','port'}，界面用它写「热键由打包版接管（pid X）」。
    """
    me = os.getpid()
    kind = _my_instance_kind()
    # 调试用 / 界面「强制接管」按钮：强制本实例接管，不受同机其它实例影响。
    if _hotkey_force_inproc or (os.environ.get('MEMEX_HOTKEY_FORCE') or '').strip() == '1':
        return True, None
    rec_me = register_instance(0)
    my_start = int(rec_me.get('start_epoch') or 0)
    peers = []
    for r in _live_instances():
        if int(r.get('pid') or 0) == me:
            continue
        peers.append({'pid': int(r['pid']),
                      'kind': INSTANCE_KIND_APP if r.get('kind') == INSTANCE_KIND_APP else INSTANCE_KIND_DEV,
                      'port': r.get('port'),
                      'start_epoch': int(r.get('start_epoch') or 0)})
    known = {p['pid'] for p in peers}
    for ap in _running_app_pids():
        if ap in known or not _pid_alive(ap):
            continue
        peers.append({'pid': ap, 'kind': INSTANCE_KIND_APP, 'port': None,
                      'start_epoch': _proc_start_epoch(ap) or 0})
    key = lambda p: (int(p.get('start_epoch') or 0), int(p['pid']))
    apps = sorted([p for p in peers if p['kind'] == INSTANCE_KIND_APP], key=key)
    devs = sorted([p for p in peers if p['kind'] == INSTANCE_KIND_DEV], key=key)
    if kind == INSTANCE_KIND_DEV and apps:
        # 用户日常用打包版，调试实例不要跟它抢双击。
        return False, {'pid': apps[0]['pid'], 'kind': INSTANCE_KIND_APP, 'port': apps[0].get('port')}
    if kind == INSTANCE_KIND_APP and apps and key(apps[0]) < (my_start, me):
        return False, {'pid': apps[0]['pid'], 'kind': INSTANCE_KIND_APP, 'port': apps[0].get('port')}
    if kind == INSTANCE_KIND_DEV and devs and key(devs[0]) < (my_start, me):
        return False, {'pid': devs[0]['pid'], 'kind': INSTANCE_KIND_DEV, 'port': devs[0].get('port')}
    return True, None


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


def _delayed_tcc_rescan() -> None:
    """首启先被 TCC 拦住、用户随后才点「允许」时，补一次全量扫描。

    首启扫描遇到「操作不允许」不会写任何文件，但会留下 firstrun_done='done'
    与 7 条系统自带文件；此后 first_run_need() 永远 false，界面就卡在 7。
    这里等窗口完全起来、权限也放行后检查一次：库还是很小就重置标记再扫一遍。
    只做一次（mac_tcc_rescan），用户以后清库仍走设置里的手动重建。
    """
    try:
        time.sleep(12)
        import brain
        st = brain._settings_read() or {}
        if st.get('mac_tcc_rescan'):
            return
        home = Path.home()
        roots = [home / 'Desktop', home / 'Documents', home / 'Downloads']
        readable = False
        for d in roots:
            try:
                if d.is_dir():
                    next(iter(d.iterdir()), None)
                    readable = True
                    break
            except (PermissionError, OSError):
                continue
        if not readable:
            _log('tcc-rescan: Desktop/Documents/Downloads 仍不可读，跳过')
            return
        if brain.FIRST_RUN.get('state') == 'busy':
            _log('tcc-rescan: 首启扫描还在跑，跳过')
            return
        try:
            n = brain._count_files(brain.conn())
        except Exception as e:
            _log('tcc-rescan: 读文件数失败：%r' % (e,))
            return
        if n >= 200:
            brain._settings_mark('mac_tcc_rescan', 1)
            return
        brain._settings_mark('mac_tcc_rescan', 1)
        brain._settings_mark('firstrun_done', 'empty')
        brain._log_file('tcc-rescan: 权限已放行但只有 %s 条，重新首启建库' % n)
        brain.first_run_auto()
    except Exception as e:
        _log('tcc-rescan 失败：%r' % (e,))


def _start_backend(port: int, headless: bool = False):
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
    # make_server 只负责 HTTP；实时索引要显式启动。放到后台线程，别让
    # 第一次建库/清旧记录挡住窗口出现。
    try:
        threading.Thread(target=brain.start_watcher, daemon=True,
                         name='memex-watch-boot').start()
    except Exception as e:
        _log('启动实时索引失败：%r' % (e,))
    # --serve 是 CI/排障用的纯后端：没有界面，也不该在 12 秒后替用户跑
    # 「TCC 补偿扫描 + first_run_auto」。那会在测试刚写入 scope/索引后抢着把
    # scope.json 覆盖成默认目录，导致 /api/update 的目标文件被判范围外（CI 红灯）。
    if not headless:
        try:
            threading.Thread(target=_delayed_tcc_rescan, daemon=True,
                             name='memex-tcc-rescan').start()
        except Exception as e:
            _log('启动 TCC 补偿扫描失败：%r' % (e,))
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
        # 热键让出时的说明（另一个实例持有），/api/env 与设置页要用。
        self.hotkey_foreign = None
        # 快搜窗被用户手动拖到的位置（cocoa 原点）；None = 每次唤出回屏幕上方居中
        self._quick_pos = None
        self._quitting = False
        self.status_item = None
        self._status_target = None
        self._scroll_monitor = None
        self._zoom_monitor = None
        self._tray_visible = True
        self._status_rebuilds = 0
        # 快搜窗（后端直出的 /mini，和 Windows 版同一份页面）
        self.base_url = ''
        self.quick_window = None
        self.quick_api = None
        self._quick_fails = 0
        # 页面最后一次报到的高度（空态 ~120，有结果时按行数长大）。建窗、唤出、
        # 0.6 秒复核都用它，避免任何一处写死 430 把空态又撑出白边。
        self._quick_h = QUICK_MIN_H
        self._quick_shown_once = False

    # ------------------------------------------------ P6g：macOS 全局双击
    def start_hotkeys(self):
        try:
            import brain
            import mac_hotkey
            if self.hotkey is not None:
                return self.hotkey.status()
            mine, owner = hotkey_arbitration()
            if not mine:
                # 轮询会听到所有进程的键态，两个实例会同时触发，只能靠仲裁让出。
                self.hotkey_foreign = owner or {}
                _log('hotkey yield -> pid %s (%s)'
                     % ((owner or {}).get('pid'), (owner or {}).get('kind')))
                return {'ok': False, 'foreign': True, 'owner': owner,
                        'err': '全局热键由另一个 Memex 实例响应'}
            st = brain._settings_read() or {}
            self.hotkey = mac_hotkey.MacHotkey(
                on_summon=lambda: self.show_quick(),
                on_detail=lambda: self._show_main(focus_search=False),
                log=_log,
            )
            r = self.hotkey.start(st.get('hotkey_mode') or brain._default_hotkey_mode(),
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

    def _install_scroll_bridge(self):
        """把 WKWebView 有时收不到的滚轮事件从 Cocoa 层补到网页。

        macOS 的 WKWebView 在部分 pywebview/Python 组合下不会把滚轮交给
        DOM（Windows WebView2 正常），表现为「列表能用方向键滚，但鼠标滚轮
        不动」。本地 NSEvent monitor 只观察、不拦截原生滚动；网页侧再根据
        最近 80ms 有没有收到原生 wheel 决定是否手动滚，避免双倍滚动。
        """
        if self._scroll_monitor is not None:
            return
        try:
            from AppKit import NSEvent, NSEventMaskScrollWheel
        except Exception:
            return

        def _on_scroll(event):
            try:
                # Cocoa 的 scrollingDeltaY 与 DOM WheelEvent.deltaY 方向相反：
                # 前者向上为正，后者向下为正。不取反会出现「滚轮一动，列表
                # 往反方向跳」；小 delta 的触控板尤其明显。
                dy = -float(event.scrollingDeltaY())
                if abs(dy) < 0.5:
                    return event
                # Ctrl+滚轮 / Cmd+滚轮是系统缩放手势，交给 WKWebView 自己处理。
                flags = int(event.modifierFlags())
                if flags & (1 << 18) or flags & (1 << 20):
                    return event
                win = event.window()
                if win is None:
                    return event
                cv = win.contentView()
                if cv is None:
                    return event
                # 滚轮事件的 locationInWindow 在部分 WKWebView 组合下是 (0,0)，
                # 直接用会把滚动送到左下角。鼠标当前位置才是用户真正在滚的地方。
                try:
                    from AppKit import NSEvent
                    screen_p = NSEvent.mouseLocation()
                    win_p = win.convertPoint_fromScreen_(screen_p)
                except Exception:
                    win_p = event.locationInWindow()
                p = cv.convertPoint_fromView_(win_p, None)
                h = float(cv.bounds().size.height)
                x, y = float(p.x), h - float(p.y)
                self._wheel_events = getattr(self, '_wheel_events', 0) + 1
                if self._wheel_events <= 3 or self._wheel_events % 30 == 0:
                    _log('native wheel #%d at %.0f,%.0f dy=%.2f' % (
                        self._wheel_events, x, y, dy))

                def _run():
                    try:
                        self.window.evaluate_js(
                            "(function(){var n=Date.now();"
                            "if(n-(window.__memexWheelAt||0)<80)return 'native';"
                            "if(window.__memexWheel){window.__memexWheel(%f,%f,%f);return 'bridge';}"
                            "return 'missing';})()"
                            % (x, y, dy))
                    except Exception as e:
                        _log('滚轮桥接失败：%r' % (e,))

                threading.Thread(target=_run, daemon=True,
                                 name='memex-wheel-bridge').start()
            except Exception as e:
                _log('滚轮事件读取失败：%r' % (e,))
            return event

        self._scroll_monitor = NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
            NSEventMaskScrollWheel, _on_scroll)
        _log('scroll bridge installed')

        def _check_bridge():
            time.sleep(3.0)
            try:
                r = self.window.evaluate_js("typeof window.__memexWheel")
                _log('scroll bridge js: %r' % (r,))
            except Exception as e:
                _log('scroll bridge js 检查失败：%r' % (e,))
        threading.Thread(target=_check_bridge, daemon=True,
                         name='memex-wheel-check').start()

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

    # ------------------------------------------------ 快搜窗（/mini）
    def _ensure_quick(self):
        """按需建快搜窗。

        页面用的是后端直出的 `/mini`（和 Windows 版快搜窗同一份 HTML/JS），
        所以前端一行都不用改，只要把 `window.pywebview.api` 那几个方法补齐。
        """
        if self.quick_window is not None:
            return self.quick_window
        if not self.base_url:
            return None
        import webview
        try:
            api = QuickApi(self)
            # 主窗 url 是 http://127.0.0.1:<port>/web/，快搜页是 /mini（平级，不在 /web 下），
            # 直接拼会变成 /web/mini 命中 404，所以只取 scheme://host:port 再补 /mini。
            from urllib.parse import urlsplit
            _sp = urlsplit(self.base_url)
            _mini = '%s://%s/mini' % (_sp.scheme, _sp.netloc)
            _x, _y = _quick_origin(QUICK_W, self._quick_h or QUICK_MIN_H)
            _kw = dict(width=QUICK_W, height=self._quick_h or QUICK_MIN_H,
                       min_size=(520, QUICK_MIN_H),
                       frameless=True, easy_drag=False, on_top=True,
                       resizable=False, js_api=api, x=_x, y=_y)
            # 必须在 webview.start() 之前建：cocoa 后端在 start 之后 create_window
            # 只产出 python 对象，NSWindow 不会真的出现（native 一直是 None）。
            try:
                self.quick_window = webview.create_window(
                    'Memex 快搜', _mini, hidden=True, **_kw)
            except TypeError:
                self.quick_window = webview.create_window('Memex 快搜', _mini, **_kw)
            self.quick_api = api
            _log('快搜窗已创建：%s' % (_mini,))
        except Exception as e:
            self._quick_fails += 1
            _log('快搜窗创建失败（第 %d 次）：%r' % (self._quick_fails, e))
            return None
        return self.quick_window

    def precreate_quick(self):
        """在 webview.start() 之前把快搜窗对象建好（cocoa 的硬性要求）。"""
        self._ensure_quick()
        return self.quick_window is not None

    def show_quick(self):
        """双击 Ctrl 的落点：显示快搜窗并把输入框聚焦、清空。"""
        w = self._ensure_quick()
        if w is None:
            return False
        self._quick_shown_once = True
        _log('快搜窗 show 于线程 %s' % (threading.current_thread().name,))
        # 不能用 pywebview 的 w.show()：它在非主线程会 callAfter + wait，而这套
        # cocoa 循环不给这个队列抽水，热键回调（polling 线程）会直接卡死在这里。
        # 沿用主窗 _force_front 的做法，直接操作 NSWindow。
        try:
            from AppKit import NSApp
            native = getattr(w, 'native', None)
            if native is not None:
                try:
                    native.setAlphaValue_(1.0)
                except Exception:
                    pass
                native.makeKeyAndOrderFront_(None)
                try:
                    if not native.isVisible():
                        # orderOut 之后光靠 orderFront 有时不认，掉回 pywebview 的
                        # show（此时已在主线程，不会再排队等自己）。
                        _log('orderFront 未生效，改用 window.show()')
                        w.show()
                except Exception:
                    pass
            else:
                w.show()
            try:
                NSApp.activateIgnoringOtherApps_(True)
            except Exception:
                pass
        except Exception as e:
            _log('快搜窗显示失败：%r' % (e,))
            return False
        # 热键回调若已在主线程，直接改几何最可靠（pywebview 在非主线程会 callAfter+wait，
        # 而 callAfter 在这套 cocoa 循环里不保证被抽干）。
        try:
            from PyObjCTools import AppHelper
            from Foundation import NSMakeRect
            native = getattr(w, 'native', None)
            x, y = _quick_origin(QUICK_W, self._quick_h or QUICK_MIN_H)

            def _frame():
                native.setFrame_display_(_quick_ns_rect(
                    QUICK_W, self._quick_h or QUICK_MIN_H,
                    getattr(self, '_quick_pos', None)), True)
                try:
                    native.setAlphaValue_(1.0)
                except Exception:
                    pass
                try:
                    from AppKit import NSApp
                    try:
                        NSApp.activateIgnoringOtherApps_(True)
                    except Exception:
                        pass
                except Exception:
                    pass
                try:
                    native.makeKeyAndOrderFront_(None)
                except Exception:
                    pass
                # 主窗在屏上时，光 orderFront 抢不到键盘焦点（打出来的字会跑到
                # 主窗搜索框）；用 makeKeyWindow 明确把 key 交给快搜窗。
                try:
                    native.makeKeyWindow()
                except Exception:
                    pass
                try:
                    native.orderFrontRegardless()
                except Exception:
                    pass
            if threading.current_thread() is threading.main_thread():
                _frame()
                _log('快搜窗几何已设（主线程直改 NSWindow）')
            else:
                AppHelper.callAfter(_frame)
        except Exception as e:
            _log('快搜窗几何设置失败：%r' % (e,))

        # 不再从后台线程 evaluate_js 抢焦点：/mini 页面自己会 focus 输入框，
        # 跨线程 evaluate_js 反而会把主线程的渲染事务堵住（第一次可用、第二次
        # 热键就再也不进来）。窗口 makeKey 之后键盘自然落在输入框上。

        # /mini 页面会按自己的内容改窗口尺寸（Windows 宿主那边它自己拉），
        # 在 cocoa 上会把 820×430 拉成细长条，所以显示后定一次尺寸并挪到屏幕上方居中。
        def _settle():
            time.sleep(0.6)

            def _apply():
                """0.6 秒后再确认一次几何（页面表格撑开会改高度）。

                只走 native NSWindow，不再调 w.resize/w.move：pywebview 的这
                两个方法在 cocoa 上会自己再排一轮主线程任务，和页面里的
                resize 抢，反而把窗口拉成细长条。
                """
                try:
                    native = getattr(w, 'native', None)
                    if native is None:
                        return
                    # 复核时用页面刚报到的高度，不要写死：唤出瞬间页面还在算
                    # 空态高度，此时钉一个固定值会把窗口从 120 又拉回 430。
                    _h = self._quick_h or QUICK_MIN_H
                    native.setFrame_display_(_quick_ns_rect(
                        QUICK_W, _h, getattr(self, '_quick_pos', None)), True)
                    f = native.frame()
                    _log('快搜窗几何复核：%dx%d @%d,%d' % (
                        int(f.size.width), int(f.size.height),
                        int(f.origin.x), int(f.origin.y)))
                except Exception as e:
                    _log('快搜窗定尺寸失败：%r' % (e,))
            try:
                from PyObjCTools import AppHelper
                AppHelper.callAfter(_apply)
            except Exception:
                _apply()
        threading.Thread(target=_settle, daemon=True,
                         name='memex-quick-settle').start()

        # 告诉页面「宿主又唤出了一次」：Windows 版 show 完就推 __onShow()，
        # 清空上次输入、回到空态、刷新最近记录/语言/引擎配置全靠它。之前 mac
        # 版没推，所以关掉再唤出还挂着上次的词（U11）。
        # 这里不能走 pywebview 的 evaluate_js（它拿信号量等结果，跨线程会把
        # 主线程的渲染事务堵死，热键就再也不进来），直接打 WKWebView 的
        # 异步接口：不等回调、不占线程、任何时候都安全。
        try:
            wv = getattr(self, '_quick_wkweb', None)
            if wv is None:
                # pywebview 的 cocoa 实现把真正的 WKWebView 挂在自己的
                # BrowserView 实例上（BrowserView.instances[uid].webview），
                # 这才是能执行 JS 的那个对象；NSWindow 的视图树里摸到的是
                # NSKVONotifying 代理，没有 evaluateJavaScript_。
                try:
                    from webview.platforms import cocoa as _cocoa
                    uid = getattr(w, 'uid', None)
                    bv = _cocoa.BrowserView.instances.get(uid) if uid is not None else None
                    wv = getattr(bv, 'webview', None)
                except Exception as e:
                    _log('快搜窗取 BrowserView 失败：%r' % (e,))
                if wv is None:
                    from WebKit import WKWebView
                    n0 = getattr(w, 'native', None)
                    queue = [n0.contentView() if n0 is not None else None]
                    guard = 0
                    while queue and wv is None and guard < 300:
                        guard += 1
                        v = queue.pop(0)
                        if v is None:
                            continue
                        try:
                            if v.isKindOfClass_(WKWebView) and hasattr(v, 'evaluateJavaScript_'):
                                wv = v
                                break
                        except Exception:
                            pass
                        try:
                            queue.extend(list(v.subviews() or []))
                        except Exception:
                            pass
                self._quick_wkweb = wv
            if wv is not None:
                _js = 'window.__onShow&&window.__onShow()'
                try:
                    wv.evaluateJavaScript_(_js)
                except Exception:
                    wv.evaluateJavaScript_completionHandler_(_js, None)
                _log('快搜窗已推 __onShow（WKWebView 异步）')
            else:
                _log('快搜窗找不到可用的 WKWebView，跳过 __onShow')
        except Exception as e:
            _log('快搜窗 __onShow 推送失败：%r' % (e,))
        return True

    def hide_quick(self):
        w = self.quick_window
        if w is None:
            return False
        # 页面刚加载时（create_window(hidden=True) 的阶段）就会自己调一次
        # API.hide()，那会儿 pywebview 那层代理还没接上 native，调
        # setFrameOrigin_ 会抛 'NoneType' object has no attribute 'frame'。
        # 窗口本来就是隐藏的，直接静默返回，别在启动日志里打一条异常。
        if not getattr(self, '_quick_shown_once', False):
            return True
        # 不用 orderOut：cocoa 上被 orderOut 过的窗口再 orderFront 常常不认
        # （isVisible 说 true、屏幕上却没有）。改成「透明 + 挪到屏幕左侧外面」，
        # 窗口状态始终是活的，下次挪回来就行。
        # 所有 AppKit 调用必须在主线程：页面 JS 调 API.hide() 时走的是 webview
        # 的线程，从那里改 NSWindow 会把主线程的渲染事务卡住（下一轮热键就再
        # 也进不来，日志断流）。
        def _hide():
            # 两个动作各自容错：/mini 页面在启动早期（native 还没绑定、或
            # pywebview 内部对象还在半初始化）就会调 API.hide()，那种时候
            # setFrameOrigin_ 可能抛 'NoneType' object has no attribute 'frame'。
            # 隐藏不是关键路径，失败一律只记 debug，别在日志里报"失败"吓人。
            ok = False
            try:
                native = getattr(w, 'native', None)
                if native is None:
                    return False
                try:
                    native.setAlphaValue_(0.0)
                    ok = True
                except Exception:
                    pass
                try:
                    from Foundation import NSMakePoint
                    native.setFrameOrigin_(NSMakePoint(-QUICK_W - 200, 140))
                except Exception as e:
                    _log('快搜窗移屏异常（已忽略，alpha 已置 0）：%r' % (e,))
                if ok:
                    _log('快搜窗已隐藏（alpha=0 + 移出屏外）')
                return ok
            except Exception as e:
                _log('快搜窗隐藏异常（已忽略）：%r' % (e,))
                return False
                return False

        if threading.current_thread() is threading.main_thread():
            return _hide()
        try:
            from PyObjCTools import AppHelper
            AppHelper.callAfter(_hide)
            return True
        except Exception as e:
            _log('快搜窗隐藏调度失败：%r' % (e,))
            return False

    def _open_detail(self, q: str = ''):
        """快搜窗里按 Tab / Ctrl+Enter 点「详细搜索」：关快搜 → 开主窗并带上关键词。

        三条路都踩过了，结论写在这里，别再试错：
        1. `load_url('/web/?q=...')` 整页导航 → 8877 全 000（进程被导航带崩）。
        2. `window.evaluate_js()` → pywebview 内部是 `callAfter(eval)` + `Semaphore.acquire()`，
           主线程调用必死锁。
        3. 页面 `API.detail()` 是从 **webview 线程** 回来的；在这个线程里直接 `_show_main()`
           就是非主线程碰 AppKit，进程会直接消失（日志停在 "show main"，没有 traceback）。
           所以整个动作（隐藏快搜 + 显示主窗 + 塞词）必须整体回主线程执行。

        带词用底层 WKWebView 的异步接口 `evaluateJavaScript_completionHandler_`，不阻塞。
        """
        def _all():
            try:
                self.hide_quick()
                self._show_main(focus_search=True)
            except Exception as e:
                _log('打开主窗失败：%r' % (e,))
                return
            if not q:
                return
            try:
                import json as _json
                js = (
                    "(function(q){"
                    "var el=document.querySelector('input[type=search],input[type=text],input');"
                    "if(!el)return 'no-input';"
                    "var proto=(el.tagName==='TEXTAREA')?window.HTMLTextAreaElement.prototype"
                    ":window.HTMLInputElement.prototype;"
                    "var setter=Object.getOwnPropertyDescriptor(proto,'value').set;"
                    "setter.call(el,q);"
                    "el.dispatchEvent(new Event('input',{bubbles:true}));"
                    "el.dispatchEvent(new Event('change',{bubbles:true}));"
                    "el.focus();"
                    "return 'ok';"
                    "})(%s)" % _json.dumps(q, ensure_ascii=False)
                )
                wv = getattr(getattr(self.window, 'gui', None), 'webview', None)
                if wv is None:
                    wv = self._find_wkwebview()
                if wv is not None:
                    wv.evaluateJavaScript_completionHandler_(js, None)
                    _log('带词塞入主窗搜索框（WKWebView 异步）：q=%r' % (q,))
                    return
                # 退路：另起线程调 pywebview 的 evaluate_js。
                # 它内部是 callAfter + Semaphore.acquire()，**只要调用方不是主线程**
                # 就不会死锁：任务排到主线程，主线程跑完执行它并 release，线程拿到结果返回。
                # 主线程自己调会等自己，才是死锁。
                def _bg():
                    try:
                        r = self.window.evaluate_js(js)
                        _log('带词塞入主窗搜索框（后台线程 evaluate_js）：q=%r -> %r' % (q, r))
                    except Exception as e:
                        _log('带词塞入（后台线程）失败：%r' % (e,))
                threading.Thread(target=_bg, daemon=True,
                                 name='memex-detail-js').start()
            except Exception as e:
                _log('带词塞入主窗失败：%r' % (e,))

        if threading.current_thread() is threading.main_thread():
            _all()
        else:
            try:
                from PyObjCTools import AppHelper
                AppHelper.callAfter(_all)
            except Exception:
                _all()
        return True

    def _find_wkwebview(self):
        """在 native NSWindow 的视图树里找 WKWebView。

        pywebview 的 `window.gui` 在某些构建里为 None（gui 由 create 之后才赋值），
        但 native 一定在。直接按类名遍历子视图，比猜 pywebview 内部字段稳。
        只能在主线程调用。
        """
        try:
            native = getattr(self.window, 'native', None)
            if native is None:
                _log('诊断：window.native is None（type=%r, gui=%r）' % (
                    type(self.window).__name__, type(getattr(self.window, 'gui', None)).__name__))
                return None
            root = native.contentView()
            if root is None:
                _log('诊断：contentView is None（native=%s）' % (native.className(),))
                return None
            stack = [root] if root is not None else []
            seen = 0
            names = []
            while stack and seen < 500:
                v = stack.pop()
                seen += 1
                try:
                    if v is None:
                        continue
                    nm = str(v.className())
                    if len(names) < 12:
                        names.append(nm)
                    if 'WKWebView' in nm:
                        return v
                    subs = v.subviews()
                    if subs:
                        stack.extend(list(subs))
                except Exception:
                    continue
            _log('诊断：视图树里没找到 WKWebView，seen=%d 类名样本=%r' % (seen, names))
        except Exception as e:
            _log('查找 WKWebView 失败：%r' % (e,))
        return None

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
            if self.hotkey_foreign:
                return {'ok': False, 'trusted': False, 'monitor': False,
                        'foreign': True, 'owner': self.hotkey_foreign}
            return {'ok': False, 'trusted': False, 'monitor': False}
        return self.hotkey.status()

    def hotkey_force_takeover(self):
        """设置页「强制接管」按钮：无视其它实例，本进程立刻抢回全局热键。

        等价于启动时带 MEMEX_HOTKEY_FORCE=1；只在本次运行内生效，不写盘。
        """
        global _hotkey_force_inproc
        try:
            if self.hotkey is not None:
                return {'ok': True, 'status': self.hotkey_status()}
            _hotkey_force_inproc = True
            self.hotkey_foreign = None
            r = self.start_hotkeys()
            ok = self.hotkey is not None and bool((r or {}).get('ok', True))
            _log('hotkey force takeover -> ok=%s' % ok)
            return {'ok': ok, 'status': self.hotkey_status()}
        except Exception as e:
            _log('强制接管热键失败：%r' % (e,))
            return {'ok': False, 'err': str(e), 'status': self.hotkey_status()}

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

    # ------------------------------------------------ Mac 原生菜单 / Quick Look
    def show_main(self):
        self._show_main(focus_search=False)
        return True

    def open_settings(self):
        """菜单「设置…」：把已有窗口带到前台并切到设置页。"""
        self._show_main(focus_search=False)

        def _go():
            try:
                self.window.evaluate_js(
                    "window.location.href='/web/?panel=settings';")
            except Exception as e:
                _log('打开设置页失败：%r' % (e,))

        threading.Thread(target=_go, daemon=True, name='memex-open-settings').start()
        return True

    def open_manual(self):
        try:
            import subprocess
            subprocess.Popen(['open', 'https://manual.memex.de5.net/'])
            return True
        except Exception as e:
            _log('打开使用手册失败：%r' % (e,))
            return False

    def quick_look(self, p: str):
        """选中文件按空格：调用系统 Quick Look，不启动 Office / 预览编辑器。"""
        try:
            if not p or not os.path.exists(p):
                return False
            import subprocess
            subprocess.Popen(['qlmanage', '-p', p],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception as e:
            _log('Quick Look 失败：%r' % (e,))
            return False

    def _install_zoom_bridge(self):
        """触控板双指捏合 → 界面缩放（Mac 用户肌肉记忆）。"""
        if getattr(self, '_zoom_monitor', None) is not None:
            return
        try:
            from AppKit import NSEvent, NSEventMaskMagnify
        except Exception:
            return

        def _on_magnify(event):
            try:
                m = float(event.magnification())
                if abs(m) >= 0.01:
                    self.zoom_ui(m * 100.0)
            except Exception as e:
                _log('捏合缩放失败：%r' % (e,))
            return event

        self._zoom_monitor = NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
            NSEventMaskMagnify, _on_magnify)
        _log('zoom bridge installed')

    def _install_dev_error_hook(self):
        """MEMEX_DEV=1 时把页面 JS 错误回传到 /api/dev/log，便于无人值守排障。"""
        if (os.environ.get('MEMEX_DEV') or '') != '1':
            return
        js = r"""
(function(){
  if (window.__memexDevHooked) return;
  window.__memexDevHooked = true;
  function post(kind, msg, extra){
    try {
      fetch('/api/dev/log', {method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({kind:kind, msg:String(msg||'').slice(0,3000),
                              extra: extra ? String(extra).slice(0,4000) : null,
                              url: location.href, ts: Date.now()})});
    } catch(e) {}
  }
  window.addEventListener('error', function(e){
    post('error', (e.message||'') + ' @' + (e.filename||'') + ':' + (e.lineno||0) + ':' + (e.colno||0),
         e.error && e.error.stack);
  });
  window.addEventListener('unhandledrejection', function(e){
    post('unhandledrejection', (e.reason && (e.reason.stack || e.reason.message)) || e.reason);
  });
  var oe = console.error;
  console.error = function(){
    post('console.error', Array.prototype.map.call(arguments, String).join(' '));
    return oe.apply(console, arguments);
  };
  post('ready', 'dev error hook installed');
})();
"""
        try:
            self.window.evaluate_js(js)
            _log('dev error hook installed')
        except Exception as e:
            _log('dev error hook 安装失败：%r' % (e,))

    def zoom_ui(self, delta: float):
        """Cmd+= / Cmd+- / 捏合：改 documentElement.style.zoom 并落盘。

        这里不经过 React state（菜单调用发生在原生线程），但写的是同一个
        CSS 变量；设置页下次打开会从 settings.json 读到新值。
        """
        try:
            js = (
                "(function(){var z=parseFloat(document.documentElement.style.zoom)||1;"
                "z=Math.min(2,Math.max(0.8,z+(%f)/100));"
                "if(window.__memexZoom){window.__memexZoom(z*100);}else{"
                "document.documentElement.style.zoom=String(z);"
                "try{localStorage.setItem('sb_ui_zoom',String(Math.round(z*100)));}catch(e){}}"
                "try{fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},"
                "body:JSON.stringify({ui_zoom:Math.round(z*100)})});}catch(e){}"
                "return Math.round(z*100);})()" % float(delta)
            )
            def _run():
                try:
                    self.window.evaluate_js(js)
                except Exception as e:
                    _log('界面缩放失败：%r' % (e,))
            threading.Thread(target=_run, daemon=True,
                             name='memex-zoom').start()
            return True
        except Exception as e:
            _log('界面缩放调度失败：%r' % (e,))
            return False

    def zoom_reset(self):
        try:
            js = (
                "(function(){if(window.__memexZoom){window.__memexZoom(100);}else{"
                "document.documentElement.style.zoom='1';"
                "try{localStorage.setItem('sb_ui_zoom','100');}catch(e){}}"
                "try{fetch('/api/settings',{method:'POST',headers:{'Content-Type':'application/json'},"
                "body:JSON.stringify({ui_zoom:100})});}catch(e){}return 100;})()"
            )
            def _run():
                try:
                    self.window.evaluate_js(js)
                except Exception as e:
                    _log('恢复界面缩放失败：%r' % (e,))
            threading.Thread(target=_run, daemon=True,
                             name='memex-zoom-reset').start()
            return True
        except Exception as e:
            _log('恢复界面缩放调度失败：%r' % (e,))
            return False

    def full_disk_access_status(self):
        """完全磁盘访问（TCC）体检。

        macOS 会把 Desktop / Documents / Downloads 保护起来；未授权时
        os.listdir 会抛 PermissionError，索引数量少但用户不知道为什么。
        """
        home = os.path.expanduser('~')
        blocked = []
        for rel in ('Desktop', 'Documents', 'Downloads'):
            p = os.path.join(home, rel)
            if not os.path.isdir(p):
                continue
            try:
                os.listdir(p)
            except PermissionError:
                blocked.append(p)
            except OSError:
                pass
        return {'needed': bool(blocked), 'paths': blocked, 'granted': not bool(blocked)}

    def _cg_preflight_screen(self):
        try:
            fw = ctypes.CDLL(
                '/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
            fw.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
            return bool(fw.CGPreflightScreenCaptureAccess())
        except Exception:
            return False

    def screen_recording_status(self):
        granted = self._cg_preflight_screen()
        return {'granted': granted, 'needed': not granted}

    def request_screen_recording(self):
        """触发系统屏幕录制授权框，然后打开系统设置对应页。"""
        granted = self._cg_preflight_screen()
        if not granted:
            try:
                fw = ctypes.CDLL(
                    '/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
                fw.CGRequestScreenCaptureAccess.restype = ctypes.c_bool
                granted = bool(fw.CGRequestScreenCaptureAccess())
            except Exception as e:
                _log('请求屏幕录制权限失败：%r' % (e,))
        self.open_screen_recording()
        return {'granted': bool(granted), 'needed': not bool(granted)}

    def open_screen_recording(self):
        try:
            import subprocess
            subprocess.Popen([
                'open',
                'x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture',
            ])
            return True
        except Exception as e:
            _log('打开屏幕录制设置失败：%r' % (e,))
            return False

    def accessibility_status(self):
        try:
            fw = ctypes.CDLL(
                '/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
            fw.AXIsProcessTrusted.restype = ctypes.c_bool
            granted = bool(fw.AXIsProcessTrusted())
        except Exception:
            granted = False
        return {'granted': granted, 'needed': not granted, 'optional': True}

    def permission_status(self):
        """一次返回 Mac 首次引导/设置页需要的权限状态。"""
        try:
            fda = self.full_disk_access_status()
        except Exception as e:
            fda = {'needed': True, 'paths': [], 'granted': False, 'err': str(e)}
        try:
            sr = self.screen_recording_status()
        except Exception:
            sr = {'granted': False, 'needed': True}
        try:
            ax = self.accessibility_status()
        except Exception:
            ax = {'granted': False, 'needed': True, 'optional': True}
        return {'ok': True, 'full_disk_access': fda,
                'screen_recording': sr, 'accessibility': ax}

    def open_full_disk_access(self):
        try:
            import subprocess
            subprocess.Popen([
                'open',
                # Ventura+ 的系统设置扩展；旧系统会忽略扩展段，仍落到隐私页。
                'x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_AllFiles',
            ])
            return True
        except Exception as e:
            _log('打开完全磁盘访问设置失败：%r' % (e,))
            return False

    def _app_bundle_path(self):
        try:
            exe = os.path.realpath(sys.executable)
            idx = exe.find('/Contents/MacOS/')
            return exe[:idx] if idx > 0 else '/Applications/Memex.app'
        except Exception:
            return '/Applications/Memex.app'

    def _launch_agent_plist(self, app: str) -> str:
        # --autostart：登录后在后台静默启动，不弹主窗口，菜单栏/热键待命。
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
            '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict>'
            '<key>Label</key><string>com.memex.app</string>'
            '<key>ProgramArguments</key><array>'
            '<string>/usr/bin/open</string><string>-a</string>'
            '<string>%s</string><string>--args</string>'
            '<string>--autostart</string></array>'
            '<key>RunAtLoad</key><true/>'
            '</dict></plist>\n' % app.replace('&', '&amp;'))

    def _sync_autostart_path(self, p: Path) -> None:
        """登录项存在但 App 被移动/还是旧版不静默启动时，自动重写为当前路径。"""
        try:
            if not p.is_file():
                return
            app = self._app_bundle_path()
            want = self._launch_agent_plist(app)
            if p.read_text(encoding='utf-8') != want:
                p.write_text(want, encoding='utf-8')
                _log('已同步登录启动项路径：%s' % app)
        except Exception as e:
            _log('同步登录启动项失败：%r' % (e,))

    def get_autostart(self):
        """登录时启动：用 LaunchAgent 而不是私有 API，免签名也能工作。"""
        p = Path(os.path.expanduser('~/Library/LaunchAgents/com.memex.app.plist'))
        if p.is_file():
            self._sync_autostart_path(p)
        return {'on': p.is_file(), 'source': 'launchagent' if p.is_file() else ''}

    def set_autostart(self, enabled: bool):
        p = Path(os.path.expanduser('~/Library/LaunchAgents/com.memex.app.plist'))
        detail = ''
        try:
            import subprocess
            uid = os.getuid()
            if enabled:
                p.parent.mkdir(parents=True, exist_ok=True)
                app = self._app_bundle_path()
                p.write_text(self._launch_agent_plist(app), encoding='utf-8')
                # 只写 plist 不会让 launchd 立刻接管；bootstrap 一次才算真的
                # 「登录时启动」。已在运行时重复 bootstrap 会报 EIO，属正常。
                r = subprocess.run(
                    ['launchctl', 'bootstrap', 'gui/%d' % uid, str(p)],
                    capture_output=True, text=True, timeout=15)
                if r.returncode != 0 and 'already' not in (r.stderr or '').lower():
                    detail = (r.stderr or '').strip()
                    _log('launchctl bootstrap 提示：%s' % detail)
            else:
                subprocess.run(
                    ['launchctl', 'bootout', 'gui/%d' % uid, str(p)],
                    capture_output=True, text=True, timeout=15)
                try:
                    p.unlink()
                except FileNotFoundError:
                    pass
            out = {'ok': True, 'on': bool(enabled)}
            if detail:
                out['detail'] = detail
            return out
        except Exception as e:
            _log('设置登录启动失败：%r' % (e,))
            return {'ok': False, 'on': p.is_file(), 'err': str(e)}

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

    def open_path(self, p: str):
        """用系统默认应用打开文件/文件夹（原生桥，避免走 HTTP 的白名单限制）。"""
        try:
            if not p:
                return False
            q = os.path.expanduser(str(p))
            if not os.path.exists(q):
                return False
            import subprocess
            subprocess.Popen(['open', q])
            return True
        except Exception as e:
            _log('open_path 失败：%r' % (e,))
            return False

    def set_dark(self, _dark: bool, _bg: str | None = None):
        # macOS 用系统原生标题栏，窗口外框由系统画；前端调这个只是保持接口一致。
        return True

    def open_mini(self):
        """顶栏快搜窗按钮：和双击 Ctrl 走同一条 show_quick 路线。

        调用方是 webview 的 JS 桥线程，AppKit 操作必须回主线程；主窗不收起
        （mac 的快搜窗是悬浮窗，Esc 关掉后用户还在原界面）。
        """
        try:
            from PyObjCTools import AppHelper
            if threading.current_thread() is threading.main_thread():
                return bool(self.show_quick())
            AppHelper.callAfter(self.show_quick)
            return True
        except Exception as e:
            _log('open_mini 失败：%r' % (e,))
            return False

    # ------------------------------------------------ 悬浮球（mac_ball.py）
    _BALL_TAGS = ('search', 'detail', 'snip', 'translate', 'settings', 'hide')

    def ball_action_tag(self, key):
        try:
            return self._BALL_TAGS.index(str(key))
        except Exception:
            return 0

    def ball_action_key(self, tag):
        try:
            return self._BALL_TAGS[int(tag)]
        except Exception:
            return ''

    def ball_labels(self):
        try:
            import floating_ball
            return floating_ball.ball_labels()
        except Exception:
            return {'search': '🔍 Open quick search', 'detail': '🔎 Full search window',
                    'snip': '✂️ Screenshot', 'translate': '🌐 Translate',
                    'settings': '⚙️ Settings', 'hide': '❌ Hide floating ball'}

    def ball_menu_target(self):
        import mac_ball
        return mac_ball._state.get('target')

    def _quick_is_visible(self):
        w = self.quick_window
        native = getattr(w, 'native', None)
        if native is None or not getattr(self, '_quick_shown_once', False):
            return False
        try:
            return bool(float(native.alphaValue()) > 0.5 and native.isVisible())
        except Exception:
            return False

    def _sync_floating_ball(self, enabled):
        import mac_ball
        if not enabled:
            mac_ball.hide_ball()
            return
        import brain
        try:
            st = brain._settings_read()
        except Exception:
            st = {}
        _log('悬浮球同步 enabled=%r pos=%r,%r' % (
            bool(enabled), st.get('floating_ball_x'), st.get('floating_ball_y')))
        mac_ball.show_ball(self, st.get('floating_ball_x'), st.get('floating_ball_y'))

    def apply_floating_ball(self, enabled):
        """settings POST 钩子：可能来自 HTTP 线程，AppKit 操作回主线程。"""
        def _do():
            try:
                self._sync_floating_ball(bool(enabled))
            except Exception as e:
                _log('悬浮球同步失败：%r' % (e,))
        try:
            from PyObjCTools import AppHelper
            if threading.current_thread() is threading.main_thread():
                _do()
            else:
                AppHelper.callAfter(_do)
        except Exception:
            _do()

    def on_ball_pos(self, x, y):
        def _save():
            try:
                import brain
                brain._settings_update({
                    'floating_ball_x': int(round(x)),
                    'floating_ball_y': int(round(y)),
                })
                _log('悬浮球位置已保存：%d,%d' % (round(x), round(y)))
            except Exception as e:
                _log('保存悬浮球位置失败：%r' % (e,))
        threading.Thread(target=_save, daemon=True, name='memex-ball-pos').start()

    def _open_main_panel(self, panel):
        """显示主窗并落到指定弹层（translate / settings）。"""
        self._show_main()
        try:
            import json as _json
            url = '%s?panel=%s' % (self.base_url, panel)
            js = 'window.location.href=%s;' % _json.dumps(url, ensure_ascii=False)
            wv = getattr(getattr(self.window, 'gui', None), 'webview', None)
            if wv is None:
                try:
                    from webview.platforms import cocoa as _cocoa
                    uid = getattr(self.window, 'uid', None)
                    bv = _cocoa.BrowserView.instances.get(uid) if uid is not None else None
                    wv = getattr(bv, 'webview', None)
                except Exception as e:
                    _log('主窗取 BrowserView 失败：%r' % (e,))
            if wv is None:
                wv = self._find_wkwebview()
            if wv is not None:
                try:
                    wv.evaluateJavaScript_completionHandler_(js, None)
                except Exception:
                    wv.evaluateJavaScript_(js)
                _log('主窗跳转面板：%s' % panel)
            else:
                _log('主窗找不到 WKWebView，无法跳转面板 %s' % panel)
        except Exception as e:
            _log('主窗跳转面板失败（%s）：%r' % (panel, e))

    def on_ball_action(self, key):
        key = str(key or '')
        _log('悬浮球动作：%s' % key)
        try:
            if key == 'search':
                if self._quick_is_visible():
                    self.hide_quick()
                else:
                    self.show_quick()
            elif key == 'detail':
                self._show_main()
            elif key == 'snip':
                import snip_ocr
                threading.Thread(
                    target=lambda: snip_ocr.trigger_snip(on_done=None, do_ocr=False),
                    daemon=True, name='memex-ball-snip').start()
            elif key == 'translate':
                self._open_main_panel('translate')
            elif key == 'settings':
                self._open_main_panel('settings')
            elif key == 'hide':
                try:
                    import brain
                    brain._settings_update({'floating_ball': False})
                except Exception:
                    pass
                import mac_ball
                mac_ball.hide_ball()
        except Exception as e:
            _log('悬浮球动作失败（%s）：%r' % (key, e))

    def set_tray_visible(self, visible: bool):
        """macOS 的托盘对应菜单栏 NSStatusItem；设置页开关可即时生效。"""
        try:
            from PyObjCTools import AppHelper
            self._tray_visible = bool(visible)
            AppHelper.callAfter(self._set_status_visible, bool(visible))
            return True
        except Exception as e:
            _log('菜单栏图标切换失败：%r' % (e,))
            return False

    def _set_status_visible(self, visible: bool):
        try:
            from AppKit import NSStatusBar, NSVariableStatusItemLength
            if not visible:
                if self.status_item is not None:
                    NSStatusBar.systemStatusBar().removeStatusItem_(self.status_item)
                    self.status_item = None
                return
            if self.status_item is not None:
                return
            from AppKit import NSMenu, NSMenuItem, NSObject

            class _StatusTarget(NSObject):
                def showMain_(self, _sender):
                    self.api._show_main(focus_search=False)

                def quickSearch_(self, _sender):
                    self.api.show_quick()

                def openSettings_(self, _sender):
                    self.api.open_settings()

                def quitApp_(self, _sender):
                    self.api._quitting = True
                    from AppKit import NSApp
                    NSApp.terminate_(None)

            target = _StatusTarget.alloc().init()
            target.api = self
            self._status_target = target
            # 菜单栏项必须有宽度；NSSquareStatusItemLength 在部分 Python 绑定里
            # 取不到，取不到就用固定 26pt。VariableLength + 一张 18pt 图在
            # macOS 26 上曾出现过「创建成功但宽度 0、肉眼看不见」。
            try:
                from AppKit import NSSquareStatusItemLength
                length = NSSquareStatusItemLength
            except Exception:
                length = 26.0
            item = NSStatusBar.systemStatusBar().statusItemWithLength_(length)
            if item is None:
                _log('菜单栏状态项创建失败：statusItemWithLength 返回 nil')
                return
            item.setVisible_(True)
            try:
                from AppKit import NSImage, NSSize
                img = None
                kind = ''
                # 1) 优先用 SF Symbol + 模板化：macOS 菜单栏的标准做法，
                #    会自动适配深浅色菜单栏，比彩色 App 图标更原生。
                try:
                    img = NSImage.imageWithSystemSymbolName_accessibilityDescription_(
                        'text.magnifyingglass', 'Memex')
                    if img is not None:
                        img.setTemplate_(True)
                        kind = 'symbol-template'
                except Exception:
                    img = None
                # 2) 旧系统没有该 SF Symbol 时回退到 app 自带 icns。
                if img is None:
                    icon_path = ''
                    try:
                        from Foundation import NSBundle
                        icon_path = NSBundle.mainBundle().pathForResource_ofType_(
                            'icon', 'icns') or ''
                    except Exception:
                        icon_path = ''
                    if icon_path and os.path.exists(icon_path):
                        try:
                            img = NSImage.alloc().initWithContentsOfFile_(icon_path)
                            kind = 'icns'
                        except Exception:
                            img = None
                if img is not None:
                    img.setSize_(NSSize(18, 18))
                    item.button().setImage_(img)
                    item.button().setImagePosition_(1)   # NSImageOnly
                    item.button().setTitle_('')
                    item.button().setImageScaling_(2)    # NSImageScaleProportionallyDown
                else:
                    item.button().setTitle_('M')
                item.button().setToolTip_('Memex %s' % __import__('brain').APP_VERSION)
                _log('菜单栏状态项已创建：kind=%s image=%r width=%r alpha=%r' % (
                    kind, img is not None, float(item.button().frame().size.width),
                    _img_alpha_ratio(img) if img is not None else -1.0))
            except Exception as e:
                _log('菜单栏图标设置失败（回退文字 M）：%r' % (e,))
                try:
                    item.button().setTitle_('M')
                except Exception:
                    pass
            menu = NSMenu.alloc().initWithTitle_('Memex')
            quick = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('quick_search'), 'quickSearch:', 'f')
            quick.setTarget_(target)
            menu.addItem_(quick)
            show = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('show'), 'showMain:', '')
            show.setTarget_(target)
            menu.addItem_(show)
            settings = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('settings'), 'openSettings:', ',')
            settings.setTarget_(target)
            menu.addItem_(settings)
            menu.addItem_(NSMenuItem.separatorItem())
            quit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                _mt('quit'), 'quitApp:', 'q')
            quit_item.setTarget_(target)
            menu.addItem_(quit_item)
            item.setMenu_(menu)
            self.status_item = item
            # 再排一次：某些 macOS 版本在 NSApp 尚未 finishLaunching 时
            # statusItem 会先创建成功、随后被状态栏丢弃。1.5 秒后确认还在，
            # 不在就重建（这里不递归调用自身，直接检查 status_item）。
            try:
                from PyObjCTools import AppHelper
                AppHelper.callLater(1.5, self._ensure_status_item)
            except Exception:
                pass
        except Exception as e:
            _log('菜单栏图标安装失败：%r' % (e,))

    def _ensure_status_item(self):
        """启动早期创建的状态项可能还没挂上状态栏，延迟确认一次。"""
        if not getattr(self, '_tray_visible', False):
            return
        try:
            from AppKit import NSStatusBar
            item = self.status_item
            if item is not None:
                try:
                    if item.button() is not None and item.button().window() is not None:
                        return
                except Exception:
                    pass
            if getattr(self, '_status_rebuilds', 0) >= 2:
                _log('菜单栏状态项仍不可见，停止重建')
                return
            self._status_rebuilds = getattr(self, '_status_rebuilds', 0) + 1
            self.status_item = None
            self._set_status_visible(True)
            _log('菜单栏状态项重建完成（第 %d 次）' % self._status_rebuilds)
        except Exception as e:
            _log('菜单栏状态项重建失败：%r' % (e,))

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


class QuickApi:
    """快搜窗（`/mini`）的原生桥。

    页面里会调 `API.hide()` / `API.resize(h)` / `API.open_path` / `API.reveal` /
    `API.detail` / `API.new_window` / `API.set_dark`；Windows 版由 app_window
    提供，Mac 这版照最小集合补齐，缺的方法一律返回 False 而不是抛异常
    （页面里是 `API && API.xxx` 判断，抛异常会把那一屏的键盘处理打断）。
    """

    def __init__(self, host: MacApi) -> None:
        self._host = host
        # 拖动锚点：[x, y]，Cocoa 屏幕坐标（左下原点）。每次 pointerdown 重取。
        self._drag_origin = None

    def _on_main(self, fn) -> None:
        """把 AppKit 调用送回主线程。非主线程碰 NSWindow 会静默卡死渲染事务。"""
        if threading.current_thread() is threading.main_thread():
            try:
                fn()
            except Exception as e:
                _log('快搜窗主线程调用失败：%r' % (e,))
            return
        try:
            from PyObjCTools import AppHelper
            AppHelper.callAfter(fn)
        except Exception as e:
            _log('快搜窗 callAfter 失败：%r' % (e,))

    # 拖动：页面在 pointerdown 时 drag_begin() 记锚点，pointermove 每帧
    # drag_by(dx, dy) 按**位移增量**挪窗。这里故意不用 Windows 版那套
    # 「绝对屏幕坐标 + devicePixelRatio」：Cocoa 是左下原点，Retina 下
    # 前端 screenX 和点也未必 1:1，换算错一次窗口就会跳到半屏外。
    def drag_begin(self):
        def _do():
            try:
                w2 = self._host.quick_window
                native = getattr(w2, 'native', None) if w2 is not None else None
                if native is None:
                    return
                f = native.frame()
                self._drag_origin = [float(f.origin.x), float(f.origin.y)]
            except Exception as e:
                _log('快搜窗 drag_begin 失败：%r' % (e,))
        self._on_main(_do)
        return True

    def drag_by(self, dx=0, dy=0):
        try:
            dx = float(dx or 0)
            dy = float(dy or 0)
        except Exception:
            return False

        def _do():
            try:
                w2 = self._host.quick_window
                native = getattr(w2, 'native', None) if w2 is not None else None
                if native is None:
                    return
                if not self._drag_origin:
                    f = native.frame()
                    self._drag_origin = [float(f.origin.x), float(f.origin.y)]
                # 页面 y 向下增大，Cocoa y 向上增大，所以是 base_y - dy
                nx = self._drag_origin[0] + dx
                ny = self._drag_origin[1] - dy
                native.setFrameOrigin_((nx, ny))
                # 记住用户手动拖到的位置：下次唤出沿用，不再弹回屏幕居中
                self._host._quick_pos = [nx, ny]
            except Exception as e:
                _log('快搜窗 drag_by 失败：%r' % (e,))
        self._on_main(_do)
        return True

    # 窗口本体
    def hide(self):
        return self._host.hide_quick()

    def close_window(self):
        return self._host.hide_quick()

    def resize(self, h):
        # 页面按实测内容高度调 resize(h)：空态约 120（只有搜索框+一行提示），
        # 结果多时按行数长大。这里**不要**再抬到 430——那是「唤出后大半屏白」的
        # 直接原因。只做两件事：压到 [QUICK_MIN_H, 屏幕可用高] 区间、记住最后一个值
        # （建窗/唤出/0.6 秒复核都读它）。
        try:
            h = float(h)
            cap = QUICK_H_FALLBACK
            try:
                from AppKit import NSScreen
                scr = NSScreen.mainScreen()
                if scr is not None:
                    cap = int(scr.visibleFrame().size.height - 180)
            except Exception:
                pass
            h = int(max(QUICK_MIN_H, min(max(QUICK_MIN_H, cap), h)))
            self._host._quick_h = h

            def _do():
                try:
                    w2 = self._host.quick_window
                    native = getattr(w2, 'native', None) if w2 is not None else None
                    if native is None:
                        return
                    native.setFrame_display_(_quick_ns_rect(
                        QUICK_W, h, getattr(self._host, '_quick_pos', None)), True)
                except Exception as e:
                    _log('快搜窗 resize 应用失败：%r' % (e,))
            if threading.current_thread() is threading.main_thread():
                _do()
            else:
                try:
                    from PyObjCTools import AppHelper
                    AppHelper.callAfter(_do)
                except Exception:
                    pass
            _log('快搜窗 resize：h=%r（宽固定 %d）' % (h, QUICK_W))
            return True
        except Exception as e:
            _log('快搜窗 resize 失败：%r' % (e,))
            return False

    # 文件操作：直接复用主窗那套（reveal/open_path 已在 MacApi 里做过真机验证）
    def open_path(self, p):
        try:
            return self._host.open_path(p)
        except Exception as e:
            _log('快搜窗 open_path 失败：%r' % (e,))
            return False

    def reveal(self, p):
        try:
            return self._host.reveal(p)
        except Exception as e:
            _log('快搜窗 reveal 失败：%r' % (e,))
            return False

    def set_dark(self, dark, bg=None):
        try:
            return self._host.set_dark(dark, bg)
        except Exception as e:
            _log('快搜窗 set_dark 失败：%r' % (e,))
            return False

    # 跳转
    def detail(self, q=''):
        return self._host._open_detail(q or '')

    def new_window(self, q=''):
        # Mac 第一版没有「多个独立搜索窗」，按详情窗处理（比静默无反应好）
        return self._host._open_detail(q or '')

    def open_settings(self):
        try:
            return self._host.open_settings()
        except Exception:
            return False

    # 这两项 Windows 版有原生实现，Mac 第一版明确不做
    def balloon(self, *a, **k):
        return False

    def properties(self, p):
        return False

    def relaunch_admin(self, *a, **k):
        return False


def _activate_existing_instance() -> bool:
    """第二次启动时激活已经在跑的 Memex，而不是打开 Safari。

    macOS 正常双击 Dock/Launchpad 会复用现有进程；但如果用户用
    ``open -n`` 或从不同路径启动，就会走到这里的单实例锁失败分支。
    """
    try:
        from AppKit import NSRunningApplication
        apps = NSRunningApplication.runningApplicationsWithBundleIdentifier_(
            'com.memex.app') or []
        me = os.getpid()
        found = False
        for app in apps:
            try:
                if int(app.processIdentifier()) == me:
                    continue
                app.activateWithOptions_(3)  # ActivateIgnoringOtherApps
                found = True
            except Exception:
                pass
        if found:
            _log('second instance: activated running Memex')
            return True
    except Exception as e:
        _log('second instance activate failed: %r' % (e,))
    # 锁文件存在但找不到进程（上次崩溃残留）：让 LaunchServices 再开一次。
    try:
        import subprocess
        subprocess.Popen(['open', '-a', 'Memex'])
        return True
    except Exception as e:
        _log('second instance open -a failed: %r' % (e,))
        return False


# GUI 是否真的建起了窗口。放模块级是为了让 /api/dev/ui_state 能在
# 「没有桌面会话」时一秒给出结论，而不是去碰 AppKit 对象把自己挂死：
# 主线程一旦从 webview.start() 异常退出，只会在 sleep 循环里排队，HTTP
# 线程此时调任何 Cocoa 属性都会被 dispatch 到主线程，永久阻塞。
GUI_STATE = {'ok': None, 'why': '', 'at': 0.0}


def _quick_origin(w: int, h: int) -> tuple:
    """快搜窗落在主屏靠上居中（像 Spotlight）。

    实测：传给 pywebview / NSWindow.setFrame 的 y 就是「距屏幕顶部的像素」，
    不是 cocoa 常见的底部原点（同一份代码按底部算会把窗丢到屏幕下方），
    所以这里直接给距顶 140。
    """
    try:
        from AppKit import NSScreen
        scr = NSScreen.mainScreen()
        if scr is not None:
            f = scr.visibleFrame()
            x = f.origin.x + (f.size.width - w) / 2
            return (int(x), 140)
    except Exception:
        pass
    return (120, 140)


def _quick_ns_rect(w: int, h: int, pos=None):
    """快搜窗在 cocoa 坐标系里的目标 NSRect（默认左上角距屏幕顶 140）。

    pywebview 的 create_window(x=, y=) 收的是「距顶」，但 NSWindow.setFrame 走
    cocoa 的原生坐标（原点在左下）。混用会把窗口丢到屏幕下半部分，所以这里
    统一按 visibleFrame 换算出 ns rect。

    pos 是用户手动拖到的地方（cocoa 原点）；给了就沿用，但夹到可见区内，
    免得换显示器/改分辨率后窗口跑到屏幕外再也点不到。
    """
    from Foundation import NSMakeRect
    try:
        from AppKit import NSScreen
        scr = NSScreen.mainScreen()
        if scr is not None:
            f = scr.visibleFrame()
            if pos:
                try:
                    px = float(pos[0])
                    py = float(pos[1])
                    px = max(f.origin.x, min(px, f.origin.x + f.size.width - w))
                    py = max(f.origin.y, min(py, f.origin.y + f.size.height - h))
                    return NSMakeRect(px, py, w, h)
                except Exception:
                    pass
            x = f.origin.x + (f.size.width - w) / 2
            y = f.origin.y + f.size.height - 140 - h
            x = max(f.origin.x, min(x, f.origin.x + f.size.width - w))
            y = max(f.origin.y, min(y, f.origin.y + f.size.height - h))
            return NSMakeRect(x, y, w, h)
    except Exception:
        pass
    return NSMakeRect(120, 140, w, h)


def _no_display() -> bool:
    """当前会话没有可用显示器（典型：VM 停在登录界面、远程无人登录桌面）。"""
    try:
        from AppKit import NSScreen
        return NSScreen.mainScreen() is None
    except Exception:
        return False


def _gui_reason(e: BaseException) -> str:
    """把 pywebview 的底层异常压成一句能贴进日志/接口的原因。"""
    t = repr(e)
    if 'NSScreen' in t or "has no attribute 'frame'" in t:
        return 'no display (NSScreen is None)'
    if 'NSApplication' in t:
        return 'appkit init failed'
    return t[:160]


def _tcc_probe() -> dict:
    """探一下 TCC 保护的三个目录能不能读，用来区分「没授权」和「没文件」。"""
    tcc = {}
    for name in ('Desktop', 'Documents', 'Downloads'):
        p = Path.home() / name
        try:
            it = os.scandir(str(p))
            next(it, None)
            it.close()
            tcc[name] = True
        except Exception:
            tcc[name] = False
    return tcc


def _open_window(url: str, hidden: bool = False) -> None:
    import webview
    api = MacApi()
    api._start_hidden = bool(hidden)
    try:
        window = webview.create_window(
            APP_NAME,
            url,
            width=1280,
            height=850,
            min_size=(900, 600),
            resizable=True,
            text_select=True,
            focus=not bool(hidden),
            hidden=bool(hidden),
            js_api=api,
        )
    except TypeError:
        # 兼容不支持 hidden 的旧 pywebview；随后在 _activate_on_main 隐藏。
        window = webview.create_window(
            APP_NAME, url, width=1280, height=850, min_size=(900, 600),
            resizable=True, text_select=True, focus=not bool(hidden), js_api=api)
    api.window = window
    # 快搜窗（/mini）要用同一个 base url；在此之前创建会拿到空串直接放弃。
    api.base_url = url

    # 开发验收接口：只在 MEMEX_DEV=1 时由 brain 暴露 /api/dev/*；
    # 这里把窗口状态和 evaluate_js 挂进去，HTTP 线程就能读状态/跑 JS。
    try:
        import brain

        def _dev_quick_eval(js):
            """快搜窗的 evaluate_js 通道（/api/dev/quick_eval）。

            只从 HTTP 线程进来，不能从主线程调（pywebview 的
            evaluate_js 是 callAfter + Semaphore.acquire()，主线程调用必死锁）。
            """
            w = getattr(api, 'quick_window', None)
            if w is None:
                raise RuntimeError('quick window not created')
            return w.evaluate_js(js)

        def _dev_state():
            d = {
                'platform': sys.platform,
                'version': getattr(brain, 'APP_VERSION', ''),
                'data_dir': str(brain.app_dir()),
                'pid': os.getpid(),
                'tray_visible': bool(getattr(api, '_tray_visible', False)),
            }
            _gui_ok = GUI_STATE.get('ok')
            d['gui'] = 'ok' if _gui_ok else ('headless' if _gui_ok is False else 'unknown')
            d['gui_why'] = GUI_STATE.get('why', '')
            d['tcc'] = _tcc_probe()
            d['quick'] = {
                'created': api.quick_window is not None,
                'fails': api._quick_fails,
            }
            # 注意：这里**不读** quick_window.native 的 isVisible ——
            # 跨线程碰新窗口的 Cocoa 对象会把 HTTP 线程卡死（M-016 同一个坑）。
            if _gui_ok is False:
                # 没有桌面会话：绝不碰 window/native/status_item/mainMenu，
                # 那些属性会把 HTTP 线程 dispatch 给已停摆的主线程，永久挂死。
                return d
            try:
                win = {}
                for k in ('title', 'url', 'width', 'height', 'x', 'y'):
                    try:
                        win[k] = getattr(window, k)
                    except Exception:
                        win[k] = None
                d['window'] = win
            except Exception as e:
                d['window_err'] = repr(e)[:200]
            native = getattr(window, 'native', None)
            if native is not None:
                try:
                    d['native'] = {
                        'visible': bool(native.isVisible()),
                        'key': bool(native.isKeyWindow()),
                        'main': bool(native.isMainWindow()),
                        'mini': bool(native.isMiniaturized()),
                    }
                except Exception as e:
                    d['native_err'] = repr(e)[:200]
            si = getattr(api, 'status_item', None)
            if si is not None:
                try:
                    btn = si.button()
                    img = btn.image() if btn is not None else None
                    sz = img.size() if img is not None else None
                    d['status_item'] = {
                        'visible': bool(si.isVisible()) if hasattr(si, 'isVisible') else None,
                        'image_w': float(sz.width) if sz is not None else 0,
                        'image_h': float(sz.height) if sz is not None else 0,
                        'template': bool(img.isTemplate()) if img is not None else None,
                        'alpha': _img_alpha_ratio(img) if img is not None else -1.0,
                        'with_window': bool(btn.window() is not None) if btn is not None else False,
                    }
                except Exception as e:
                    d['status_item_err'] = repr(e)[:200]
            hk = getattr(api, 'hotkey', None)
            if hk is not None:
                try:
                    d['hotkey'] = hk.status()
                except Exception as e:
                    d['hotkey_err'] = repr(e)[:200]
            else:
                fg = getattr(api, 'hotkey_foreign', None)
                if fg:
                    # 让出热键的实例要能自证原因，否则用户只看到「双击没反应」。
                    d['hotkey'] = {'ok': False, 'foreign': True, 'owner': fg}
            try:
                from AppKit import NSApp
                mm = NSApp.mainMenu()
                d['menus'] = [str(i.title()) for i in (mm.itemArray() or [])] if mm else []
            except Exception as e:
                d['menus_err'] = repr(e)[:200]
            return d

        def _dev_menu(perform=None):
            """列出菜单项；perform 传单个字符时用 NSEvent 触发它的 Cmd 快捷键。

            菜单加速键在 VNC 里很难确认 Command 是否真的送达，这里直接在
            进程内构造 keyDown 交给 NSMenu.performKeyEquivalent:，走的是和
            用户真按 Cmd+= 完全相同的派发路径（`zoomIn:` 等 selector 写错
            这类问题只有这条路径能查出来）。
            """
            from AppKit import NSApp
            out = {'items': [], 'performed': None}
            tops = []
            mm = NSApp.mainMenu()
            if mm is None:
                return out
            for top in (mm.itemArray() or []):
                sub = top.submenu()
                if sub is None:
                    continue
                # pywebview 建的 Edit/View 顶层项 title() 读回来是 "NSMenuItem"，
                # 用子菜单自己的 title 兜底，否则验收输出里全是无意义的 NSMenuItem。
                try:
                    tname = str(top.title())
                except Exception:
                    tname = ''
                if tname in ('', 'NSMenuItem'):
                    try:
                        tname = str(sub.title() or '')
                    except Exception:
                        tname = ''
                if tname in ('', 'NSMenuItem'):
                    # 还是读不回：按子菜单里的 action 反推这是哪个菜单，
                    # 至少让人看验收输出时能对上屏幕（读回不可信，不是显示坏了）。
                    acts = set()
                    for j in range(int(sub.numberOfItems())):
                        c = sub.itemAtIndex_(j)
                        if c is not None:
                            acts.add(str(c.action() or ''))
                    if 'orderFrontStandardAboutPanel:' in acts or 'hide:' in acts:
                        tname = '应用菜单'
                    elif 'undo:' in acts or 'copy:' in acts:
                        tname = '编辑'
                    elif 'toggleFullScreen:' in acts:
                        tname = '显示'
                    elif 'performMiniaturize:' in acts:
                        tname = '窗口'
                if not tname:
                    tname = '?'
                tops.append(tname)
                for i in range(int(sub.numberOfItems())):
                    it = sub.itemAtIndex_(i)
                    if it is None:
                        continue
                    try:
                        title = str(it.title())
                    except Exception:
                        continue
                    if not title:
                        continue
                    out['items'].append({
                        'menu': tname,
                        'title': title,
                        'key': str(it.keyEquivalent() or ''),
                        'mask': int(it.keyEquivalentModifierMask()),
                        'action': str(it.action() or ''),
                        'enabled': bool(it.isEnabled()),
                    })
            out['top_titles'] = tops
            if not perform:
                return out
            from AppKit import NSEvent, NSEventTypeKeyDown
            done = threading.Event()
            res = {}

            def _run():
                try:
                    ev = NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(
                        NSEventTypeKeyDown, (0.0, 0.0), 1 << 20, 0.0, 0,
                        None, perform, perform, False, 0)
                    res['ok'] = bool(mm.performKeyEquivalent_(ev))
                except Exception as e:
                    res['err'] = repr(e)[:300]
                finally:
                    done.set()

            try:
                from PyObjCTools import AppHelper
                AppHelper.callAfter(_run)
            except Exception:
                _run()
            done.wait(3.0)
            out['performed'] = res
            return out

        brain.dev_register(state=_dev_state,
                           evaluator=lambda js: window.evaluate_js(js),
                           menu=_dev_menu,
                           detail=lambda q: api._open_detail(q or ''),
                           quick_eval=_dev_quick_eval)
        _log('dev api registered')
    except Exception as e:
        _log('dev api 注册失败：%r' % (e,))

    def _patch_app_delegate(api_obj):
        """补 Dock 重开与「关窗≠退出」所需的 Cocoa delegate 行为。

        pywebview 自带的 windowWillClose_ 在最后一个窗口关闭时会直接
        stop 应用；Mac 用户按红点只是关窗，不是退出。我们让 closing
        事件先 hide + 取消关闭；真正 Cmd+Q / Dock「退出」时
        applicationShouldTerminate_ 会先把 _quitting 置真，放行关闭。
        """
        try:
            from webview.platforms import cocoa
            delegate = cocoa.BrowserView.app.delegate()
            if delegate is None:
                return
            cls = type(delegate)
            if getattr(cls, '_memex_delegate_patch', False):
                return
            orig_term = getattr(cls, 'applicationShouldTerminate_', None)

            def _term(self, app_):
                api_obj._quitting = True
                if orig_term is not None:
                    return orig_term(self, app_)
                return True

            def _reopen(self, app_, has_visible):
                api_obj._show_main(focus_search=False)
                return True

            cls.applicationShouldTerminate_ = _term
            cls.applicationShouldHandleReopen_hasVisibleWindows_ = _reopen
            cls._memex_delegate_patch = True
            _log('app delegate patched: reopen + quit-aware close')
        except Exception as e:
            _log('app delegate patch 失败：%r' % (e,))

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
                    _install_menu(api)
                    NSApp.setActivationPolicy_(0)  # NSApplicationActivationPolicyRegular
                    # 记住上次窗口位置/大小（macOS 用户默认期待的行为）。
                    native = getattr(api.window, 'native', None)
                    if native is not None:
                        try:
                            native.setFrameAutosaveName_('MemexMainWindow')
                            native.setFrameUsingName_('MemexMainWindow')
                        except Exception:
                            pass
                    if api._tray_visible:
                        api._set_status_visible(True)
                    try:
                        brain.FLOATING_BALL_APPLIER = api.apply_floating_ball
                    except Exception as e:
                        _log('挂悬浮球开关钩子失败：%r' % (e,))
                    try:
                        api.apply_floating_ball(bool(brain._settings_read().get('floating_ball')))
                    except Exception as e:
                        _log('启动恢复悬浮球失败：%r' % (e,))
                    if not getattr(api, '_start_hidden', False):
                        api._force_front()
                    else:
                        try:
                            nv = getattr(api.window, 'native', None)
                            if nv is not None:
                                nv.orderOut_(None)
                        except Exception:
                            pass
                        _log('后台启动：主窗口保持隐藏，仅菜单栏/热键待命')
                    _patch_app_delegate(api)
                    api._install_scroll_bridge()
                    api._install_zoom_bridge()
                    # evaluate_js 会等主线程；从主线程直接调会把主循环卡死。
                    threading.Timer(2.5, api._install_dev_error_hook).start()
                except Exception as e:
                    _log('窗口激活失败：%r' % (e,))

            AppHelper.callAfter(_do)
        except Exception as e:
            _log('窗口激活调度失败：%r' % (e,))

    def _on_closing():
        # 红点 / Cmd+W：隐藏窗口，进程与索引线程继续跑。
        # Cmd+Q / Dock 退出：delegate 已把 _quitting 置真，返回 True 放行。
        if api._quitting:
            return True
        try:
            window.hide()
        except Exception as e:
            _log('关闭窗口时隐藏失败：%r' % (e,))
        return False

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
    window.events.closing += _on_closing
    window.events.closed += lambda *a: _log('main window closed')
    threading.Timer(1.2, _activate_on_main).start()
    threading.Timer(2.0, _hotkeys_on_main).start()
    # 快搜窗必须在 start 之前建好，否则 cocoa 只造 python 对象、不造 NSWindow。
    api.precreate_quick()
    # 万一这版 pywebview 不认 hidden=True，起来后再兜一次隐藏。
    threading.Timer(2.6, api.hide_quick).start()
    GUI_STATE.update(ok=True, why='', at=time.time())
    webview.start(debug=False)


def _bundle_root_from_executable(exe=None):
    """从 Contents/MacOS/Memex 反推 Memex.app 路径；源码运行返回空串。"""
    try:
        import posixpath
        raw = str(exe or sys.executable)
        p = posixpath.normpath(raw) if raw.startswith('/') else os.path.abspath(raw)
        i = p.find('/Contents/MacOS/')
        if i > 0 and p[:i].endswith('.app'):
            return p[:i]
    except Exception:
        pass
    return ''


def _needs_install_bundle(bundle):
    """从只读安装盘（DMG）或 App Translocation 临时目录启动时需要先安装。"""
    if not bundle:
        return False
    import posixpath
    raw = str(bundle)
    p = posixpath.normpath(raw) if raw.startswith('/') else os.path.abspath(raw)
    r = os.path.realpath(p) if os.path.exists(p) else p
    for x in (p, r):
        if x.startswith('/Volumes/'):
            return True
        if '/AppTranslocation/' in x:
            return True
    return False


def _bundle_version(path):
    try:
        import plistlib
        with open(os.path.join(path, 'Contents', 'Info.plist'), 'rb') as f:
            return str(plistlib.load(f).get('CFBundleShortVersionString') or '')
    except Exception:
        return ''


def _install_bundle_to(target, source):
    """用 ditto 原子安装（先复制到临时目录，再替换），不覆盖用户数据目录。"""
    import shutil
    import subprocess
    parent = os.path.dirname(target) or '/Applications'
    os.makedirs(parent, exist_ok=True)
    staging = os.path.join(parent, '.Memex.app.installing-%d' % os.getpid())
    old = os.path.join(parent, '.Memex.app.old-%d' % os.getpid())
    try:
        for p in (staging, old):
            if os.path.exists(p):
                shutil.rmtree(p, ignore_errors=True)
        subprocess.run(['/usr/bin/ditto', source, staging], check=True)
        subprocess.run(['/usr/bin/xattr', '-dr', 'com.apple.quarantine', staging],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(target):
            os.replace(target, old)
        os.replace(staging, target)
        if os.path.exists(old):
            shutil.rmtree(old, ignore_errors=True)
    except Exception:
        try:
            if not os.path.exists(target) and os.path.exists(old):
                os.replace(old, target)
        except Exception:
            pass
        shutil.rmtree(staging, ignore_errors=True)
        raise


def _maybe_install_from_dmg(bundle):
    """mac 用户双击 DMG 里的 app 时直接引导安装到 /Applications，避免弹出 DMG 后断链。

    返回 True 表示已安装并拉起新实例，当前进程应退出；False 表示继续本次运行。
    """
    target = os.environ.get('MEMEX_INSTALL_TARGET') or '/Applications/Memex.app'
    try:
        src_ver, dst_ver = _bundle_version(bundle), _bundle_version(target)
        # 新版本才覆盖，旧包重复点开直接拉起已安装版
        if os.path.isdir(target) and src_ver and dst_ver and dst_ver >= src_ver:
            import subprocess
            subprocess.Popen(['/usr/bin/open', target])
            _log('检测到已安装 %s，直接打开 %s' % (dst_ver, target))
            return True
    except Exception:
        pass
    choice = 1000
    if os.environ.get('MEMEX_AUTOINSTALL') != '1':
        try:
            from AppKit import NSAlert, NSApplication
            app = NSApplication.sharedApplication()
            try:
                app.setActivationPolicy_(0)
            except Exception:
                pass
            alert = NSAlert.alloc().init()
            alert.setMessageText_('把 Memex 安装到“应用程序”？')
            alert.setInformativeText_(
                '你正在从安装盘打开 Memex。安装后即使弹出安装盘，'
                '也能从“应用程序”或“启动台”正常打开。')
            alert.addButtonWithTitle_('安装并打开')
            alert.addButtonWithTitle_('仅本次运行')
            choice = alert.runModal()
        except Exception as e:
            _log('安装提示弹窗失败，改为直接安装：%r' % (e,))
    if choice != 1000:
        _log('用户选择仅本次运行（不安装到 /Applications）')
        return False
    try:
        import subprocess
        _install_bundle_to(target, bundle)
        subprocess.Popen(['/usr/bin/open', target])
        _log('已安装到 %s 并打开' % target)
        return True
    except Exception as e:
        _log('自动安装到 %s 失败：%r' % (target, e))
        try:
            from AppKit import NSAlert
            alert = NSAlert.alloc().init()
            alert.setMessageText_('无法自动安装到“应用程序”')
            alert.setInformativeText_(
                '请手动把 Memex.app 拖进“应用程序”文件夹后再打开。\n%s' % e)
            alert.addButtonWithTitle_('好')
            alert.runModal()
        except Exception:
            pass
        return False


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or ('--pdf-worker' not in argv and argv[0] != '_extract'):
        _log('ca bundle: %s' % (_CA_BUNDLE or '(system default)'))
    # 打包后 pdf_ipc 会用同一个 .app 二进制拉 PDF 子进程：
    #   Memex --pdf-worker 127.0.0.1:<port> <token>
    # 必须在 argparse 之前截住，否则会被当成未知参数直接退出。
    if '--pdf-worker' in argv:
        import pdf_worker
        return pdf_worker.main(argv[argv.index('--pdf-worker') + 1:])

    # 第 553 项：OCR 加速 worker（与 Windows 入口同契约）。
    if '--ocr-worker' in argv:
        import ocr_worker
        return ocr_worker.main(argv[argv.index('--ocr-worker') + 1:])

    # 正文队列对每个 PDF / 旧版 Office 文件都会拉起同一个二进制：
    #   Memex _extract <path> <out.json>
    # 不在这里截住的话 argparse 会拒绝 `_extract`，子进程秒退，
    # 父进程只能读到旧/空临时文件，最终全部落成「解析失败」。
    if argv and argv[0] in ('_extract', 'index', 'update', 'search', 'prune',
                            'serve', 'repair', 'scan'):
        import brain
        return brain.cli(argv)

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
    ap.add_argument('--autostart', action='store_true',
                    help='登录时后台静默启动（不弹主窗口）')
    args = ap.parse_args(argv)

    if args.data_dir:
        os.environ['SB_DATA_DIR'] = str(Path(args.data_dir).expanduser().resolve())

    if not args.serve:
        _bundle = _bundle_root_from_executable()
        if _needs_install_bundle(_bundle) and not _no_display():
            if _maybe_install_from_dmg(_bundle):
                return 0

    port = _pick_port(args.port)
    url = 'http://127.0.0.1:%d/web/' % port
    _prefer_ipv4()
    lock = None if args.serve else _single_instance_lock()
    if lock is None and not args.serve:
        _log('已有实例，激活而不是打开浏览器：%s' % url)
        _activate_existing_instance()
        return 0

    srv = None
    try:
        srv = _start_backend(port, headless=args.serve)
        try:
            # 剪贴板历史：Windows 版在 app_window 里 start_listener；mac 壳没有那段，
            # 不在这里拉起来的话「剪贴板」面板永远是空的。
            import clipboard_mgr
            clipboard_mgr.start_listener()
        except Exception as e:
            _log('剪贴板历史启动失败：%r' % (e,))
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
        if _no_display():
            # VM / 远程场景最常见：机器起来了但没人登录桌面，NSScreen 是 None。
            # 此时去建窗只会得到 AttributeError，然后主线程停摆、dev API 挂死，
            # 排查时很容易误判成「菜单/窗口功能坏了」。直接只起后端并说清楚原因。
            GUI_STATE.update(ok=False, why='no display (not logged in?)', at=time.time())
            _log('没有可用显示器（多半停在登录界面），只起后端：%s' % url)
            while True:
                time.sleep(IDLE_SLEEP)
        try:
            # 只有要开窗的实例才参与热键仲裁：--serve / 无显示器只起后端，
            # 注册进去会让真正开窗的实例向一个从不注册热键的进程让出。
            register_instance(port)
            _open_window(url, hidden=bool(args.autostart))
        except Exception as e:
            GUI_STATE.update(ok=False, why=_gui_reason(e), at=time.time())
            _log('pywebview 启动失败，降级浏览器：%r' % (e,))
            _log(traceback.format_exc())
            webbrowser.open(url)
            while True:
                time.sleep(IDLE_SLEEP)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        unregister_instance()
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
