# -*- coding: utf-8 -*-
"""第 346 项：把译文「读出来」——本机 SAPI5 合成，离线、不出网、不花钱。

设计取舍：
- **不用在线 TTS**：翻译本身已经要联网了，再让语音走网络（Edge TTS 之类）意味着
  没网就听不了、还要多等一次 RTT；本机 SAPI 立刻出声，隐私上也不外发文本。
- **不常驻进程**：一次性 COM 调用，返回 wav 字节，不做后台队列 —— 用户对多一个
  常驻进程是零容忍（第 342/343 项的教训）。
- 音色按语言挑：中文/英文/日文…能对上就用对上的；对不上退回系统默认音色
  （口音别扭也胜过点了没声），并在返回里带 voice 名，方便排查。
- 文本截断：一条 400 字的中文 ≈ 90 秒音频，再长就不像「听一下怎么读」了。
"""
import os
import sys
import tempfile
import threading

MAX_CHARS = 400          # 超出截断（含省略号），避免一条音频过长
_CACHE = {}
_CACHE_MAX = 12
_LOCK = threading.Lock()

# mac 上同语言常有好几个音色，挑顺耳的；都缺就退回 locale 前缀匹配
_MAC_PREF = {
    'zh': ('Tingting', 'Meijia', 'Sinji', 'Li-mu'),
    'en': ('Samantha', 'Alex', 'Daniel', 'Karen', 'Moira'),
    'ja': ('Kyoko', 'Otoya'),
    'ko': ('Yuna',),
    'fr': ('Thomas', 'Amelie'),
    'de': ('Anna', 'Helena'),
    'es': ('Monica', 'Paulina', 'Jorge'),
    'it': ('Alice', 'Luca'),
    'ru': ('Milena', 'Yuri'),
    'pt': ('Joana', 'Luciana'),
}
# `say -v ?` 里这几个是搞怪音色，正常朗读不要用
_MAC_JUNK = {
    'Bad News', 'Good News', 'Bells', 'Boing', 'Bubbles', 'Cellos', 'Jester',
    'Organ', 'Superstar', 'Trinoids', 'Whisper', 'Wobble', 'Zarvox', 'Bahh',
    'Albert', 'Fred', 'Junior', 'Kathy', 'Ralph',
}
_MAC_VOICES = None

# SAPI 语音 Language 属性是 LCID：高 10 位主语言 id（0x04=中文 0x09=英 0x11=日 …）
_LCID_PRIM = {
    'zh': 0x04, 'en': 0x09, 'ja': 0x11, 'ko': 0x12, 'fr': 0x0C, 'de': 0x07,
    'es': 0x0A, 'ru': 0x19, 'pt': 0x16, 'it': 0x10, 'ar': 0x01, 'th': 0x1E,
    'vi': 0x2A, 'hi': 0x39,
}


def _prim(lang):
    """'zh-CN' / 'en' / '' → 主语言 id；认不出返回 None（= 用默认音色）。"""
    code = (lang or '').strip().lower().replace('_', '-')
    if not code or code == 'auto':
        return None
    head = code.split('-')[0]
    return _LCID_PRIM.get(head)


def _pick_voice(sp, prim):
    """在系统已装语音里挑一个主语言对得上的；挑不到返回 None（调用方用默认）。"""
    try:
        voices = sp.GetVoices()
    except Exception:
        return None
    if prim is None:
        return None
    for i in range(voices.Count):
        try:
            v = voices.Item(i)
            raw = str(v.GetAttribute('Language') or '')
            lcid = int(raw, 16) if raw.lower().startswith('0x') else int(raw or '0')
            if (lcid >> 10) == prim:
                return v
        except Exception:
            continue
    return None


def _synth(text, lang):
    """合成一次，返回 (wav_bytes, voice_desc)；失败抛异常。"""
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    tmp = None
    try:
        sp = win32com.client.Dispatch('SAPI.SpVoice')
        voice = _pick_voice(sp, _prim(lang))
        if voice is not None:
            sp.Voice = voice
        desc = ''
        try:
            desc = str(sp.Voice.GetDescription() or '')
        except Exception:
            desc = ''
        fd, tmp = tempfile.mkstemp(suffix='.wav', prefix='memex-tts-')
        os.close(fd)
        fs = win32com.client.Dispatch('SAPI.SpFileStream')
        fs.Open(tmp, 3)            # 3 = SSFMCreateForWrite
        sp.AudioOutputStream = fs
        sp.Speak(text)
        fs.Close()
        with open(tmp, 'rb') as f:
            data = f.read()
        return data, desc
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass


def _mac_voice_list():
    """解析 `say -v ?`，返回 [(name, locale)]；只在第一次调用时跑。

    `say` 把列表打在 stderr 上，行形如 `Tingting            zh_CN    # 说明`。
    """
    global _MAC_VOICES
    if _MAC_VOICES is not None:
        return _MAC_VOICES
    out = []
    try:
        import subprocess
        r = subprocess.run(['/usr/bin/say', '-v', '?'], timeout=10,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        txt = (r.stdout or b'').decode('utf-8', 'replace')
        for line in txt.splitlines():
            if '#' not in line:
                continue
            head = line.split('#', 1)[0].strip()
            parts = head.rsplit(None, 1)     # 名字里可能有空格，locale 取最后一段
            if len(parts) != 2:
                continue
            name, loc = parts[0].strip(), parts[1].strip()
            if len(loc) == 5 and loc[2] == '_' and loc[:2].isalpha():
                out.append((name, loc))
    except Exception:
        out = []
    _MAC_VOICES = out
    return out


def _mac_pick_voice(lang):
    """按语言挑 mac 音色名；挑不到返回 ''（= 交给系统默认）。"""
    head = (lang or '').strip().lower().replace('_', '-').split('-')[0]
    voices = _mac_voice_list()
    if not voices:
        return ''
    by_name = {n: loc for n, loc in voices}
    for want in _MAC_PREF.get(head, ()):
        for name, loc in voices:
            if name == want or name.startswith(want + ' ('):
                return name
    if head:
        for name, loc in voices:
            if loc.lower()[:2] == head and name not in _MAC_JUNK:
                return name
    for name, loc in voices:
        if loc.lower().startswith('en') and name not in _MAC_JUNK:
            return name
    return ''


def _synth_mac(text, lang):
    """macOS：系统 `say` 合成到 wav 文件，返回 (bytes, voice_desc)。

    不用 SAPI（mac 上根本没有），也不联网；文本走 stdin，避免内容以 `-` 开头被当成参数。
    """
    import subprocess
    fd, tmp = tempfile.mkstemp(suffix='.wav', prefix='memex-tts-')
    os.close(fd)
    try:
        voice = _mac_pick_voice(lang)
        cmd = ['/usr/bin/say', '-o', tmp,
               '--file-format=WAVE', '--data-format=LEI16@22050', '-f', '-']
        if voice:
            cmd[1:1] = ['-v', voice]
        r = subprocess.run(cmd, input=(text or '').encode('utf-8'),
                           timeout=90, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0:
            msg = (r.stderr or b'').decode('utf-8', 'replace').strip()
            raise RuntimeError('系统朗读失败：%s' % (msg or ('rc=%s' % r.returncode)))
        with open(tmp, 'rb') as f:
            data = f.read()
        return data, (voice or 'system')
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def wav_bytes(text, lang=''):
    """给一段文字，返回 (wav 字节, 音色描述)。失败时抛异常，端点自己转成 JSON 错误。

    结果按 (文本, 语言) 缓存：同一批翻译里两条结果如果文字一样（很常见），
    不会再合成第二遍。
    """
    s = (text or '').strip()
    if not s:
        raise ValueError('empty text')
    if len(s) > MAX_CHARS:
        s = s[:MAX_CHARS].rstrip() + '…'
    key = (s, (lang or '').lower())
    with _LOCK:
        hit = _CACHE.get(key)
    if hit:
        return hit
    if sys.platform == 'darwin':
        data, desc = _synth_mac(s, lang)
    else:
        data, desc = _synth(s, lang)
    if not data or not data.startswith(b'RIFF'):
        raise RuntimeError('synthesized audio is not a wav')
    with _LOCK:
        if len(_CACHE) >= _CACHE_MAX:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = (data, desc)
    return data, desc
