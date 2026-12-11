# -*- coding: utf-8 -*-
"""第 553 项：OCR 硬件加速——运行时包管理 + 独立 worker 客户端。

2026-12-11 跨平台定案（详见 CROSSPLATFORM.md「OCR 加速」一节）：
- Windows：DirectML 通用包（N/A/I 的 DX12 卡），可选、单独下载、失败回 CPU。
- macOS：暂不随包提供 GPU OCR；移植时优先用官方 onnxruntime 自带的
  CoreML EP（不需要额外运行时包），仍失败就回 CPU。
- Linux：CPU 默认；等 Linux 版稳定后，再按 NVIDIA CUDA / Intel OpenVINO
  分可选包。AMD ROCm 已在 ONNX Runtime 标注 deprecated，不跟。
- 当前只允许安装 provider=dml 的 Windows 包；未来加平台时在
  `_provider_supported()` / `install_zip()` 里显式开口，不能靠 manifest 自说自话。

设计约束（见交接文档第 553 项 P0）：
- 主程序已加载 CPU 版 onnxruntime，不能再在同一进程里换成 DirectML；
  所以 GPU 跑在独立 worker 进程里，主程序只通过 stdin/stdout JSON 调它。
- 安装包不带 66MB 的 DirectML 运行时；用户导入官方 zip 后才启用。
- 任何失败都退回现有 CPU 引擎，搜索/OCR 功能不能因为加速包坏掉而不可用。
"""
import json
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
import atexit
from pathlib import Path

DEFAULT_PACK = 'dml-1.23.0'
DEFAULT_PROVIDER = 'dml'
# 包名只允许“字母开头 + 字母数字段”，段间一个 . _ -；不能出现 .. 或路径分隔符。
_PACK_RE = re.compile(r'^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$')
_CFG_NAME = 'ocr_accel.json'
_PLATFORM_LABELS = {'windows': 'Windows', 'macos': 'macOS', 'linux': 'Linux', 'other': 'Other'}
_last_error = ''
_retry_after = 0.0
_gpu_cache = (0.0, None)

_client = None
_client_lock = threading.Lock()


def _log(msg):
    """统一的诊断出口：吞异常前至少留一行，别让失败完全不可见。"""
    print('[ocr-accel] %s' % msg, file=sys.stderr, flush=True)


def platform_key():
    """归一成 windows / macos / linux / other，避免到处写 sys.platform 判断。"""
    p = sys.platform
    if p.startswith('win') or p in ('cygwin', 'msys'):
        return 'windows'
    if p == 'darwin':
        return 'macos'
    if p.startswith('linux'):
        return 'linux'
    return 'other'


def arch_key():
    """manifest 里用 x64 / arm64 两个粗粒度架构，不把 armv7 之类带进来。"""
    m = platform.machine().lower()
    if m in ('amd64', 'x86_64', 'x64'):
        return 'x64'
    if m in ('arm64', 'aarch64'):
        return 'arm64'
    return m or 'unknown'


def default_pack():
    """Windows 才有默认的 DirectML 包；别的平台不要假装有一个 Windows 包。"""
    return DEFAULT_PACK if platform_key() == 'windows' else ''


def _provider_supported(provider):
    """当前构建实际能跑的 provider。以后加 CoreML/CUDA 必须在这里显式加分支。"""
    return str(provider) == DEFAULT_PROVIDER and platform_key() == 'windows'


def _provider_label(provider):
    return {'dml': 'DirectML'}.get(str(provider or ''), str(provider or ''))


def _valid_pack_name(name):
    name = str(name or '')
    return 0 < len(name) <= 64 and bool(_PACK_RE.match(name))


