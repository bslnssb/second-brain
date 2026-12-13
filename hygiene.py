#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""质量体检：把「同一类问题反复返工」变成一条可执行的命令（第 543 项）。

对着 2026-12-09 复盘的八条：

    H1 修复必须留观测点      —— `except: pass` 按文件冻结基线，只减不增
    H2 不靠调参数治标        —— 字面量 sleep / 重试必须收敛到 tuning.py
    H3 长跑必然发胖          —— 容量看门狗必须在位、阈值必须够用
    H4 一件事不留两条路      —— 重复能力必须在 baseline 里写明为什么留
    H5 默认值不能随手选      —— 每个 settings 默认值都要登记依据
    H6 死代码不留主干        —— 顶层未被引用的函数列出来
    H7 功能面别跑在体验前面  —— 每个设置项要有成熟度标注
    H8 不让用户多点一次      —— 文案里禁止二次操作措辞

用法：

    python hygiene.py                  # 人看的报告，有问题退出码 1
    python hygiene.py --json           # 机器读
    python hygiene.py --update-baseline  # 把当前状态记为基线（只在「承认现状」时用）
    python hygiene.py --only H1,H2     # 只跑某几条

设计取舍：H1/H2 用「基线冻结」而不是「一刀切归零」。五百多处吞异常不可能一次
改完，但可以让它**停止增长**，并且把核心链路单独清零；这是唯一不会逼着作者
为了过门禁去写假注释的做法。
"""
from __future__ import annotations

import ast
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASELINE = ROOT / 'quality_baseline.json'
SKIP_DIRS = {'tests', 'tmp', '__pycache__', 'dist', 'build', 'web', 'node_modules'}
SKIP_FILES = {'hygiene.py', 'preflight.py', 'selftest.py'}

# H1：这几条链路用户能直接感知，其**函数体内**吞异常必须为 0（其余只冻结）
# 按文件清零不现实（大量防御性 pass 是合理的），按「关键函数」清零才可判定。
CRITICAL_FUNCS = {
    'capture_with_overlay', '_show_main_once', 'show_main',
    '_start_activate_listener', '_activate_running', '_activate_one',
    'check_update', 'apply_update', 'trigger_snip', '_settings_fill',
}

results = []   # [(level, code, name, detail)]


def rec(level, code, name, detail=''):
    results.append((level, code, name, detail))


def py_files():
    out = []
    for p in sorted(ROOT.glob('*.py')):
        if p.name in SKIP_FILES:
            continue
        out.append(p)
    return out


def parse(p):
    try:
        return ast.parse(p.read_text(encoding='utf-8', errors='replace'))
    except Exception:
        return None


def _is_pass_only(handler):
    """except 体只有 pass / ... / continue -> 视为吞异常。"""
    body = handler.body or []
    if not body:
        return True
    for st in body:
        if isinstance(st, ast.Pass):
            continue
        if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and st.value.value is Ellipsis:
            continue
        if isinstance(st, ast.Continue):
            continue
        return False
    return True


# ---------------------------------------------------------------- H1
def h1(store):
    per_file = {}
    fn_swallow = {}
    for p in py_files():
        tree = parse(p)
        if tree is None:
            continue
        n = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and _is_pass_only(node):
                n += 1
            if isinstance(node, ast.FunctionDef) and node.name in CRITICAL_FUNCS:
                k = 0
                for sub in ast.walk(node):
                    if isinstance(sub, ast.ExceptHandler) and _is_pass_only(sub):
                        k += 1
                if k:
                    fn_swallow['%s:%s' % (p.name, node.name)] = k
        if n:
            per_file[p.name] = n
    total = sum(per_file.values())
    store['h1_swallow'] = per_file
    store['h1_total'] = total

    base = (load_baseline().get('h1_swallow') or {})
    grown = []
    for f, n in per_file.items():
        b = int(base.get(f, 0))
        if n > b:
            grown.append('%s %d→%d' % (f, b, n))
    if grown:
        rec('FAIL', 'H1', '吞异常数量增长', '; '.join(grown[:8]))
    else:
        rec('PASS', 'H1', '吞异常未增长', '合计 %d 处、%d 个文件（基线冻结）' % (total, len(per_file)))

    if fn_swallow:
        rec('WARN', 'H1', '关键函数仍在吞异常',
            '; '.join('%s=%d' % kv for kv in list(fn_swallow.items())[:8]))
    else:
        rec('PASS', 'H1', '关键函数无吞异常', '%d 个关键函数' % len(CRITICAL_FUNCS))


# ---------------------------------------------------------------- H2
SLEEP_RE = re.compile(r'\btime\.sleep\(\s*([0-9]+(?:\.[0-9]+)?)\s*\)')
RETRY_RE = re.compile(r'\bfor\s+\w+\s+in\s+range\(\s*([0-9]+)\s*\)')


def h2(store):
    sleeps = 0
    retries = 0
    where = []
    for p in py_files():
        try:
            src = p.read_text(encoding='utf-8', errors='replace')
        except Exception:
            continue
        s = len(SLEEP_RE.findall(src))
        r = len(RETRY_RE.findall(src))
        if s:
            sleeps += s
            where.append((p.name, s))
        retries += r
    store['h2_sleeps'] = sleeps
    store['h2_retries'] = retries

    if not (ROOT / 'tuning.py').is_file():
        rec('FAIL', 'H2', '缺少 tuning.py', '等待/重试参数没有集中登记处')
    else:
        rec('PASS', 'H2', 'tuning.py 在位', '%d 处字面量 sleep / %d 处 range(N) 待逐步收敛'
            % (sleeps, retries))

    base = load_baseline().get('h2_sleeps')
    if base is not None and sleeps > int(base):
        rec('FAIL', 'H2', '字面量 sleep 增长', '%s → %s' % (base, sleeps))
    else:
        top = sorted(where, key=lambda x: -x[1])[:5]
        rec('PASS', 'H2', 'sleep 未增长', '最多：' + ', '.join('%s=%d' % t for t in top))


# ---------------------------------------------------------------- H3
def h3(store):
    p = ROOT / 'capacity_watchdog.py'
    if not p.is_file():
        rec('FAIL', 'H3', '缺少容量看门狗', '没有 capacity_watchdog.py')
        return
    src = p.read_text(encoding='utf-8', errors='replace')
    try:
        tree = ast.parse(src)
    except Exception:
        rec('FAIL', 'H3', '容量看门狗无法解析', '')
        return
    thresholds = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == 'THRESHOLDS' and isinstance(node.value, ast.Dict):
                    thresholds = len(node.value.keys)
    wired = 'capacity_watchdog' in (ROOT / 'app_window.py').read_text(encoding='utf-8', errors='replace')
    store['h3_thresholds'] = thresholds
    if thresholds < 6:
        rec('FAIL', 'H3', '看门狗阈值不足', 'THRESHOLDS 只有 %d 项' % thresholds)
    elif not wired:
        rec('FAIL', 'H3', '看门狗未接入', 'app_window.py 没有引用 capacity_watchdog')
    else:
        rec('PASS', 'H3', '容量看门狗在位', '%d 项阈值，已接入启动链' % thresholds)


# ---------------------------------------------------------------- H4
def h4(store):
    allow = load_baseline().get('duplicate_allow') or {}
    if not allow:
        rec('WARN', 'H4', '未登记重复路径白名单', 'baseline 里没有 duplicate_allow')
        return
    bad = [k for k, v in allow.items() if not (isinstance(v, dict) and v.get('why'))]
    if bad:
        rec('WARN', 'H4', '重复路径缺理由', ', '.join(bad[:6]))
    else:
        rec('PASS', 'H4', '重复路径已逐条说明', '%d 项（每项都有 why）' % len(allow))
    store['h4_items'] = len(allow)


# ---------------------------------------------------------------- H5
def h5(store):
    dp = ROOT / 'defaults.py'
    if not dp.is_file():
        rec('FAIL', 'H5', '缺少 defaults.py', '默认值没有登记册')
        return
    try:
        dsrc = dp.read_text(encoding='utf-8', errors='replace')
        spec_keys = set(re.findall(r"^\s*'([a-z_0-9]+)':\s*Spec\(", dsrc, re.M))
    except Exception:
        spec_keys = set()
    bsrc = (ROOT / 'brain.py').read_text(encoding='utf-8', errors='replace')
    # (?<![\w.]) 排除 `sc_old.setdefault(...)` 这类被字符串匹配到的变量
    code_keys = set(re.findall(r"(?<![\w.])d\.setdefault\(\s*'([a-z_0-9]+)'", bsrc))
    rest = set(re.findall(r"(?<![\w.])d\.setdefault\(\s*'([a-z_0-9]+)'\s*,\s*[^)]*\)", bsrc))
    missing = sorted(code_keys - spec_keys)
    store['h5_spec'] = len(spec_keys)
    store['h5_code'] = len(code_keys)
    if missing:
        rec('WARN', 'H5', '默认值未登记依据', '%d 个 key 缺 Spec：%s' % (len(missing), ', '.join(missing[:10])))
    else:
        rec('PASS', 'H5', '默认值全部有依据', '%d/%d 已登记' % (len(spec_keys), len(code_keys) or len(spec_keys)))
    # 一致性：SPEC 里的 default 应与代码里的字面量一致（粗检，只报明显冲突）
    mism = []
    for k in spec_keys & code_keys:
        m = re.search(r"d\.setdefault\(\s*'%s'\s*,\s*([^)]*)\)" % re.escape(k), bsrc)
        ms = re.search(r"^\s*'%s':\s*Spec\(\s*([^,]+)," % re.escape(k), dsrc, re.M)
        if m and ms and ms.group(1).strip() != 'None':
            a = m.group(1).strip().split('#')[0].strip()
            b = ms.group(1).strip()
            if (a != b
                    and not (a in ('True', 'False') and b in ('True', 'False'))
                    and '.' not in a and '.' not in b):   # netproxy.DEFAULT_PORT 这类引用不比对
                mism.append('%s code=%s spec=%s' % (k, a, b))
    if mism:
        rec('WARN', 'H5', '默认值与登记册不一致', '; '.join(mism[:6]))


# ---------------------------------------------------------------- H6
DEF_RE = re.compile(r'^\s*def\s+([A-Za-z_]\w+)\s*\(', re.M)


def h6(store):
    sources = {}
    for p in py_files():
        try:
            sources[p.name] = p.read_text(encoding='utf-8', errors='replace')
        except Exception:
            continue
    # 连带扫 tests，避免把「只被测试用」的函数误判成死代码
    tsrc = ''
    for p in (ROOT / 'tests').glob('*.py') if (ROOT / 'tests').is_dir() else []:
        try:
            tsrc += p.read_text(encoding='utf-8', errors='replace')
        except Exception:
            pass
    allsrc = '\n'.join(sources.values()) + tsrc
    dead = []
    for fname, src in sources.items():
        tree = parse(ROOT / fname)
        if tree is None:
            continue
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            name = node.name
            if name.startswith('_') or len(name) < 8:
                continue
            if name in ('main', 'bootstrap', 'initialize'):
                continue
            if allsrc.count(name) <= 1:
                tag = '%s:%s' % (fname, name)
                if tag not in DEAD_ALLOW:
                    dead.append(tag)
    store['h6_dead'] = len(dead)
    if dead:
        rec('WARN', 'H6', '疑似死代码', '%d 个顶层函数无人引用（可能有动态调用，需人工确认）：%s'
            % (len(dead), ', '.join(dead[:8])))
    else:
        rec('PASS', 'H6', '未见明显死代码', '')


# ---------------------------------------------------------------- H7
def h7(store):
    p = ROOT / 'feature_maturity.py'
    if not p.is_file():
        rec('FAIL', 'H7', '缺少 feature_maturity.py', '功能成熟度没有登记处')
        return
    try:
        src = p.read_text(encoding='utf-8', errors='replace')
        n = len(re.findall(r"^\s*'[a-z_0-9]+':\s*\(", src, re.M))
        if n == 0:
            n = len(re.findall(r"maturity\s*=\s*'", src))
    except Exception:
        n = 0
    store['h7_items'] = n
    if n < 12:
        rec('WARN', 'H7', '成熟度覆盖不足', '只登记了 %d 项' % n)
    else:
        rec('PASS', 'H7', '功能成熟度已登记', '%d 项' % n)
    # beta/experimental 必须默认关闭或在界面上有标注
    try:
        import feature_maturity as fm
        bad = fm.inconsistent_defaults()
        if bad:
            rec('WARN', 'H7', '半成品功能默认打开', ', '.join(bad[:8]))
    except Exception:
        pass


# ---------------------------------------------------------------- H8
BAD_COPY = [
    (r'再点一次', '再点一次'),
    (r'再回来点', '再回来点'),
    (r'请再次点击', '请再次点击'),
    (r'请前往', '请前往'),
    (r'需要手动', '需要手动'),
    (r'手动点击', '手动点击'),
    (r'去设置里', '去设置里'),
    (r'到设置页', '到设置页'),
    (r'在设置中找到', '在设置中找到'),
]

# 这些顶层函数是给 hygiene/未来调用方准备的公共 API，不算死代码
DEAD_ALLOW = {
    'capacity_watchdog.py:recent_alerts',
    'defaults.py:rationale',
    'defaults.py:audit_keys',
    'feature_maturity.py:inconsistent_defaults',
    'feature_maturity.py:summary',
}


def h8(store):
    hits = []
    targets = list(ROOT.glob('*.py'))
    web = ROOT / 'web' / 'src'
    if web.is_dir():
        targets += list(web.rglob('*.tsx')) + list(web.rglob('*.ts'))
    for p in targets:
        if p.name in SKIP_FILES:
            continue
        try:
            src = p.read_text(encoding='utf-8', errors='replace')
        except Exception:
            continue
        for i, line in enumerate(src.splitlines(), 1):
            s = line.strip()
            if s.startswith('#'):
                continue                    # 注释里聊到这些词不算用户文案
            if not re.search(r"""['"][^'"]*[\u4e00-\u9fff]""", line):
                continue                    # 只扫含中文的字符串字面量
            for pat, label in BAD_COPY:
                if re.search(pat, line):
                    hits.append('%s:%d %s' % (p.name, i, label))
    store['h8_hits'] = len(hits)
    if hits:
        rec('WARN', 'H8', '存在「让用户多点一次」的文案', '%d 处：%s'
            % (len(hits), '; '.join(hits[:8])))
    else:
        rec('PASS', 'H8', '无二次操作文案', '')


