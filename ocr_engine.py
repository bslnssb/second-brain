# -*- coding: utf-8 -*-
"""OCR 引擎统一入口（第 380 项）。

背景：原来各处直接 `from rapidocr_onnxruntime import RapidOCR` 并依赖其
`ocr(img) -> ([[box, text, score], ...], elapse)` 的旧契约。第 380 项把引擎
升到 RapidOCR 3.x + PP-OCRv6 small（Apache-2.0，模型随包内置、全离线），
3.x 的 API 变成 `engine(img) -> RapidOCROutput`（`.txts/.scores/.boxes`）。

为了不动 brain / snip_ocr / selftest / env_check 里既有的调用与排序逻辑，
这里做一个薄适配层：对外仍然是「可调用对象 → (旧格式列表, 耗时)」。

模型：PP-OCRv6 det/rec small（rapidocr 3.x wheel 里自带，不需要联网下载）。
选它的依据是 180DPI 下的本机实测：与 v4 同为 0.8~1.5s/页、峰值内存无差别，
印刷体页码召回比 v4 更全，且省掉一套 16MB 的旧模型。
"""
import hashlib
import sys
import threading
import time

_lock = threading.Lock()
_engine = None
_info = {}


def _model_dir():
    try:
        import rapidocr
        from pathlib import Path
        return Path(rapidocr.__file__).parent / 'models'
    except Exception:
        return None


def engine_info():
    """给体检 / 关于页用：引擎版本、模型文件名与大小。"""
    if _info:
        return dict(_info)
    out = {'engine': 'rapidocr'}
    try:
        import importlib.metadata as md
        out['version'] = md.version('rapidocr')
    except Exception:
        out['version'] = '?'
    d = _model_dir()
    models = []
    try:
        if d and d.is_dir():
            for p in sorted(d.glob('*.onnx')):
                models.append({'name': p.name, 'mb': round(p.stat().st_size / 1e6, 2)})
    except Exception:
        pass
    out['models'] = models
    out['models_dir'] = str(d) if d else ''
    _info.update(out)
    return dict(out)


def model_digest():
    """模型 SHA-256，用于固定工件身份（合规要求：不能只看文件名）。"""
    d = _model_dir()
    out = {}
    try:
        if not d:
            return out
        for p in sorted(d.glob('*.onnx')):
            h = hashlib.sha256()
            with open(p, 'rb') as f:
                for chunk in iter(lambda: f.read(1 << 20), b''):
                    h.update(chunk)
            out[p.name] = h.hexdigest()
    except Exception:
        pass
    return out


def _ensure_frozen_cv2():
    """macOS PyInstaller 包内优先按扩展模块加载 cv2。

    onedir 包里 `Frameworks/cv2/`（包目录，带 __init__.py）与
    `Resources/cv2/cv2.abi3.so` 同时存在。`cv2/__init__.py` 的 bootstrap
    会先 pop 掉 sys.modules['cv2'] 再 `import cv2` 找原生扩展，但 sys.path[0]
    是 Frameworks，于是又一次命中包目录，抛出「recursion is detected during
    loading of cv2」。结果 OCR 引擎被静默吞掉，扫描版 PDF 抽不出一个字。
    这里在 rapidocr 首次 import cv2 之前，直接把包内原生扩展注册成顶层 cv2。
    源码运行 / Windows 不受影响。"""
    if sys.platform != 'darwin' or not getattr(sys, 'frozen', False):
        return
    cur = sys.modules.get('cv2')
    if cur is not None and hasattr(cur, 'imdecode'):
        return
    import glob
    import importlib.util
    import os
    contents = os.path.dirname(os.path.dirname(os.path.abspath(sys.executable)))
    roots = [os.path.join(contents, 'Resources', 'cv2'),
             os.path.join(contents, 'Frameworks', 'cv2')]
    meipass = getattr(sys, '_MEIPASS', '') or ''
    if meipass:
        roots.append(os.path.join(meipass, 'cv2'))
    for d in roots:
        try:
            sos = sorted(glob.glob(os.path.join(d, 'cv2*.so')))
        except OSError:
            sos = []
        for so in sos:
            try:
                spec = importlib.util.spec_from_file_location('cv2', so)
                if spec is None or spec.loader is None:
                    continue
                mod = importlib.util.module_from_spec(spec)
                sys.modules['cv2'] = mod
                spec.loader.exec_module(mod)
                try:
                    delattr(sys, 'OpenCV_LOADER')
                except Exception:
                    pass
                return
            except Exception:
                sys.modules.pop('cv2', None)


def get_engine():
    """惰性加载单例；首次约 1~2 秒。"""
    global _engine
    if _engine is None:
        with _lock:
            if _engine is None:
                _ensure_frozen_cv2()
                from rapidocr import RapidOCR
                # log_level=error：静默掉「某页没检出文字」这类 WARNING，别写进 debug.log
                # 第 399 项：扫描件定位命中页会在后台连续 OCR，默认 -1 会让 onnxruntime
                # 吃满所有核（实测 3 核多），用户前台搜索明显被打扰 → 限 2 线程 + 1 个
                # inter-op，单页约 0.5~1s，整份 30 页 6~10s，够快也不卡。
                _engine = RapidOCR(params={'Global.log_level': 'error',
                                           'EngineConfig.onnxruntime.intra_op_num_threads': 2,
                                           'EngineConfig.onnxruntime.inter_op_num_threads': 1})
    return _engine


class RapidOCRCompat:
    """旧契约包装：ocr(img) -> ([[box, text, score], ...], elapse秒)。"""

    def __call__(self, img):
        # 第 553 项：装了 DirectML 加速包并且 worker 已热起来，就走 GPU；
        # worker 没就绪 / 跑挂 / 超时都立刻回 CPU，不能把搜索卡住。
        try:
            import ocr_accel
            if ocr_accel.ready():
                res, sec = ocr_accel.ocr(img)
                return res, sec
        except Exception as e:
            print('[ocr-accel] 加速失败，回 CPU：%s' % e, file=sys.stderr, flush=True)
        eng = get_engine()
        t0 = time.time()
        out = eng(img)
        txts = list(getattr(out, 'txts', None) or ())
        scores = list(getattr(out, 'scores', None) or ())
        boxes = getattr(out, 'boxes', None)
        if boxes is None:
            boxes = [None] * len(txts)
        res = []
        for i, txt in enumerate(txts):
            box = boxes[i]
            try:
                box = [[float(x), float(y)] for x, y in box]
            except Exception:
                box = None
            score = float(scores[i]) if i < len(scores) else 0.0
            res.append([box, txt, score])
        return res, time.time() - t0
