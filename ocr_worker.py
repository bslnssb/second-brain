# -*- coding: utf-8 -*-
"""第 553 项：OCR DirectML worker 入口。

由 ocr_accel.WorkerClient 用 `Memex.exe --ocr-worker --runtime <pack>/site-packages`
拉起；stdout 只输出一行 JSON 结果，日志一律走 stderr。
"""
import argparse
import base64
import json
import os
import sys
import time


def _prepare(runtime, provider='dml'):
    runtime = os.path.abspath(runtime)
    if not os.path.isdir(runtime):
        raise SystemExit('runtime 不存在: %s' % runtime)
    sys.path.insert(0, runtime)
    capi = os.path.join(runtime, 'onnxruntime', 'capi')
    if os.path.isdir(capi):
        if hasattr(os, 'add_dll_directory'):
            # Windows：DLL 搜索路径必须显式加，否则 onnxruntime 找不到 DirectML.dll
            os.add_dll_directory(capi)
        else:
            # Linux/macOS：动态库一般按 rpath 找；把 capi 放进库搜索路径兜底。
            key = 'DYLD_LIBRARY_PATH' if sys.platform == 'darwin' else 'LD_LIBRARY_PATH'
            old = os.environ.get(key) or ''
            os.environ[key] = capi + (os.pathsep + old if old else '')
    import onnxruntime as ort
    want = {'dml': 'DmlExecutionProvider', 'coreml': 'CoreMLExecutionProvider'}.get(provider)
    providers = ort.get_available_providers()
    if want and want not in providers:
        raise SystemExit('%s 不可用: %s' % (want, providers))


def _build(provider='dml'):
    from rapidocr import RapidOCR
    from rapidocr.ch_ppocr_rec.main import TextRecognizer

    # GPU 上动态宽度会反复重编译；固定成 PP-OCR 标准 48x320（P0 实测最慢从 7s 降到 0.5s）
    if not getattr(TextRecognizer, '_memex_fixed_width', False):
        _orig = TextRecognizer.resize_norm_img

        def _fixed(self, img, max_wh_ratio):
            return _orig(self, img, 320 / 48)

        TextRecognizer.resize_norm_img = _fixed
        TextRecognizer._memex_fixed_width = True

    params = {
        'Global.log_level': 'error',
        'EngineConfig.onnxruntime.intra_op_num_threads': 2,
        'EngineConfig.onnxruntime.inter_op_num_threads': 1,
    }
    if provider == 'dml':
        params['EngineConfig.onnxruntime.use_dml'] = True
    elif provider == 'coreml':
        # macOS 官方 onnxruntime wheel 自带 CoreML EP，不需要额外运行时包。
        params['EngineConfig.onnxruntime.use_coreml'] = True
    else:
        raise SystemExit('不支持的 provider: %s' % provider)
    return RapidOCR(params=params)


def _prewarm(eng):
    import numpy as np
    from PIL import Image

    t0 = time.perf_counter()
    eng._load_det_model()
    eng._load_rec_model()
    eng._load_cls_model()
    # 常见 A4 150DPI 尺寸；别的尺寸第一张会多花一次 det 编译
    eng(np.full((1754, 1240, 3), 255, dtype=np.uint8))
    for n in range(1, 7):
        eng.text_rec.session(np.zeros((n, 3, 48, 320), dtype=np.float32))
        eng.text_cls.session(np.zeros((n, 3, 48, 192), dtype=np.float32))
    return round(time.perf_counter() - t0, 2)


def _ocr(eng, img):
    t0 = time.perf_counter()
    out = eng(img)
    txts = list(getattr(out, 'txts', None) or ())
    scores = [float(x) for x in (getattr(out, 'scores', None) or ())]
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
        res.append([box, str(txt), scores[i] if i < len(scores) else 0.0])
    return res, round((time.perf_counter() - t0) * 1000, 1)


def main(argv):
    # 父进程按 UTF-8 收发；windowed exe 的默认 stdout 可能是 GBK，先统一。
    if sys.stdin is not None:
        sys.stdin.reconfigure(encoding='utf-8')
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8')
    if sys.stderr is not None:
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser()
    ap.add_argument('--runtime', required=True)
    ap.add_argument('--provider', default='dml', choices=('dml', 'coreml'))
    ap.add_argument('--serve', action='store_true')
    ap.add_argument('--image', default='')
    args = ap.parse_args(argv)

    _prepare(args.runtime, args.provider)
    eng = _build(args.provider)
    warm = _prewarm(eng)

    if args.image:
        res, ms = _ocr(eng, args.image)
        print(json.dumps({'ready': True, 'prewarm_s': warm, 'ms': ms,
                          'n': len(res), 'text': '\n'.join(x[1] for x in res)},
                         ensure_ascii=False), flush=True)
        return

    print(json.dumps({'ready': True, 'prewarm_s': warm}, ensure_ascii=False), flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if req.get('cmd') == 'quit':
                break
            if req.get('path'):
                img = req['path']
            elif req.get('b64'):
                import cv2
                import numpy as np
                raw = base64.b64decode(req['b64'])
                img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
                if img is None:
                    raise RuntimeError('图片解码失败')
            else:
                raise RuntimeError('缺 path/b64')
            res, ms = _ocr(eng, img)
            print(json.dumps({'id': req.get('id'), 'ms': ms, 'n': len(res),
                              'res': res}, ensure_ascii=False), flush=True)
        except Exception as e:
            print(json.dumps({'id': None, 'error': repr(e)[:300]}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