def app_dir():
    """与 brain.app_dir() 同一个位置：优先 SB_DATA_DIR，其次 exe 目录。

    Windows 保持“装哪存哪”；mac/linux 的 .app / 解包目录不能写（会破坏签名），
    运行时包和 ocr_accel.json 必须落到 plat.paths 的数据目录。
    """
    env = os.environ.get('SB_DATA_DIR') or os.environ.get('MEMEX_DATA_DIR')
    if env:
        try:
            return Path(env)
        except Exception as e:
            _log('SB_DATA_DIR 无效：%r（%s）' % (env, e))
    if getattr(sys, 'frozen', False):
        if platform_key() in ('macos', 'linux'):
            try:
                from plat.paths import pick_data_dir
                install = str(Path(sys.executable).parent)
                d, _fallback = pick_data_dir(plat=sys.platform, install=install)
                return Path(d)
            except Exception as e:
                _log('跨平台数据目录选择失败，回退 exe 目录：%s' % e)
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


def packs_root():
    p = app_dir() / 'ocr_runtime'
    try:
        p.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        _log('运行时目录创建失败：%s' % e)
    return p


def pack_dir(name):
    return packs_root() / name


def _cfg_path():
    return app_dir() / _CFG_NAME


def _read_cfg():
    try:
        d = json.loads(_cfg_path().read_text(encoding='utf-8'))
        if isinstance(d, dict):
            return {'enabled': bool(d.get('enabled')), 'pack': str(d.get('pack') or '')}
    except FileNotFoundError:
        return {'enabled': False, 'pack': ''}
    except Exception as e:
        _log('加速配置读取失败：%s' % e)
    return {'enabled': False, 'pack': ''}


def _write_cfg(cfg):
    try:
        p = _cfg_path()
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, p)
        return True
    except Exception:
        return False


