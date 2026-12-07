# -*- coding: utf-8 -*-
"""本地语义检索（第 487 项）。

设计目标：
  · 纯本地：模型、词表、向量索引都在本机，不联网、不上传；
  · 可回退：模型缺失 / 索引没建好 / 出错时，调用方继续走原来的 FTS；
  · 可增量：按 path + mtime + size + 正文 sha1 判断，没变就不重算；
  · 不挡主流程：embedding 在后台线程跑，搜索先用已经建好的部分。

模型：BAAI/bge-small-zh-v1.5 的 ONNX int8 版本（512 维，约 24 MB），
词表 vocab.txt 约 107 KB。两者放在 assets/semantic/ 下，随安装包分发。

索引文件与 brain.db 同目录：brain.semantic.db。单独一个库，避免和主库的
FTS 写事务抢锁；主库只读，语义库只由本模块的后台线程写。
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path
from typing import Callable, Iterable

MODEL_NAME = 'bge-small-zh-v1.5-int8-cls'
DIM = 512
MAX_CHARS = 480
OVERLAP = 64
BATCH = 8
MIN_SCORE = 0.55
# BGE v1.5 检索建议：短 query 前加这句，正例会被拉高、无关文本会被压低。
QUERY_PREFIX = '为这个句子生成表示以用于检索相关文章：'
# 长篇小说的全文有几 MB，全量切块建索引会让首次体验变成几小时；
# 语义检索只需要覆盖开头足够多的上下文，正文仍由 GetDoc 按需读全文。
MAX_DOC_CHARS = 16000

_MODEL_DIR = Path(__file__).resolve().parent / 'assets' / 'semantic'
_MODEL_PATH = _MODEL_DIR / 'model_int8.onnx'
_VOCAB_PATH = _MODEL_DIR / 'vocab.txt'

_LOCK = threading.RLock()
_STATE = {
    'available': False, 'status': 'off', 'phase': '', 'done': 0, 'total': 0,
    'files': 0, 'chunks': 0, 'error': '', 'model': MODEL_NAME, 'dim': DIM,
    'started': 0, 'finished': 0,
}
_STOP = threading.Event()
_THREAD = None
_DB_PATH = None
_BODY_GET: Callable[[str], str] | None = None
_LIST_DOCS: Callable[[], list] | None = None
_EMBEDDER = None
_CACHE = None
_CACHE_KEY = None
_WARMING = [False]
_WARM_LOCK = threading.Lock()


def semantic_db_path(db_path: str | os.PathLike) -> Path:
    p = Path(db_path)
    return p.with_name(p.stem + '.semantic.db')


def available() -> bool:
    try:
        return _MODEL_PATH.is_file() and _VOCAB_PATH.is_file() \
            and _MODEL_PATH.stat().st_size > 1_000_000
    except OSError:
        return False


def status() -> dict:
    with _LOCK:
        out = dict(_STATE)
    out['available'] = available()
    if out['available'] and out['status'] == 'off':
        out['status'] = 'idle'
    out['db'] = str(semantic_db_path(_DB_PATH)) if _DB_PATH else ''
    return out


def configure(db_path: str | os.PathLike, body_get: Callable[[str], str],
              list_docs: Callable[[], list]) -> None:
    """由 brain 注入：主库路径、按路径取正文、列出待索引文档。"""
    global _DB_PATH, _BODY_GET, _LIST_DOCS
    _DB_PATH = str(db_path)
    _BODY_GET = body_get
    _LIST_DOCS = list_docs
    with _LOCK:
        _STATE['available'] = available()


def start() -> dict:
    """启动/续跑后台建索引。已在跑就只回状态。"""
    global _THREAD
    if not available():
        with _LOCK:
            _STATE.update(status='unavailable', error='semantic model missing')
        return status()
    if _THREAD is not None and _THREAD.is_alive():
        return status()
    if not _DB_PATH or _BODY_GET is None or _LIST_DOCS is None:
        with _LOCK:
            _STATE.update(status='error', error='semantic not configured')
        return status()
    _STOP.clear()
    _THREAD = threading.Thread(target=_worker, name='memex-semantic', daemon=True)
    _THREAD.start()
    # 索引线程不阻塞；另起一个预热线程，让第一次搜索不用等 500 MB 向量落内存
    warm_async(5.0)
    return status()


def stop() -> None:
    _STOP.set()


def _connect(path: Path, readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        con = sqlite3.connect('file:%s?mode=ro' % str(path).replace('?', '%3f'),
                              uri=True, timeout=4.0, check_same_thread=False)
    else:
        con = sqlite3.connect(str(path), timeout=8.0, check_same_thread=False)
        con.execute('PRAGMA journal_mode=WAL')
        con.execute('PRAGMA synchronous=NORMAL')
    con.execute('PRAGMA busy_timeout=6000')
    return con


def _schema(con: sqlite3.Connection) -> None:
    con.execute("""CREATE TABLE IF NOT EXISTS docs(
        path TEXT PRIMARY KEY, mtime REAL, size REAL, sha1 TEXT,
        chunks INTEGER, dim INTEGER, model TEXT)""")
    con.execute("""CREATE TABLE IF NOT EXISTS chunks(
        path TEXT, idx INTEGER, start INTEGER, length INTEGER, vec BLOB,
        PRIMARY KEY(path, idx))""")
    con.execute('CREATE INDEX IF NOT EXISTS idx_sem_chunks_path ON chunks(path)')
    con.execute('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)')
    con.commit()


def _clean_text(s: str) -> str:
    s = str(s or '')
    s = s.replace('\x00', ' ')
    # 孤立代理字符会让 SQLite/UTF-8 编码炸掉
    return s.encode('utf-8', 'ignore').decode('utf-8', 'replace')


def _chunks(text: str) -> list[tuple[int, int]]:
    """按字符切块，尽量在换行/句号处断开。返回 (start, length)。"""
    text = _clean_text(text)[:MAX_DOC_CHARS]
    n = len(text)
    if not text.strip():
        return []
    out = []
    start = 0
    while start < n:
        end = min(start + MAX_CHARS, n)
        if end < n:
            floor = start + int(MAX_CHARS * 0.62)
            cut = max(text.rfind('\n', floor, end), text.rfind('。', floor, end),
                      text.rfind('；', floor, end), text.rfind('.', floor, end))
            if cut > floor:
                end = cut + 1
        piece = text[start:end]
        if piece.strip():
            out.append((start, end - start))
        if end >= n:
            break
        start = max(end - OVERLAP, start + 1)
    return out


class _Embedder:
    def __init__(self):
        import numpy as np
        import onnxruntime as ort

        self.np = np
        self.vocab = {}
        with open(_VOCAB_PATH, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f):
                self.vocab[line.rstrip('\n')] = i
        self.unk = self.vocab.get('[UNK]', 100)
        self.cls = self.vocab.get('[CLS]', 101)
        self.sep = self.vocab.get('[SEP]', 102)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 2))
        opts.inter_op_num_threads = 1
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.sess = ort.InferenceSession(str(_MODEL_PATH), sess_options=opts,
                                         providers=['CPUExecutionProvider'])
        self._run_lock = threading.Lock()

    def _basic(self, s: str) -> list[str]:
        s = s.lower()
        out, buf = [], ''
        for ch in s:
            o = ord(ch)
            cat = unicodedata.category(ch)
            if ch.isspace() or cat.startswith('P') or cat == 'So':
                if buf:
                    out.append(buf)
                    buf = ''
                if ch.strip():
                    out.append(ch)
            elif 0x4e00 <= o <= 0x9fff or 0x3400 <= o <= 0x4dbf or 0xf900 <= o <= 0xfaff:
                if buf:
                    out.append(buf)
                    buf = ''
                out.append(ch)
            else:
                buf += ch
        if buf:
            out.append(buf)
        return out

    def _wordpiece(self, w: str) -> list[int]:
        if w in self.vocab:
            return [self.vocab[w]]
        out = []
        start = 0
        while start < len(w):
            end = len(w)
            cur = None
            while start < end:
                piece = w[start:end] if start == 0 else '##' + w[start:end]
                if piece in self.vocab:
                    cur = piece
                    break
                end -= 1
            if cur is None:
                return [self.unk]
            out.append(self.vocab[cur])
            start = end
        return out

    def encode(self, text: str, maxlen: int = 512) -> list[int]:
        ids = [self.cls]
        for w in self._basic(text):
            ids.extend(self._wordpiece(w))
            if len(ids) >= maxlen - 1:
                break
        return ids[:maxlen - 1] + [self.sep]

    def embed(self, texts: Iterable[str]) -> 'list':
        texts = list(texts)
        if not texts:
            return []
        # 按 batch 跑；每批单独 padding，短文本不会因为别人的长文本白算
        out = []
        for i in range(0, len(texts), BATCH):
            batch = texts[i:i + BATCH]
            seqs = [self.encode(t, 512) for t in batch]
            mlen = max(len(x) for x in seqs) if seqs else 1
            ids = self.np.zeros((len(seqs), mlen), dtype=self.np.int64)
            mask = self.np.zeros((len(seqs), mlen), dtype=self.np.int64)
            for j, seq in enumerate(seqs):
                ids[j, :len(seq)] = seq
                mask[j, :len(seq)] = 1
            with self._run_lock:
                last = self.sess.run(None, {
                    'input_ids': ids, 'attention_mask': mask,
                    'token_type_ids': self.np.zeros_like(ids),
                })[0]
            # BGE 用 CLS pooling（不是 mean），再 L2 normalize；用错池化会让无关文本
            # 的余弦也挤在 0.5 附近，前端就会看到一堆“语义命中”的噪声。
            vec = last[:, 0]
            norm = self.np.linalg.norm(vec, axis=1, keepdims=True)
            vec = vec / self.np.maximum(norm, 1e-9)
            out.extend(vec)
        return out


def _embedder() -> _Embedder:
    global _EMBEDDER
    with _LOCK:
        if _EMBEDDER is None:
            _EMBEDDER = _Embedder()
        return _EMBEDDER


def _worker() -> None:
    global _CACHE, _CACHE_KEY
    try:
        docs = list(_LIST_DOCS() or [])
    except Exception as e:
        with _LOCK:
            _STATE.update(status='error', error='list docs: %r' % (e,))
        return
    with _LOCK:
        _STATE.update(status='building', phase='load', done=0,
                      total=len(docs), files=0, chunks=0,
                      error='', started=int(time.time()), finished=0)
    try:
        emb = _embedder()
    except Exception as e:
        with _LOCK:
            _STATE.update(status='error', error='model load: %r' % (e,))
        return

    sem_path = semantic_db_path(_DB_PATH)
    con = None
    try:
        con = _connect(sem_path)
        _schema(con)
        old = {r[0]: r[1:] for r in con.execute(
            'SELECT path, mtime, size, sha1, chunks, model FROM docs')}
        with _LOCK:
            _STATE['phase'] = 'index'
        for n, row in enumerate(docs, 1):
            if _STOP.is_set():
                with _LOCK:
                    _STATE['phase'] = 'stopped'
                break
            try:
                path = row[0]
                if len(row) >= 3:
                    mtime, size = float(row[1] or 0), float(row[2] or 0)
                else:
                    st = os.stat(path)
                    mtime, size = st.st_mtime, st.st_size
            except Exception:
                continue
            old_row = old.get(path)
            if old_row and old_row[4] == MODEL_NAME \
                    and abs(float(old_row[0] or 0) - mtime) < 2 \
                    and abs(float(old_row[1] or 0) - size) < 1:
                with _LOCK:
                    _STATE['done'] = n
                    _STATE['files'] = int(_STATE.get('files') or 0) + 1
                    _STATE['chunks'] = int(_STATE.get('chunks') or 0) + int(old_row[3] or 0)
                continue
            try:
                text = _BODY_GET(path) or ''
            except Exception:
                text = ''
            if not text.strip():
                with _LOCK:
                    _STATE['done'] = n
                continue
            sha = hashlib.sha1(text.encode('utf-8', 'ignore')).hexdigest()
            if old_row and old_row[4] == MODEL_NAME and old_row[2] == sha:
                con.execute('UPDATE docs SET mtime=?, size=? WHERE path=?',
                            (mtime, size, path))
                con.commit()
                with _LOCK:
                    _STATE['done'] = n
                    _STATE['files'] = int(_STATE.get('files') or 0) + 1
                    _STATE['chunks'] = int(_STATE.get('chunks') or 0) + int(old_row[3] or 0)
                continue
            spans = _chunks(text)
            if not spans:
                with _LOCK:
                    _STATE['done'] = n
                continue
            try:
                vecs = emb.embed([text[a:a + ln] for a, ln in spans])
            except Exception as e:
                with _LOCK:
                    _STATE.update(status='error', error='embed: %r' % (e,))
                return
            try:
                con.execute('DELETE FROM chunks WHERE path=?', (path,))
                con.executemany(
                    'INSERT INTO chunks(path, idx, start, length, vec) VALUES(?,?,?,?,?)',
                    [(path, i, a, ln,
                      vecs[i].astype('<f4', copy=False).tobytes())
                     for i, (a, ln) in enumerate(spans)])
                con.execute(
                    'INSERT OR REPLACE INTO docs(path, mtime, size, sha1, chunks, dim, model) '
                    'VALUES(?,?,?,?,?,?,?)',
                    (path, mtime, size, sha, len(spans), DIM, MODEL_NAME))
                con.commit()
            except Exception as e:
                try:
                    con.rollback()
                except Exception:
                    pass
                with _LOCK:
                    _STATE.update(status='error', error='write: %r' % (e,))
                return
            with _LOCK:
                _STATE['done'] = n
                _STATE['files'] = int(_STATE.get('files') or 0) + 1
                _STATE['chunks'] = int(_STATE.get('chunks') or 0) + len(spans)
        with _LOCK:
            if _STATE['status'] == 'building':
                _STATE.update(status='ready', phase='done', finished=int(time.time()))
        _CACHE = None
        _CACHE_KEY = None
        # 重建完成后缓存已失效：再预热一次，别把下一次搜索又变成冷读
        warm_async(1.0)
    except Exception as e:
        with _LOCK:
            _STATE.update(status='error', error='worker: %r' % (e,))
    finally:
        try:
            if con is not None:
                con.close()
        except Exception:
            pass


def _load_cache() -> tuple:
    global _CACHE, _CACHE_KEY
    path = semantic_db_path(_DB_PATH)
    try:
        st = path.stat()
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    if _CACHE is not None and _CACHE_KEY == key:
        return _CACHE
    con = None
    try:
        con = _connect(path, readonly=True)
        rows = con.execute(
            'SELECT path, idx, start, length, vec FROM chunks ORDER BY path, idx').fetchall()
    except Exception:
        return None
    finally:
        try:
            if con is not None:
                con.close()
        except Exception:
            pass
    if not rows:
        _CACHE, _CACHE_KEY = (None, None, None), key
        return _CACHE
    import numpy as np
    paths, starts, lens, blobs = [], [], [], []
    for p, _idx, a, ln, blob in rows:
        try:
            v = np.frombuffer(blob, dtype='<f4')
        except Exception:
            continue
        if v.size != DIM:
            continue
        paths.append(p)
        starts.append(int(a))
        lens.append(int(ln))
        blobs.append(v)
    if not blobs:
        _CACHE, _CACHE_KEY = (None, None, None), key
        return _CACHE
    mat = np.stack(blobs).astype(np.float32, copy=False)
    _CACHE, _CACHE_KEY = (mat, paths, starts, lens), key
    return _CACHE


def is_warm() -> bool:
    """向量缓存是否已经在内存里。

    503：`_load_cache()` 会把 50 多万条 chunk 向量一次性读进 numpy 矩阵。冷启动后
    第一次搜索要读几百 MB 的 semantic.db；Windows 把进程工作集清掉之后，这一下
    能卡十几秒。快搜窗的「闲置几小时第一次搜很久、重开秒出」就是它 —— 重开时缓存
    已经在内存里了。搜索路径只吃「已预热」的缓存，没热就先用 FTS 出结果。
    """
    return _CACHE is not None


def warm() -> bool:
    """把向量缓存读进内存。失败只回 False，绝不抛给搜索线程。"""
    try:
        return _load_cache() is not None
    except Exception:
        return False


def warm_async(delay: float = 0.0) -> None:
    """后台预热，重复调用只留一个线程。启动后延迟几秒再跑，别和首屏索引抢磁盘。"""
    with _WARM_LOCK:
        if _CACHE is not None or _WARMING[0]:
            return
        _WARMING[0] = True

    def _run():
        try:
            if delay > 0:
                time.sleep(delay)
            warm()
        finally:
            with _WARM_LOCK:
                _WARMING[0] = False

    threading.Thread(target=_run, name='memex-semantic-warm', daemon=True).start()


def _query_terms(q: str) -> set[str]:
    """检索用的词面闸门：语义分够但片段完全不提关键词的，不放进主搜索。

    BGE 相似度对「流程/方案」这类泛词很敏感，单靠阈值会把「处置流程」当成
    「报销流程」。这里只要求片段/文件名至少命中一个实词，宁可少补几条。
    """
    stop = {'怎么', '怎样', '什么', '如何', '哪个', '哪些', '多少', '为什么',
            '流程', '方案', '方法', '步骤', '办法', '相关', '文章', '内容',
            '一下', '请问', '想要', '需要', '可以', '是否', '以及', '这个', '那个'}
    q = str(q or '').lower()
    terms = set()
    for seg in re.findall(r'[\u4e00-\u9fff]+|[a-z0-9_]+', q):
        if seg.isascii():
            if len(seg) >= 2 and seg not in stop:
                terms.add(seg)
            continue
        if len(seg) == 1:
            continue
        if seg not in stop:
            terms.add(seg)
        for i in range(len(seg) - 1):
            bg = seg[i:i + 2]
            if bg not in stop:
                terms.add(bg)
    return terms


def search(query: str, limit: int = 20, prefix: str = '') -> list[dict]:
    """返回与 mini_search 兼容的 items；没有索引/模型时回空。"""
    q = str(query or '').strip()
    if not q:
        return []
    cache = _load_cache()
    if not cache or cache[0] is None:
        return []
    mat, paths, starts, lens = cache
    try:
        qv = _embedder().embed([QUERY_PREFIX + q])[0]
    except Exception:
        return []
    import numpy as np
    scores = mat @ qv.astype(np.float32, copy=False)
    if prefix:
        pre = os.path.normcase(os.path.normpath(prefix)).rstrip('\\/')
        keep = np.array([os.path.normcase(os.path.normpath(p)).startswith(pre)
                         for p in paths], dtype=bool)
        if not keep.any():
            return []
        scores = np.where(keep, scores, -1.0)
    topn = min(len(scores), max(50, int(limit) * 8))
    idx = np.argpartition(-scores, topn - 1)[:topn] if topn < len(scores) else np.arange(len(scores))
    idx = idx[np.argsort(-scores[idx])]
    best: dict[str, tuple[float, int]] = {}
    for i in idx:
        sc = float(scores[i])
        if sc < MIN_SCORE:
            break
        p = paths[int(i)]
        if p not in best or sc > best[p][0]:
            best[p] = (sc, int(i))
    out = []
    terms = _query_terms(q)
    for p, (sc, i) in sorted(best.items(), key=lambda kv: -kv[1][0])[:max(1, int(limit))]:
        try:
            st = os.stat(p)
            mtime, size = st.st_mtime, st.st_size
        except OSError:
            continue
        try:
            body = _BODY_GET(p) or ''
        except Exception:
            body = ''
        a, ln = starts[i], lens[i]
        snip = body[max(0, a - 40):min(len(body), a + ln + 40)]
        snip = re.sub(r'\s+', ' ', snip).strip()
        if not snip:
            snip = os.path.basename(p)
        if terms:
            hay = (snip + ' ' + os.path.basename(p)).lower()
            if not any(t in hay for t in terms):
                continue
        out.append({
            'n': os.path.basename(p), 'p': p, 'd': os.path.dirname(p),
            't': 'file', 'e': os.path.splitext(p)[1].lower(),
            'm': mtime, 's': size, 'z': size, 'ty': 'hit',
            'b': snip[:260], 'sem': 1, 'score': round(sc, 4),
        })
    return out
