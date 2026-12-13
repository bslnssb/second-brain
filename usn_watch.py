# -*- coding: utf-8 -*-
"""第 530 项：按卷读 NTFS USN Journal（相当于 Everything 的实时更新方式）。

为什么换：以前用 ReadDirectoryChangesW 按「目录」监听，只覆盖用户列出来的那几棵
子树，程序关着的时候的增删要等手动更新；一切换目录就要重起句柄，目录多了线程也多。
USN Journal 是 NTFS 自己记的变更日志，**按卷**一份，一条不落，量还很小——
Everything 就是每秒读一次它来保持索引最新。

这里只做「把日志翻译成路径 + 动作码」，落库仍然交给 brain._watch_apply，
和目录监听共用同一套过滤规则与写库节奏（所以不会出现「重建干净了、两天又被
另一条路塞回来」）。

对外只有三个东西：
    ntfs_volumes()                      -> ['C:', 'D:'...]
    Journal(letter)                     -> 打开卷、查日志、读增量
    Journal.read(start_usn)             -> (next_usn, [(path, action), ...])
action 沿用 win32file.ReadDirectoryChangesW 的编码：1 新增 / 2 删除 / 3 修改。
拿不到路径的记录直接跳过（比如刚删掉又立刻被别的进程重建的那种瞬时对象）。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import struct

# ── 常量 ────────────────────────────────────────────────────────────────────
GENERIC_READ = 0x80000000
FILE_SHARE_ALL = 0x1 | 0x2 | 0x4
OPEN_EXISTING = 3
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_READ_ATTRIBUTES = 0x0080

FSCTL_QUERY_USN_JOURNAL = 0x000900F4
FSCTL_READ_USN_JOURNAL = 0x000900BB

# USN_REASON_*
R_DATA_OVERWRITE = 0x00000001
R_DATA_EXTEND = 0x00000002
R_DATA_TRUNCATION = 0x00000004
R_FILE_CREATE = 0x00000100
R_FILE_DELETE = 0x00000200
R_RENAME_OLD_NAME = 0x00001000
R_RENAME_NEW_NAME = 0x00002000
R_BASIC_INFO_CHANGE = 0x00008000
R_HARD_LINK_CHANGE = 0x00010000
R_COMPRESSION_CHANGE = 0x00020000
R_CLOSE = 0x80000000

# 我们真正在乎的：建、删、改名、写内容、改属性。其余（安全描述符、压缩标记…）不看。
WANTED = (R_FILE_CREATE | R_FILE_DELETE | R_RENAME_OLD_NAME | R_RENAME_NEW_NAME
          | R_DATA_OVERWRITE | R_DATA_EXTEND | R_DATA_TRUNCATION
          | R_BASIC_INFO_CHANGE | R_HARD_LINK_CHANGE)

_INVALID = ctypes.c_void_p(-1).value


class _JournalData(ctypes.Structure):
    _fields_ = [('UsnJournalID', ctypes.c_ulonglong),
                ('FirstUsn', ctypes.c_longlong),
                ('NextUsn', ctypes.c_longlong),
                ('LowestValidUsn', ctypes.c_longlong),
                ('MaxUsn', ctypes.c_longlong),
                ('MaximumSize', ctypes.c_ulonglong),
                ('AllocationDelta', ctypes.c_ulonglong)]


class _ReadData(ctypes.Structure):
    _fields_ = [('StartUsn', ctypes.c_longlong),
                ('ReasonMask', ctypes.c_ulong),
                ('ReturnOnlyOnClose', ctypes.c_ulong),
                ('Timeout', ctypes.c_ulonglong),
                ('BytesToWaitFor', ctypes.c_ulonglong),
                ('UsnJournalID', ctypes.c_ulonglong)]


class _FileIdUnion(ctypes.Union):
    _fields_ = [('FileId', ctypes.c_longlong),
                ('ObjectId', ctypes.c_ubyte * 16),
                ('ExtendedFileId', ctypes.c_longlong * 2)]


class _FileIdDesc(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD),
                ('Type', ctypes.c_int),
                ('Id', _FileIdUnion)]


_k32 = ctypes.WinDLL('kernel32', use_last_error=True)

_k32.CreateFileW.restype = wt.HANDLE
_k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
                             wt.DWORD, wt.DWORD, wt.HANDLE]
_k32.DeviceIoControl.restype = wt.BOOL
_k32.DeviceIoControl.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD,
                                 ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
                                 ctypes.c_void_p]
_k32.OpenFileById.restype = wt.HANDLE
_k32.OpenFileById.argtypes = [wt.HANDLE, ctypes.POINTER(_FileIdDesc), wt.DWORD, wt.DWORD,
                              ctypes.c_void_p, wt.DWORD]
_k32.GetFinalPathNameByHandleW.restype = wt.DWORD
_k32.GetFinalPathNameByHandleW.argtypes = [wt.HANDLE, wt.LPWSTR, wt.DWORD, wt.DWORD]
_k32.CloseHandle.argtypes = [wt.HANDLE]
_getfs = ctypes.windll.kernel32.GetVolumeInformationW
_getfs.restype = wt.BOOL
_getfs.argtypes = [wt.LPCWSTR, wt.LPWSTR, wt.DWORD, ctypes.POINTER(wt.DWORD),
                   ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.DWORD), wt.LPWSTR, wt.DWORD]


def _close(h):
    if h:
        try:
            _k32.CloseHandle(h)
        except Exception:
            pass


def ntfs_volumes():
    """本机固定 NTFS 盘的卷名列表（U 盘/网络盘不进 USN 这条路）。"""
    out = []
    try:
        mask = ctypes.windll.kernel32.GetLogicalDrives()
    except Exception:
        return out
    for i in range(26):
        if not (mask >> i) & 1:
            continue
        letter = '%s:' % chr(ord('A') + i)
        root = letter + '\\'
        if ctypes.windll.kernel32.GetDriveTypeW(root) != 3:   # 3 = 固定盘
            continue
        buf = ctypes.create_unicode_buffer(32)
        ok = _getfs(root, None, 0, None, None, None, buf, 32)
        if ok and buf.value.upper() == 'NTFS':
            out.append(letter)
    return out


def parse_records(raw, action_of=None):
    """把 FSCTL_READ_USN_JOURNAL 的返回缓冲切成 (frn, pfrn, name, action)。

    第一行是 next_usn（8 字节），之后是一串变长 USN_RECORD：
        RecordLength u32 | Major u16 | Minor u16 | FRN u64 | ParentFRN u64 |
        Usn i64 | TimeStamp i64 | Reason u32 | SourceInfo u32 | SecurityId u32 |
        FileAttributes u32 | NameLength u16 | NameOffset u16 | Name[...]
    单独抽出来是为了能脱离卷句柄做单测（见 tests/test_530_usn.py）。"""
    act = action_of or Journal._action
    if len(raw) < 8:
        return None, []
    next_usn = struct.unpack_from('<q', raw, 0)[0]
    out = []
    off = 8
    while off + 60 <= len(raw):
        rec_len = struct.unpack_from('<I', raw, off)[0]
        if rec_len < 60 or off + rec_len > len(raw):
            break
        (major, _minor, frn, pfrn, _usn, _ts, reason, _src, _sec, _attr,
         name_len, name_off) = struct.unpack_from('<HHQQqqIIIIHH', raw, off + 4)
        if major in (2, 3) and name_len and name_off:
            name = raw[off + name_off: off + name_off + name_len].decode(
                'utf-16-le', 'replace')
            action = act(reason)
            if action and name:
                out.append((frn, pfrn, name, action))
        off += rec_len
    return int(next_usn), out


class Journal:
    """一个卷的 USN Journal。读不动就让调用方退回目录监听，别硬撑。"""

    def __init__(self, letter):
        self.letter = letter
        self.handle = None
        self.jid = 0
        self.first = 0
        self.next = 0
        self.err = ''
        self._dircache = {}

    # ── 打开 / 查询 ────────────────────────────────────────────────────
    def open(self):
        h = _k32.CreateFileW('\\\\.\\' + self.letter, GENERIC_READ, FILE_SHARE_ALL,
                             None, OPEN_EXISTING, 0, None)
        if not h or h == _INVALID:
            self.err = 'open_failed'
            return False
        self.handle = h
        return self.query()

    def query(self):
        data = _JournalData()
        got = wt.DWORD(0)
        ok = _k32.DeviceIoControl(self.handle, FSCTL_QUERY_USN_JOURNAL, None, 0,
                                  ctypes.byref(data), ctypes.sizeof(data),
                                  ctypes.byref(got), None)
        if not ok:
            self.err = 'no_journal'
            return False
        self.jid = int(data.UsnJournalID)
        self.first = int(data.FirstUsn)
        self.next = int(data.NextUsn)
        return True

    def close(self):
        _close(self.handle)
        self.handle = None

    # ── 读增量 ────────────────────────────────────────────────────────
    def read(self, start_usn, budget=256 * 1024):
        """从 start_usn 读到当前（BytesToWaitFor=0，立刻返回）。

        返回 (next_usn, [(path, action)])；日志回绕或 JournalID 变了返回 (None, [])，
        调用方据此把游标重置到 NextUsn 并安排一次全量重扫。"""
        if not self.handle:
            return None, []
        rd = _ReadData(StartUsn=ctypes.c_longlong(int(start_usn)),
                       ReasonMask=WANTED,
                       ReturnOnlyOnClose=0,
                       Timeout=0,
                       BytesToWaitFor=0,
                       UsnJournalID=ctypes.c_ulonglong(int(self.jid)))
        buf = ctypes.create_string_buffer(budget)
        got = wt.DWORD(0)
        ok = _k32.DeviceIoControl(self.handle, FSCTL_READ_USN_JOURNAL,
                                  ctypes.byref(rd), ctypes.sizeof(rd),
                                  buf, budget, ctypes.byref(got), None)
        if not ok:
            # ERROR_JOURNAL_ENTRY_DELETED(1181) / ERROR_INVALID_PARAMETER(87) 等
            self.err = 'read_failed:%d' % ctypes.get_last_error()
            return None, []
        raw = buf.raw[:got.value]
        next_usn, recs = parse_records(raw)
        if next_usn is None:
            return self.next, []
        return next_usn, recs

    @staticmethod
    def _action(reason):
        if reason & (R_FILE_DELETE | R_RENAME_OLD_NAME):
            return 2 if reason & R_FILE_DELETE else 4
        if reason & (R_RENAME_NEW_NAME | R_FILE_CREATE):
            return 1
        if reason & (R_DATA_OVERWRITE | R_DATA_EXTEND | R_DATA_TRUNCATION
                     | R_BASIC_INFO_CHANGE | R_HARD_LINK_CHANGE):
            return 3
        return None

    # ── FRN → 路径 ───────────────────────────────────────────────────
    def _by_id(self, frn, want_dir=False):
        desc = _FileIdDesc()
        desc.dwSize = ctypes.sizeof(_FileIdDesc)
        desc.Type = 0                      # FileIdType
        desc.Id.FileId = ctypes.c_longlong(int(frn))
        flags = FILE_FLAG_BACKUP_SEMANTICS if want_dir else 0
        flags |= 0x00200000                # FILE_FLAG_OPEN_REPARSE_POINT，别跟软链跑
        h = _k32.OpenFileById(self.handle, ctypes.byref(desc), FILE_READ_ATTRIBUTES,
                              FILE_SHARE_ALL, None, flags)
        if not h or h == _INVALID:
            return None
        try:
            buf = ctypes.create_unicode_buffer(1024)
            n = _k32.GetFinalPathNameByHandleW(h, buf, 1024, 0)
            if not n:
                return None
            p = buf.value
            # \\?\C:\a\b  →  C:\a\b（\\?\UNC\ 保持原样交给后面判网盘）
            if p.startswith('\\\\?\\UNC\\'):
                p = '\\\\' + p[8:]
            elif p.startswith('\\\\?\\'):
                p = p[4:]
            return p
        finally:
            _close(h)

    def path_of(self, frn, pfrn, name, action):
        """给一条记录解出完整路径。

        删除/改名旧名时文件本身已经打不开，只能解父目录再拼名字 —— 这也是
        Everything 的做法（它连父目录都在内存表里，我们靠 OpenFileById 现查，
        所以父目录路径加了一层小缓存）。"""
        key = int(pfrn)
        parent = self._dircache.get(key)
        if parent is None:
            parent = self._by_id(pfrn, want_dir=True)
            if parent:
                if len(self._dircache) > 4096:
                    self._dircache.clear()
                self._dircache[key] = parent
        if not parent:
            return None
        return os.path.join(parent, name)


def stream(letter, start_usn, jid, stop=None, poll=1.0, on_batch=None, on_reset=None):
    """独立线程用的简单循环：每秒读一次日志，交给 on_batch(list[(path, action)])。

    拿不到路径的记录丢掉（不改索引）；日志丢了/换了 journal 就 on_reset()。"""
    import time
    j = Journal(letter)
    if not j.open():
        return False
    if jid and (int(jid) != j.jid):
        # 卷被 reformat / journal 重建过，旧游标没意义
        if on_reset:
            on_reset('journal_changed', j.next)
        start_usn = j.next
    cur = int(start_usn or j.next)
    try:
        while not (stop and stop.is_set()):
            nxt, recs = j.read(cur)
            if nxt is None:
                if on_reset:
                    on_reset(j.err or 'read_failed', j.next)
                try:
                    if not j.query():
                        return False
                    cur = j.next
                except Exception:
                    return False
                time.sleep(poll * 5)
                continue
            if nxt < cur:              # 回绕：游标比 FirstUsn 还旧
                if on_reset:
                    on_reset('journal_wrapped', j.next)
                cur = j.next
                continue
            cur = nxt
            if recs:
                batch = []
                for frn, pfrn, name, action in recs:
                    p = j.path_of(frn, pfrn, name, action)
                    if p:
                        batch.append((p, action))
                if batch and on_batch:
                    on_batch(batch)
            else:
                time.sleep(poll)
    finally:
        j.close()
    return True