def _pack_manifest(name):
    """读已安装包的 manifest；坏文件返回 {}，让调用方按“不完整”处理。"""
    try:
        p = pack_dir(name) / 'manifest.json'
        d = json.loads(p.read_text(encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _pack_installed(name):
    if not _valid_pack_name(name):
        return False
    manifest = _pack_manifest(name)
    provider = str(manifest.get('provider') or DEFAULT_PROVIDER)
    if not _provider_supported(provider):
        return False
    capi = pack_dir(name) / 'site-packages' / 'onnxruntime' / 'capi'
    return (capi / 'onnxruntime.dll').is_file() and (capi / 'DirectML.dll').is_file()


def _pack_size_mb(name):
    p = pack_dir(name)
    try:
        return round(sum(f.stat().st_size for f in p.rglob('*') if f.is_file()) / 1048576, 1)
    except Exception:
        return 0.0


def _gpu_windows():
    out = {'name': '', 'driver': '', 'vendor': ''}
    try:
        cmd = ('Get-CimInstance Win32_VideoController | Select-Object -First 6 '
               'Name,DriverVersion | ConvertTo-Json -Compress')
        flags = 0x08000000 if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', cmd],
                           capture_output=True, text=True, timeout=8,
                           creationflags=flags)
        d = json.loads((r.stdout or '').strip() or '[]')
        if isinstance(d, dict):
            d = [d]
        bad = ('oray', 'virtual', 'remote', 'basic', 'idd')
        pick = None
        for it in d or []:
            nm = str(it.get('Name') or '')
            low = nm.lower()
            if any(b in low for b in bad):
                continue
            if pick is None or any(v in low for v in ('nvidia', 'geforce', 'rtx',
                                                       'radeon', 'arc', 'intel')):
                pick = it
                if any(v in low for v in ('nvidia', 'geforce', 'rtx', 'radeon', 'arc')):
                    break
        if pick:
            out['name'] = str(pick.get('Name') or '')
            out['driver'] = str(pick.get('DriverVersion') or '')
    except Exception as e:
        _log('显卡信息读取失败（Windows）：%s' % e)
    return out


def _gpu_macos():
    """macOS 用 system_profiler 的 JSON；取不到就返回空，不影响 OCR。"""
    out = {'name': '', 'driver': '', 'vendor': ''}
    try:
        r = subprocess.run(['system_profiler', 'SPDisplaysDataType', '-json'],
                           capture_output=True, text=True, timeout=8)
        data = json.loads((r.stdout or '').strip() or '{}')
        items = data.get('SPDisplaysDataType') or []
        if isinstance(items, dict):
            items = [items]
        bad = ('virtual', 'remote', 'basic')
        for it in items:
            if not isinstance(it, dict):
                continue
            name = str(it.get('sppci_model') or it.get('_name') or '')
            vendor = str(it.get('spdisplays_vendor') or '')
            if not name or any(b in name.lower() for b in bad):
                continue
            out['name'] = name
            out['vendor'] = vendor
            break
    except Exception as e:
        _log('显卡信息读取失败（macOS）：%s' % e)
    return out


def _gpu_linux():
    """Linux 用 lspci -mm；没有 lspci 的极简发行版就接受空信息。"""
    out = {'name': '', 'driver': '', 'vendor': ''}
    try:
        r = subprocess.run(['lspci', '-mm'], capture_output=True, text=True, timeout=8)
        for line in (r.stdout or '').splitlines():
            if not re.search(r'"(VGA compatible controller|3D controller|Display controller)"',
                             line):
                continue
            fields = re.findall(r'"([^"]*)"', line)
            if len(fields) < 3:
                continue
            vendor, name = fields[1].strip(), fields[2].strip()
            if not name:
                continue
            if vendor and vendor.lower() not in name.lower():
                name = '%s %s' % (vendor, name)
            out['name'] = name
            break
    except Exception as e:
        _log('显卡信息读取失败（Linux）：%s' % e)
    return out


def gpu_info(force=False):
    """显卡型号/驱动，缓存 2 分钟；只用于设置页展示，不参与决策。"""
    global _gpu_cache
    now = time.time()
    if not force and _gpu_cache[1] is not None and now - _gpu_cache[0] < 120:
        return _gpu_cache[1]
    pk = platform_key()
    if pk == 'windows':
        out = _gpu_windows()
    elif pk == 'macos':
        out = _gpu_macos()
    elif pk == 'linux':
        out = _gpu_linux()
    else:
        out = {'name': '', 'driver': '', 'vendor': ''}
    low = out['name'].lower()
    if 'nvidia' in low or 'geforce' in low or 'rtx' in low:
        out['vendor'] = 'nvidia'
    elif 'amd' in low or 'radeon' in low:
        out['vendor'] = 'amd'
    elif 'intel' in low or 'arc' in low:
        out['vendor'] = 'intel'
    elif 'apple' in low or re.search(r'\bm[1-9]\b', low):
        out['vendor'] = 'apple'
    _gpu_cache = (now, out)
    return out


class WorkerClient:
    """常驻 OCR worker。协议：一行一个 JSON，stdout 只放结果，日志走 stderr。"""

    def __init__(self):
        self.proc = None
        self.q = None
        self.reader = None
        self.log = None
        self.pack = ''
        self.ready_flag = False

    def running(self):
        return bool(self.proc and self.proc.poll() is None)

    def start(self, pack, timeout=45):
        with _client_lock:
            if self.running() and self.pack == pack:
                return True
            self.stop()
            runtime = pack_dir(pack) / 'site-packages'
            if not (runtime / 'onnxruntime' / 'capi' / 'onnxruntime.dll').is_file():
                raise RuntimeError('运行时包不完整')
            provider = str(_pack_manifest(pack).get('provider') or DEFAULT_PROVIDER)
            if not _provider_supported(provider):
                raise RuntimeError('当前平台不支持 provider=%s' % provider)
            if getattr(sys, 'frozen', False):
                cmd = [sys.executable, '--ocr-worker', '--runtime', str(runtime),
                       '--provider', provider, '--serve']
            else:
                entry = Path(__file__).resolve().with_name('app_window.py')
                cmd = [sys.executable, str(entry), '--ocr-worker', '--runtime', str(runtime),
                       '--provider', provider, '--serve']
            log_path = app_dir() / 'ocr_worker.log'
            try:
                # 每次启动重写日志：上一次崩溃的 argparse 报错不该留在新日志里误导排查。
                self.log = open(log_path, 'w', encoding='utf-8')
            except Exception:
                self.log = subprocess.DEVNULL
            flags = 0x08000000 if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            env = os.environ.copy()
            # 关键：PyInstaller 的 windowed exe 默认按系统代码页（中文机是 GBK）写 stdout，
            # 父进程按 UTF-8 读，OCR 结果里一带中文就 UnicodeDecodeError，读线程静默死掉，
            # 表现就是「worker ready 了但第一张图永远超时」。显式锁死 UTF-8。
            env['PYTHONIOENCODING'] = 'utf-8'
            env['PYTHONUTF8'] = '1'
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=self.log, cwd=str(app_dir()), text=True,
                                         encoding='utf-8', bufsize=1, creationflags=flags,
                                         env=env)
            self.q = queue.Queue()
            self.reader = threading.Thread(target=self._read_loop, args=(self.proc, self.q),
                                           daemon=True)
            self.reader.start()
            self.pack = pack
            line = self._read(timeout)
            d = json.loads(line or '{}')
            if not d.get('ready'):
                self.stop()
                raise RuntimeError('worker 未就绪：%s' % (line or '无输出')[:200])
            self.ready_flag = True
            return True

    @staticmethod
    def _read_loop(proc, q):
        try:
            for line in proc.stdout:
                q.put(line)
        except Exception as e:
            _log('worker stdout 读取结束：%s' % e)

    def _read(self, timeout):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            raise TimeoutError('OCR worker 超时（%.0fs）' % timeout)

    def _send(self, req, timeout=60):
        if not self.running():
            raise RuntimeError('worker 未运行')
        self.proc.stdin.write(json.dumps(req, ensure_ascii=False) + '\n')
        self.proc.stdin.flush()
        d = json.loads(self._read(timeout) or '{}')
        if d.get('error'):
            raise RuntimeError(str(d['error'])[:300])
        return d

    def ocr(self, img, timeout=60):
        import base64
        req = {'id': int(time.time() * 1000)}
        if isinstance(img, (str, os.PathLike)):
            req['path'] = str(img)
        else:
            import cv2
            import numpy as np
            if not isinstance(img, np.ndarray):
                img = np.asarray(img)
            ok, buf = cv2.imencode('.png', img)
            if not ok:
                raise RuntimeError('图片编码失败')
            req['b64'] = base64.b64encode(buf.tobytes()).decode('ascii')
        d = self._send(req, timeout)
        return d.get('res') or [], float(d.get('ms') or 0) / 1000.0

    def stop(self):
        try:
            if self.running():
                try:
                    self._send({'cmd': 'quit'}, timeout=2)
                except Exception as e:
                    _log('worker quit 失败：%s' % e)
                try:
                    self.proc.wait(timeout=3)
                except Exception:
                    self.proc.kill()
        except Exception as e:
            _log('worker 停止失败：%s' % e)
        try:
            if self.log not in (None, subprocess.DEVNULL):
                self.log.close()
        except Exception as e:
            _log('worker 日志关闭失败：%s' % e)
        self.proc = None
        self.q = None
        self.log = None
        self.pack = ''
        self.ready_flag = False

    def status(self):
        return {'running': self.running(), 'ready': bool(self.ready_flag),
                'pack': self.pack or ''}