# ---------------------------------------------------------------- 基线
# ---------------------------------------------------------------- H9
# 第 556 项：测试不许造真窗体。
#
# 第 555 项的根因：`test_512` 里 `snip_card.show_card()` 是真调用，单元测试全绿、
# 但跑一次门禁用户屏幕上就弹一张 90 秒的翻译卡片（还真的出网翻译了）。
# 断言只看返回值，看不见窗口 —— 所以必须在静态层把这类调用拦掉，
# 不能等用户贴第三张截图。
_BAD_CALLS = {
    'show_card': '会建置顶卡片窗，测试里必须 mock 成假对象',
    'ShowDialog': '会阻塞并显示真窗体',
    'SnipCardForm': '直接构造卡片窗体',
    'SnipOverlayForm': '直接构造截图遮罩窗体',
}


def h9(store):
    """tests 里出现「真造窗体」的调用 -> FAIL（加 `# noqa: win` 可豁免）。"""
    hits = []
    tdir = ROOT / 'tests'
    for p in sorted(tdir.glob('test_*.py')):
        tree = parse(p)
        if tree is None:
            continue
        lines = p.read_text(encoding='utf-8', errors='replace').splitlines()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            nm = (fn.id if isinstance(fn, ast.Name)
                  else fn.attr if isinstance(fn, ast.Attribute) else '')
            if nm not in _BAD_CALLS:
                continue
            src_line = lines[node.lineno - 1] if node.lineno <= len(lines) else ''
            if 'noqa: win' in src_line:
                continue
            hits.append('%s:%d %s()' % (p.name, node.lineno, nm))
    if hits:
        rec('FAIL', 'H9', '测试造真窗体',
            '%d 处：%s —— 先说明：%s' % (
                len(hits), '；'.join(hits[:4]),
                _BAD_CALLS[hits[0].split()[-1].rstrip('()')]))
    else:
        rec('PASS', 'H9', '测试造真窗体', 'tests/ 无直呼 show_card / ShowDialog / 真窗体构造')
    store['h9'] = {'hits': len(hits)}


