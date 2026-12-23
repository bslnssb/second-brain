# -*- mode: python ; coding: utf-8 -*-
"""Memex macOS 打包配置（P6b 第一版，onedir + BUNDLE）。

这不是 Windows spec 的逐行复制：mac 版入口是 app_mac.py（薄壳），
不打包 app_window.py / WinForms / 托盘 / 热键；这些是 P5 的事。

构建（必须在 macOS 上，PyInstaller 不能交叉编译）：
    pyinstaller --noconfirm --clean second-brain-app-macos.spec
产物：
    dist/Memex.app
"""
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH)
datas = []
binaries = []
hiddenimports = []

# 与 Windows 共用的核心包；pywebview 在 mac 走 Cocoa/WKWebView，
# 不需要 pythonnet / clr_loader。
for pkg in ('rapidocr', 'omegaconf', 'pypdfium2', 'webview', 'onnxruntime', 'certifi',
            'watchdog'):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# pywebview 的 Cocoa 后端是运行时按平台选的，PyInstaller 的静态分析不一定
# 能全收；显式列出来，避免 .app 启动后降级成浏览器。
hiddenimports += [
    'webview.platforms.cocoa',
    'objc', 'Foundation', 'AppKit', 'WebKit', 'Quartz', 'Security',
    'ApplicationServices', 'CoreServices',
    'ApplicationServices.ApplicationServices',
    'ApplicationServices.HIServices',
    'ApplicationServices.HIServices.AXAttributeConstants',
    'ApplicationServices.HIServices.AXUIElement',
    'ApplicationServices.HIServices.AXValue',
    'ApplicationServices.HIServices.functions',
    'UniformTypeIdentifiers', 'Cocoa',
    # watchdog 的 Darwin 后端是运行时按平台选的，PyInstaller 静态分析
    # 收不到 fsevents 扩展；漏了会退化成轮询甚至没有实时索引。
    'watchdog.observers.fsevents', 'watchdog_fsevents', '_watchdog_fsevents',
]

# 根目录单文件模块（延迟 import，PyInstaller 收不到）
hiddenimports += [
    'pdf_engine', 'pdf_ipc', 'pdf_worker',
    'ocr_engine', 'ocr_accel', 'ocr_worker',
    'scan_docs', 'env_check', 'env_msgs', 'translator',
    'netproxy', 'netretry', 'feature_metrics', 'feature_maturity', 'breadcrumb',
    'theme_orn', 'error_report', 'settings_backup', 'license_core',
    'apprank', 'data_sources', 'audio_probe', 'app_entries', 'sys_apps',
    'doc_render', 'quick_switch', 'boot_guard', 'capacity_watchdog',
    'defaults', 'hygiene', 'tuning', 'winpath', 'plat', 'plat.paths', 'plat.shell',
    'plat.certs',
    'mac_hotkey', 'mac_ball', 'floating_ball',
    'PyObjCTools', 'PyObjCTools.AppHelper',
    'selftest',
    # 这些是 brain 在函数里延迟 import 的，静态分析收不到
    'semantic', 'tts', 'zstandard', 'zstandard.backend_c',
    'PIL.Image', 'PIL.ImageGrab', 'cv2', 'numpy', 'xlrd',
]

# 前端产物。CI 会先 npm run build；本地没构建时也不至于让 spec 直接失败，
# 但 /web/ 会 404，只能算排障包。
_webdist = ROOT / 'web' / 'dist'
if _webdist.is_dir():
    datas.append((str(_webdist), 'web'))

# 语义模型 / 主题小景 / 图标 / 赞赏码
for rel in ('semantic', 'orn'):
    p = ROOT / 'assets' / rel
    if p.is_dir():
        datas.append((str(p), 'assets/' + rel))
for name in ('icon_preview.png', 'ball.png', 'donate.png'):
    p = ROOT / 'assets' / name
    if p.is_file():
        datas.append((str(p), 'assets'))

if (ROOT / 'THIRD-PARTY-NOTICES.md').is_file():
    datas.append((str(ROOT / 'THIRD-PARTY-NOTICES.md'), '.'))
if (ROOT / 'licenses').is_dir():
    datas.append((str(ROOT / 'licenses'), 'licenses'))

EXCLUDES = [
    'torch', 'torchvision', 'torchaudio', 'torchtext',
    'tensorflow', 'keras', 'jax', 'sklearn', 'scipy', 'pandas',
    'matplotlib', 'IPython', 'notebook', 'jupyter', 'pytest',
    'tkinter', 'PySide2', 'PyQt5', 'PyQt6', 'pyqtgraph',
    'pythonnet', 'clr_loader', 'win32api', 'win32gui', 'win32con',
    'win32process', 'win32file', 'win32clipboard', 'pythoncom',
]

a = Analysis(
    [str(ROOT / 'app_mac.py')],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

_icon = ROOT / 'assets' / 'icon.icns'
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Memex',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(_icon) if _icon.is_file() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Memex',
)

app = BUNDLE(
    coll,
    name='Memex.app',
    icon=str(_icon) if _icon.is_file() else None,
    bundle_identifier='com.memex.app',
    info_plist={
        'CFBundleName': 'Memex',
        'CFBundleDisplayName': 'Memex',
        'CFBundleIconFile': 'icon.icns',
        'CFBundleShortVersionString': '0.9.99',
        'CFBundleVersion': '0.9.99',
        'LSMinimumSystemVersion': '12.0',
        'NSHighResolutionCapable': True,
        'NSRequiresAquaSystemAppearance': False,
        'LSApplicationCategoryType': 'public.app-category.productivity',
        'NSDesktopFolderUsageDescription': 'Memex 读取桌面文件，用于建立仅保存在本机的文件索引。',
        'NSDocumentsFolderUsageDescription': 'Memex 读取“文稿”中的文件，用于建立仅保存在本机的文件索引。',
        'NSDownloadsFolderUsageDescription': 'Memex 读取“下载”中的文件，用于建立仅保存在本机的文件索引。',
        'NSRemovableVolumesUsageDescription': 'Memex 读取外接磁盘中的文件，用于建立仅保存在本机的文件索引。',
        'NSNetworkVolumesUsageDescription': 'Memex 读取网络磁盘中的文件，用于建立仅保存在本机的文件索引。',
        # 构建身份：CI 传 MEMEX_BUILD=<ref>@<sha>，本地没传时写 local。
        'MemexBuild': (os.environ.get('MEMEX_BUILD') or 'local')[:40],
    },
)