def _client_obj():
    global _client
    if _client is None:
        _client = WorkerClient()
    return _client


def _shutdown():
    """主程序退出时把 worker 一起收掉，避免 640MB 的 GPU 进程留在后台。"""
    try:
        if _client is not None:
            _client.stop()
    except Exception as e:
        _log('worker 退出清理失败：%s' % e)


atexit.register(_shutdown)


def _active_pack():
    cfg = _read_cfg()
    name = cfg.get('pack') or default_pack()
    if _pack_installed(name):
        return name
    return ''


def is_enabled():
    if time.time() < _retry_after:
        return False
    cfg = _read_cfg()
    return bool(cfg.get('enabled')) and bool(_active_pack())


def ensure_worker_async():
    """应用启动后调一次：后台把 worker 热起来，别等用户第一次 OCR 才等 10 秒。"""
    if not is_enabled():
        return False
    pack = _active_pack()

    def _go():
        try:
            _client_obj().start(pack)
        except Exception as e:
            _note_error(e)
    threading.Thread(target=_go, daemon=True, name='ocr-accel-warm').start()
    return True


def _note_error(e):
    global _last_error, _retry_after
    _last_error = str(e)[:300]
    _retry_after = time.time() + 600  # 10 分钟内不再拉 worker，先用 CPU
    _log(_last_error)