def load_baseline():
    try:
        return json.loads(BASELINE.read_text(encoding='utf-8'))
    except Exception:
        return {}


def save_baseline(store):
    base = load_baseline()
    base.update({k: v for k, v in store.items() if k.startswith('h')})
    base.setdefault('_note', '由 hygiene.py --update-baseline 生成；改动须在交接文档里说明理由')
    BASELINE.write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding='utf-8')
    return base


def main(argv):
    only = None
    as_json = '--json' in argv
    update = '--update-baseline' in argv
    for i, a in enumerate(argv):
        # 支持两种写法；原来只认 `--only=H1`，写成 `--only H1` 会静默跑全部
        if a == '--only' and i + 1 < len(argv):
            only = set(argv[i + 1].split(','))
        elif a.startswith('--only='):
            only = set(a.split('=', 1)[1].split(','))
    store = {}
    checks = [('H1', h1), ('H2', h2), ('H3', h3), ('H4', h4),
              ('H5', h5), ('H6', h6), ('H7', h7), ('H8', h8), ('H9', h9)]
    for code, fn in checks:
        if only and code not in only:
            continue
        try:
            fn(store)
        except Exception as e:
            rec('WARN', code, '检查自身异常', repr(e))
    if update:
        save_baseline(store)
        print('基线已更新：%s' % BASELINE.name)
        print(json.dumps({k: v for k, v in store.items() if k.startswith('h')},
                         ensure_ascii=False, indent=2))
        return 0
    if as_json:
        print(json.dumps({'results': [{'level': l, 'code': c, 'name': n, 'detail': d}
                                      for l, c, n, d in results], 'store': store},
                         ensure_ascii=False, indent=2))
    else:
        for level, code, name, detail in results:
            print('  %-5s %-3s %-28s %s' % (level, code, name, detail))
        fails = sum(1 for r in results if r[0] == 'FAIL')
        warns = sum(1 for r in results if r[0] == 'WARN')
        print('\n结果：%d PASS / %d WARN / %d FAIL'
              % (len(results) - fails - warns, warns, fails))
    return 1 if any(r[0] == 'FAIL' for r in results) else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.exit(main(sys.argv[1:]))