def ready():
    """worker 已经预热完才算就绪；只有配置、没有进程时不要同步等 10 秒预热。"""
    return is_enabled() and _client_obj().ready_flag


def ocr(img, timeout=60):
    """给 ocr_engine 用：已启用就发给 worker；没启用/失败抛异常，调用方回 CPU。"""
    global _last_error, _retry_after
    if not is_enabled():
        raise RuntimeError('未启用')
    pack = _active_pack()
    cli = _client_obj()
    try:
        if not cli.running() or cli.pack != pack:
            cli.start(pack)
        res, sec = cli.ocr(img, timeout)
        _last_error = ''
        return res, sec
    except Exception as e:
        _note_error(e)
        raise


def status():
    cfg = _read_cfg()
    name = cfg.get('pack') or default_pack()
    installed = _pack_installed(name)
    manifest = _pack_manifest(name) if name else {}
    provider = str(manifest.get('provider') or DEFAULT_PROVIDER)
    supported = _provider_supported(provider)
    cli = _client_obj()
    pk = platform_key()
    return {
        'ok': True,
        'enabled': bool(cfg.get('enabled') and installed and time.time() >= _retry_after),
        'installed': bool(installed),
        'can_enable': bool(installed),
        'can_install': bool(supported),
        'supported': bool(supported),
        'platform': pk,
        'platform_label': _PLATFORM_LABELS.get(pk, pk),
        'provider': provider if installed and supported else '',
        'provider_label': _provider_label(provider) if installed and supported else '',
        'pack': name,
        'pack_mb': _pack_size_mb(name) if installed else 0.0,
        'gpu': gpu_info(),
        'worker': cli.status() if cli else {'running': False, 'ready': False, 'pack': ''},
        'last_error': _last_error,
        'dir': str(packs_root()),
    }


def set_enabled(on):
    cfg = _read_cfg()
    name = cfg.get('pack') or default_pack()
    if on and not _provider_supported(DEFAULT_PROVIDER):
        return {'ok': False, 'err': '当前平台暂无显卡加速运行时', 'accel': status()}
    if on and not _pack_installed(name):
        return {'ok': False, 'err': '运行时未安装', 'accel': status()}
    cfg['enabled'] = bool(on)
    cfg['pack'] = name if on else (cfg.get('pack') or '')
    _write_cfg(cfg)
    if on:
        ensure_worker_async()
    else:
        _client_obj().stop()
    return {'ok': True, 'accel': status()}


def install_zip(upload_path):
    """导入官方 zip：manifest.json + site-packages/onnxruntime/**。

    当前只接受 Windows / provider=dml；manifest 里的 os/arch 是可选的第二道锁，
    以后加 CoreML/CUDA 包时先在该平台实现 worker，再放开 `_provider_supported`。
    """
    upload_path = Path(upload_path)
    if not _provider_supported(DEFAULT_PROVIDER):
        raise RuntimeError('当前平台暂不支持显卡加速运行时')
    tmp = None
    try:
        with zipfile.ZipFile(upload_path) as z:
            names = z.namelist()
            if 'manifest.json' not in names:
                raise RuntimeError('zip 里缺 manifest.json')
            manifest = json.loads(z.read('manifest.json').decode('utf-8'))
            if not isinstance(manifest, dict):
                raise RuntimeError('manifest.json 不是对象')
            name = str(manifest.get('name') or '')
            if not _valid_pack_name(name):
                raise RuntimeError('manifest.name 不合法')
            provider = str(manifest.get('provider') or '')
            if not _provider_supported(provider):
                raise RuntimeError('当前平台不支持 provider=%s 的包' % (provider or '?'))
            if manifest.get('os') and str(manifest.get('os')) != platform_key():
                raise RuntimeError('包平台不匹配：需要 %s' % manifest.get('os'))
            if manifest.get('arch') and str(manifest.get('arch')) != arch_key():
                raise RuntimeError('包架构不匹配：需要 %s' % manifest.get('arch'))
            if not any(n.startswith('site-packages/onnxruntime/') for n in names):
                raise RuntimeError('zip 里没有 site-packages/onnxruntime')
            tmp = Path(tempfile.mkdtemp(prefix='.install-', dir=str(packs_root())))
            root = tmp.resolve()
            for n in names:
                if n.endswith('/'):
                    continue
                dest = (tmp / n).resolve()
                if root not in dest.parents and dest != root:
                    raise RuntimeError('zip 路径越界：%s' % n)
            z.extractall(tmp)
        capi = tmp / 'site-packages' / 'onnxruntime' / 'capi'
        if not (capi / 'onnxruntime.dll').is_file() or not (capi / 'DirectML.dll').is_file():
            raise RuntimeError('包内缺少 onnxruntime.dll 或 DirectML.dll')
        target = pack_dir(name)
        # 先停 worker 再换目录：Windows 上 old worker 的 DLL 还映射在 target 里，
        # 直接 rmtree 会失败，shutil.move 就会把新包塞进旧目录（实测踩过）。
        _client_obj().stop()
        time.sleep(0.6)
        old = None
        if target.exists():
            old = target.with_name('%s.old-%d' % (target.name, int(time.time())))
            os.replace(str(target), str(old))
        try:
            shutil.move(str(tmp), str(target))
            tmp = None
        except Exception:
            if old is not None and not target.exists():
                os.replace(str(old), str(target))
            raise
        if old is not None:
            shutil.rmtree(old, ignore_errors=True)
        _write_cfg({'enabled': True, 'pack': name})
        ensure_worker_async()
        return {'ok': True, 'accel': status()}
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)


def remove_pack():
    cfg = _read_cfg()
    name = cfg.get('pack') or default_pack()
    _client_obj().stop()
    if _valid_pack_name(name):
        shutil.rmtree(pack_dir(name), ignore_errors=True)
    _write_cfg({'enabled': False, 'pack': ''})
    return {'ok': True, 'accel': status()}


def _test_font(size):
    """测速图用的字体：Windows/mac/Linux 各找常见中文字体，找不到就用默认。"""
    from pathlib import Path as _P
    from PIL import ImageFont
    candidates = [
        r'C:\Windows\Fonts\msyh.ttc',
        '/System/Library/Fonts/PingFang.ttc',
        '/System/Library/Fonts/Hiragino Sans GB.ttc',
        '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    ]
    for p in candidates:
        try:
            if _P(p).is_file():
                return ImageFont.truetype(p, size)
        except Exception as e:
            _log('测速字体不可用：%s（%s）' % (p, e))
            continue
    return ImageFont.load_default()


def self_test():
    """用一张真实文字图跑一次，返回耗时；用于设置页「测速」。"""
    try:
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (720, 220), 'white')
        d = ImageDraw.Draw(img)
        font = _test_font(34)
        d.text((30, 40), 'Memex OCR 加速测试', font=font, fill='black')
        d.text((30, 110), '%s 1234567890' % _provider_label(DEFAULT_PROVIDER),
               font=font, fill='black')
        import numpy as np
        arr = np.array(img)[:, :, ::-1]
        t0 = time.time()
        res, sec = ocr(arr, timeout=90)
        return {'ok': True, 'ms': round(sec * 1000, 1), 'n': len(res),
                'wall_ms': round((time.time() - t0) * 1000, 1)}
    except Exception as e:
        return {'ok': False, 'err': str(e)[:300]}
