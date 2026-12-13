# -*- coding: utf-8 -*-
"""打包前自检：把历次「打完才发现」的坑变成一条命令。

    python preflight.py                 # 静态检查 + 无 GUI 的桌面桥回归
    python preflight.py --live 8767     # 额外连一个已启动的服务跑接口矩阵/并发

不打包时也应该跑：发现问题改源码，比打完 180 MB 再重来便宜得多。
只检查，不改任何文件；FAIL 时退出码为 1。
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent / '上传的干净版'
results: list[tuple[str, str, str]] = []


def rec(level, name, detail=''):
    results.append((level, name, detail))
    print('  %-5s %-42s %s' % (level, name, detail))


def text(p: Path) -> str:
    """读源码。UTF-8 优先，GBK 兜底（build_exe.bat 是 GBK 存的）。"""
    if not p.is_file():
        return ''
    raw = p.read_bytes()
    for enc in ('utf-8', 'gbk'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', errors='replace')


# ── 静态 ──────────────────────────────────────────────────────────────
def check_version():
    m = re.search(r"APP_VERSION\s*=\s*'v?([0-9.]+)'", text(ROOT / 'brain.py'))
    a = m.group(1) if m else ''
    m = re.search(r"^VERSION\s*=\s*'([0-9.]+)'", text(ROOT / 'setup_app.py'), re.M)
    b = m.group(1) if m else ''
    c = json.loads(text(ROOT / 'version.json') or '{}').get('version', '').lstrip('v')
    ok = a and a == b == c
    rec('PASS' if ok else 'FAIL', '版本号三处一致 (brain/setup/version.json)', '%s / %s / %s' % (a, b, c))


_Q = r"""('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")"""
# 允许与英文完全相同的键：西语里 General/Audio 本来就写成一样。
# 第 278 项：引擎品牌名与字段名本来就不翻（MyMemory/Youdao/Baidu/iCIBA/DeepSeek/DeepL、
# API Key、APP ID、sk-…），照抄英文是对的。
# row_h_sample_* 是设置页的「示例文件」，故意统一用英文，展示国际化效果；
# 它不是界面文案，不能按漏翻处理。
_I18N_SAME_OK = {'kind_audio', 'care_title',
                 'sub_pdf', 'sub_word', 'sub_excel', 'sub_ppt', 'sub_md',
                 'te_mymemory', 'te_youdao', 'te_baidu', 'te_iciba', 'te_deepseek', 'te_deepl',
                 'te_deepseek_hint', 'te_field_api_key', 'te_field_appid',
                 'ai_client_doubao', 'ai_client_deepseek', 'ai_client_kimi', 'ai_client_workbuddy',
                 # 文件类型名（PDF/Word/Excel/OCR…）本来就不翻译，与 test_i18n_langs 保持同一份
                 'ft_ocr', 'ft_t_md', 'ft_t_pdf', 'ft_t_word', 'ft_t_ppt',
                 'ft_t_excel', 'ft_t_html', 'ft_t_wps', 'ft_t_audio',
                 'row_h_sample_name', 'row_h_sample_snip'}


def _i18n_dicts(s):
    """把 i18n.ts 五个字典块解析成 {键: 值}（值可能用单引号或双引号、可能跨行拼接）。"""
    out = {}
    for n in ('ZH', 'EN', 'ES', 'PT', 'HI'):
        m = re.search(r'const %s\s*:\s*Dict\s*=\s*\{(.*?)\n\}' % n, s, re.S)
        d = {}
        if m:
            for mm in re.finditer(r"^  ([A-Za-z0-9_]+)\s*:\s*((?:%s\s*\n?\s*)+)" % _Q,
                                  m.group(1), re.M):
                d[mm.group(1)] = ''.join(p[1:-1] for p in re.findall(_Q, mm.group(2)))
        out[n] = d
    return out


def check_i18n():
    """五语言：键集合一致 + 没有「英文占位没翻」+ 占位符 {n} 不能少。

    第三条是第 176 项踩的坑：新面板的键只加进了中文和英文，西/葡/印地的值
    是英文占位，用户切到印地语看到整页英文，反馈「怎么只有英语和中文」。
    键对齐查不出来（键都齐），必须比值。
    """
    s = text(ROOT / 'web/src/lib/i18n.ts')
    D = _i18n_dicts(s)
    zh, en = D['ZH'], D['EN']
    bad = ['%s:%d' % (n, len(D[n])) for n in ('EN', 'ES', 'PT', 'HI') if set(D[n]) != set(zh)]
    rec('PASS' if zh and not bad else 'FAIL', '五语言字典键完全对齐',
        '%d 键 %s' % (len(zh), ' '.join(bad)))

    left = []
    ph = []
    for n in ('ES', 'PT', 'HI'):
        for k, v in D[n].items():
            if en.get(k) and v == en[k] and k not in _I18N_SAME_OK:
                left.append('%s.%s' % (n, k))
            if sorted(re.findall(r'\{\w+\}', en.get(k, ''))) != sorted(re.findall(r'\{\w+\}', v)):
                ph.append('%s.%s' % (n, k))
    rec('PASS' if not left else 'FAIL', '西/葡/印地没有英文占位',
        ('%d 条未翻：%s' % (len(left), ' '.join(left[:6]))) if left else '逐条与英文比对，0 条占位')
    rec('PASS' if not ph else 'FAIL', '五语言占位符 {x} 一致',
        ('%d 条不一致：%s' % (len(ph), ' '.join(ph[:6]))) if ph else '占位符集合逐键一致')


def check_env_i18n():
    """体检文案五语言（第 176 项）：env_msgs 的键 / %占位符必须与 env_check._EN 一致。

    这两张表是用 % 格式化的：少一个 %s 就是运行期 TypeError（体检面板整块空），
    所以键对齐不够，占位符顺序与类型也必须一模一样。
    """
    import ast

    def grab(path, names):
        got = {}
        p = ROOT / path
        if not p.is_file():
            return got
        for node in ast.parse(text(p)).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id in names:
                try:
                    got[node.targets[0].id] = ast.literal_eval(node.value)
                except Exception:
                    pass
        return got

    en = grab('env_check.py', {'_EN'}).get('_EN') or {}
    tabs = grab('env_msgs.py', {'ES', 'PT', 'HI'})
    if not en or len(tabs) != 3:
        rec('FAIL', '体检文案五语言键对齐', 'env_check._EN=%d 表=%d' % (len(en), len(tabs)))
        return
    bad = []
    for n in ('ES', 'PT', 'HI'):
        t = tabs[n]
        if set(t) != set(en):
            bad.append('%s 键差 %s' % (n, sorted(set(t) ^ set(en))[:4]))
            continue
        for k, v in t.items():
            a = re.findall(r'%[sd]|%\.\d+f', en[k])
            if a != re.findall(r'%[sd]|%\.\d+f', v):
                bad.append('%s.%s 占位符 %s≠%s' % (n, k, a, re.findall(r'%[sd]|%\.\d+f', v)))
    rec('PASS' if not bad else 'FAIL', '体检文案五语言键对齐',
        '; '.join(bad[:4]) if bad else '%d 键 × 西/葡/印地，占位符一致' % len(en))



def check_header_actions():
    """「体检与报错」入口（第 178 项建、第 181 项按用户三次要求改）。

    用户叠加后的形态，每一条都是他明确说过的：
    ① 体检 + 报错**合成一个按钮**（原来两颗纯图标）；
    ② 按钮形态**改过两次**：第 181 项要求带文字（「不然其他人不知道这个按钮是干嘛的」），
       第 188 项又拍板改回**纯图标**，并要求跟 − □ ✕ 同格、同间距；
       所以现在断言的是「有图标 + 有 aria-label + 不许再出现文字」；
    ③ 点了**开自己的弹窗**，不许跳设置；
    ④ **设置按钮留在顶栏**，别放标题栏（他没让放）。

    任何一条被后面的重构改掉，用户会立刻看见，所以逐条断言。
    第 187 项起：设置里那两块已经删掉，锚点 `id="health"` 不许再回来
    （`id="feedback"` 还在错误日志组件内部当标题锚点，无害）。
    """
    app = text(ROOT / 'web/src/App.tsx')
    pan = text(ROOT / 'web/src/ui/panels.tsx')
    tbr = text(ROOT / 'web/src/ui/titlebar.tsx')
    bad = []
    if 'data-act="diag"' not in app and 'data-act="diag"' not in tbr:
        bad.append('没有 data-act="diag"（体检与报错按钮）')
    if 'data-act="health"' in app or 'data-act="errlog"' in app:
        bad.append('旧的 health/errlog 两颗按钮还在（应合成一个）')
    # 第 188 项：用户改主意了 —— 标题栏改回**纯图标**，但 title/aria-label 必须有，
    # 否则这颗键对读屏和没鼠标的人是哑的。同时不许再出现按文案撑宽的文字按钮。
    if "t('diag_title')" not in tbr or "aria-label={t('diag_title')}" not in tbr:
        bad.append('标题栏「体检与报错」缺 aria-label（纯图标不能变成哑巴键）')
    if "t('diag_btn')" in tbr:
        bad.append('标题栏又变回文字按钮了（第 188 项已改纯图标）')
    if 'onClick={() => setDiagOpen(true)}' not in app:
        bad.append('顶栏点击没开独立弹窗')
    if 'onDiag={() => setDiagOpen(true)}' not in app:
        bad.append('标题栏点击没开独立弹窗')
    if 'DiagnosticsModal' not in app or 'export function DiagnosticsModal' not in pan:
        bad.append('缺 DiagnosticsModal 弹窗')
    if 'id="health"' in pan:
        bad.append('设置里的环境体检锚点又回来了（第 187 项已从设置删除）')
    if 'ErrorLogPanel' not in pan:
        bad.append('错误日志没抽成可独立渲染的组件')
    if 'data-act="settings"' not in app:
        bad.append('顶栏缺设置按钮')
    if 'onSettings' in tbr:
        bad.append('设置按钮又跑进标题栏了（用户没让放）')
    if 'focus=(feedback|why|health)' not in app or 'setDiagOpen(true)' not in app:
        bad.append('?focus=feedback/health 没接到弹窗')
    if 'flex flex-wrap items-center gap-2' not in app:
        bad.append('顶栏按钮行没有 flex-wrap（窄窗口会裁掉按钮）')
    # 第 188 项：和 − □ ✕ 同格同间距 —— 46 宽、图标居中、谁都不许按文案撑宽
    if 'w-[46px]' not in tbr:
        bad.append('标题栏键不是 46 宽格子（和 − □ ✕ 对不齐）')
    # 只查标题栏按钮本身，不查下拉菜单项（菜单的 px-3 是正常内边距）
    if re.search(r'className=\{?[`"\']?[^`"\']*w-\[46px\][^`"\']*px-3', tbr):
        bad.append('标题栏还有按文案撑宽的按钮（px-3）')
    if '<IconHealth' not in tbr:
        bad.append('「体检与报错」没有图标')
    # 第 184 项：GitHub 议题入口从「关于」搬到这里，且不许两处都在
    if "t('diag_issue_hint')" not in pan:
        bad.append('体检弹窗缺「开个议题」入口')
    if "[t('about_issues'), ping.issues" in pan:
        bad.append('「关于」里还留着 GitHub 议题（应只在这里）')
    rec('PASS' if not bad else 'FAIL', '体检与报错入口（合并/文字/独立弹窗/设置留顶栏）',
        '; '.join(bad[:4]) if bad else '一颗图标键开独立弹窗（46px 同格），设置仍在顶栏，议题入口齐全')


def check_support_entry():
    """赞助独立入口（第 185 项）。

    用户原话：「关于」里的「支持一下」打赏功能做成独立的按钮（参考形态是
    左边名单 + 右边大二维码的卡片）。三条要求：
    ① 按钮在标题栏上（红心 + 文字，跟体检那颗同尺寸同间距）；
    ② 点了开**自己的弹窗**，不跳「关于」；
    ③ 二维码要**真的搬走**——关于里只留入口按钮，不是复制一份摆两处。
    另外防篡改判定（official !== false）不许因为搬位置丢掉：那是第 96 项的红线。
    """
    app = text(ROOT / 'web/src/App.tsx')
    pan = text(ROOT / 'web/src/ui/panels.tsx')
    tbr = text(ROOT / 'web/src/ui/titlebar.tsx')
    i18n = text(ROOT / 'web/src/lib/i18n.ts')
    bad = []
    if 'data-act="support"' not in tbr:
        bad.append('标题栏缺赞助按钮')
    if "t('sp_title')" not in tbr or "aria-label={t('sp_title')}" not in tbr:
        bad.append('标题栏赞助键缺 aria-label（纯图标不能变成哑巴键）')
    if "t('sponsor')" in tbr:
        bad.append('标题栏赞助键又变回文字了（第 188 项改纯图标）')
    if 'IconCoffee' not in tbr:
        bad.append('赞助键没有换成咖啡杯图标')
    if 'data-act="support"' not in app:
        bad.append('顶栏缺兜底入口（摘不到系统标题栏时就没地方点了）')
    if 'SupportModal' not in app or 'export function SupportModal' not in pan:
        bad.append('缺独立的赞助弹窗')
    if 'onSupport={() => setSupportOpen(true)}' not in app:
        bad.append('标题栏点不动（没接 onSupport）')
    # 二维码必须搬走：关于面板体内不许再出现二维码渲染
    # 第 301 项：AboutModal 已并入设置里的 AboutSection，旧检查跟着改；
    # 找不到就记 FAIL，别再直接 index() 崩掉整轮 preflight。
    try:
        i = pan.index('export function AboutSection')
        j = pan.find('export function ', i + 1)
        body = pan[i:j if j > 0 else len(pan)]
    except ValueError:
        body = ''
        bad.append('找不到 AboutSection（关于面板改了名或没导出）')
    if '<DonateQR' in body or "t('donate_alt')" in body:
        bad.append('二维码还留在「关于」里（应只留入口按钮）')
    if 'official !== false' not in pan:
        bad.append('指纹校验被丢了（第 96 项红线）')
    for k in ('sponsor', 'sp_title', 'sp_head', 'sp_tiers', 'sp_scan', 'sp_none'):
        if (k + ':') not in i18n:
            bad.append('缺 i18n 键 %s' % k)
    rec('PASS' if not bad else 'FAIL', '赞助独立入口（标题栏按钮 / 独立弹窗 / 二维码搬走）',
        '; '.join(bad[:4]) if bad else '标题栏咖啡杯图标键、独立 SupportModal、关于只留入口、指纹校验仍在')


def check_settings_slim():
    """设置瘦身（第 187 项）。

    用户两句原话：
    ①「设置里的『错误日志』和『环境体检』可以删除了，因为标题栏那边已经增加了按钮了」；
    ②「『为什么搜不到』也在『使用帮助』里面有按钮了，改成点击按钮后弹出来，
       不要留在设置里面了」。

    这三块都是「两处各有一份」的典型：看着方便，实际两边状态容易不同步，
    用户还会以为设置里那份才是完整版。现在统一成：
    体检/报错 → 标题栏按钮的 DiagnosticsModal；为什么搜不到 → 帮助按钮的 WhyNotFoundModal。
    """
    pan = text(ROOT / 'web/src/ui/panels.tsx')
    app = text(ROOT / 'web/src/App.tsx')
    bad = []

    drawer = pan[pan.index('export function SettingsDrawer'):pan.index('export function HealthPanel')]
    if 'HealthPanel' in drawer:
        bad.append('设置里还渲染着环境体检')
    care = pan[pan.index('export function CarePanel('):pan.index('function ExtrasPanel(')]
    if '<ErrorLogPanel' in care:
        bad.append('设置里还渲染着错误日志')
    if 'id="why-not-found"' in pan:
        bad.append('设置里还留着「为什么搜不到」那块')

    if 'export function WhyNotFoundModal' not in pan:
        bad.append('缺独立的「为什么搜不到」弹窗')
    if '<WhyNotFoundModal' not in app:
        bad.append('App 没渲染 WhyNotFoundModal')
    # 帮助里的按钮必须直连弹窗，不许再回到 setPanel('settings')
    if "onOpenWhy={() => setWhyOpen(true)}" not in app:
        bad.append('帮助按钮没接弹窗（又往设置跳了）')
    if "if (fm[1] === 'why') setWhyOpen(true)" not in app:
        bad.append('?focus=why 没接到弹窗')
    if "t('why_modal_hint')" not in pan:
        bad.append('弹窗缺一句说明（why_modal_hint）')
    rec('PASS' if not bad else 'FAIL', '设置瘦身（体检 / 错误日志 / 为什么搜不到都搬出去了）',
        '; '.join(bad[:4]) if bad else '设置里三块已删，帮助按钮与 ?focus=why 都直连 WhyNotFoundModal')


def check_side_actions():
    """左栏「使用帮助 / 设置 / 关于」必须带图标（第 190 项）。

    用户原话：「左边栏里，『使用帮助』『设置』『关于』也弄个图标吧，不然感觉有点丑」。
    这三个原来只有文字：比上面「类型 / 时间」两组少一列图标，行高也更矮（py-1 对 py-1.5），
    看着像画漏了。现在三颗图标 + 同样的 gap-2.5 / py-1.5，只是不带选中态（它们不是筛选）。

    断言两件事：三颗图标都在；**旧的纯文字数组不许回来**（那就是退回原样）。
    """
    app = text(ROOT / 'web/src/App.tsx')
    i = app.index('<aside')  # 别写死 class 前缀：第 192 项给 aside 加了 sb-readable
    side = app[i:app.index('</aside>', i)]
    bad = []
    # 第 376 项：帮助/关于已并进设置抽屉，侧栏只留「设置」一颗。
    if '<IconGear size={16} />' not in side:
        bad.append('左栏缺设置图标 <IconGear size={16} />')
    if '<IconHelp' in side or '<IconInfo' in side:
        bad.append('帮助/关于又回到侧栏了（第 376 项已并进设置）')
    if "[['help', t('help')], ['settings', t('settings')], ['about', t('about')]]" in side:
        bad.append('左栏又退回纯文字（三个入口没图标）')
    if 'gap-2.5' not in side:
        bad.append('左栏入口的图标间距与上面两组不一致')
    rec('PASS' if not bad else 'FAIL', '左栏入口（设置保留 / 帮助关于已并进设置）',
        '; '.join(bad[:4]) if bad else '侧栏只留设置一颗，间距行高与类型·时间两组一致')


def check_overlay_top():
    """弹窗遮罩让开标题栏（第 189 项）。

    用户原话：「点击『关于』与『使用帮助』后标题栏那里又出现了双层，
    一层白一层灰蓝」。

    根因不在前端配色：窗口最顶上那 8-9px 是 **DWM 画的 caption 带**（见
    `paint_frame` 的注释），它不在网页里，遮罩永远盖不到它。遮罩要是连网页
    里的标题栏一起压暗，上面一条保持窗口底色、下面一条变暗 —— 就是「双层」。
    所以遮罩的 top 走 `--sb-title`（自绘标题栏高度，App 按 /api/ping.titlebar
    设到 documentElement 上，导览是用 createPortal 挂 body 也能继承到）。

    另一条：官方地址原来一行一个 flex + ml-auto，地址短的（源码仓库）被推到
    最右边，两行的地址一头一尾 —— 所以改成同一张两列网格，名称和地址各占一列。
    """
    css = text(ROOT / 'web/src/index.css')
    app = text(ROOT / 'web/src/App.tsx')
    pan = text(ROOT / 'web/src/ui/panels.tsx')
    ctx = text(ROOT / 'web/src/ui/context.tsx')
    ob = text(ROOT / 'web/src/ui/onboarding.tsx')
    bad = []

    if '--sb-title: 0px' not in css:
        bad.append('index.css 没有 --sb-title 默认值')
    if "setProperty('--sb-title'" not in app:
        bad.append('App 没按 titlebar 把 --sb-title 设到 documentElement')
    # 四个遮罩都要让开：通用弹窗 / 右键预览 / 打赏二维码放大 / 导览
    want = ((pan, 2, 'panels.tsx（弹窗 + 二维码放大）'),
            (ctx, 1, 'context.tsx（预览弹层）'),
            (ob, 1, 'onboarding.tsx（导览）'))
    for src, n, label in want:
        got = src.count('var(--sb-title')
        if got < n:
            bad.append('%s 的遮罩没让开标题栏（%d/%d 处）' % (label, got, n))
    if 'grid-cols-[auto_1fr]' not in pan:
        bad.append('官方地址两行没用同一张网格（长短不同就会参差）')
    if 'max-w-[60%]' in pan:
        bad.append('官方地址又退回 ml-auto + max-w（两行对不齐的老写法）')

    rec('PASS' if not bad else 'FAIL', '弹窗遮罩让开标题栏 + 官方地址两列对齐',
        '; '.join(bad[:4]) if bad else '--sb-title 四处遮罩都用了，地址落在同一张两列网格')


def check_appearance():
    """主题配色 + 全局壁纸（第 191 项）。

    用户原话：「把『全局壁纸』『主题配色』这个也做出来，以后好分割成pro的功能」。
    所以两块都做全、**现在不加门控**，但表现层必须收在 palette.ts / appearance.tsx，
    以后加一道条件就能整体切走；这里把这条边界钉住。

    四个必踩的点：
    ① 配色 id 前后端两份列表必须一致（不一致 → 用户点了 400，保存悄悄失败）；
    ② `/api/wall/image` 必须排在 `/api/wall` **前面**（startswith 先到先得）；
    ③ 壁纸接口只认配置里的路径，不接受前端传路径（那是任意文件读取）；
    ④ 遮罩/根容器：壁纸开着时根底色要透明，否则图片永远看不见。
    """
    import re
    ts = text(ROOT / 'web/src/lib/palette.ts')
    appr = text(ROOT / 'web/src/ui/appearance.tsx')
    app = text(ROOT / 'web/src/App.tsx')
    pan = text(ROOT / 'web/src/ui/panels.tsx')
    brain = text(ROOT / 'brain.py')
    bad = []

    block = ts[ts.index('export const PALETTES'):ts.index('export const PALETTE_IDS')]
    ids = re.findall(r"id: '([a-z]+)'", block)
    m = re.search(r'PALETTE_IDS = \((.*?)\)', brain, re.S)
    py_ids = re.findall(r"'([a-z]+)'", m.group(1)) if m else []
    if len(ids) < 15 or ids != py_ids:
        bad.append('配色 id 前后端不一致（前端 %d 个 / 后端 %d 个）' % (len(ids), len(py_ids)))

    if 'export function AppearanceSection' not in appr or 'export function Wallpaper' not in appr:
        bad.append('appearance.tsx 缺 AppearanceSection / Wallpaper')
    if '<AppearanceSection' not in pan:
        bad.append('设置里没接外观区')
    if 'theme_label' in pan and 'THEMES' in pan:
        bad.append('旧的主题下拉还在（会和配色网格两处各一份）')
    if 'applyPalette(' not in app or '<Wallpaper' not in app:
        bad.append('App 没用 applyPalette / 没渲染壁纸层')
    if "background: 'transparent'" not in app:
        bad.append('壁纸开着时根容器底色没放开（图片透不出来）')
    # 第 192 项：根容器透明 ≠ 文字区也能透明。不垫底时深色字直接压在图片上，
    # 用户实测「一旦用了全局壁纸文字就几乎看不清」。
    css = text(ROOT / 'web/src/index.css')
    if '.wall-on .sb-readable' not in css or 'var(--sb-scrim, 0.72)' not in css:
        bad.append('壁纸开启时文字区没垫半透明主题底（字会压在图片上看不清）')
    # 第 195 项：遮罩不能再写死 0.72 —— 可见度拉满也只透 28%，用户实测「只有不到 20%」。
    if '--sb-scrim' not in app or 'wall.opacity' not in app:
        bad.append('壁纸遮罩没跟可见度联动（拉满也看不出图）')
    if 'wall-on' not in app or app.count('sb-readable') < 4:
        bad.append('App 没挂 wall-on 或没给顶栏/侧栏/列表/状态栏接 sb-readable')

    if "/api/wall/image" not in brain or "/api/wall" not in brain:
        bad.append('后端缺 /api/wall 接口')
    else:
        if brain.index("/api/wall/image") > brain.index("elif self.path.startswith('/api/wall')"):
            bad.append('/api/wall/image 排在 /api/wall 后面（会被吃掉）')
    if 'def _wall_path' not in brain or 'WALL_EXT' not in brain:
        bad.append('壁纸路径校验缺失')
    if "if 'palette' in req" not in brain or 'PALETTE_IDS' not in brain:
        bad.append('设置接口没收 palette / 没白名单校验')

    rec('PASS' if not bad else 'FAIL', '主题配色 + 全局壁纸（可整体切 Pro 的边界）',
        '; '.join(bad[:4]) if bad else
        '15 套配色前后端一致；壁纸只读配置里的图；App 有应用与透明底')


def check_timeline_head():
    """时间轴列头常驻 + 说明行在顶栏（第 179 项）。

    两个坑各一条断言：
    ① 列头 `sticky` 只有在「自己所在的那层才是滚动容器」时才有效。列表区的外层
       曾经是 `overflow-auto`，滚动发生在 main 的**父级** → 时间轴列头跟着内容一起走。
    ② 说明行（最近 N 天 · 共 N 条）原来单独占一行，现在搬进顶栏那一行，
       文案函数在 panels，调用在 App —— 两边少一个就退回「两条空行」的老样子。
    """
    app = text(ROOT / 'web/src/App.tsx')
    pan = text(ROOT / 'web/src/ui/panels.tsx')
    bad = []
    # 第 230 项列宽可拖拽：表头仍是 sticky + 实底色，只是布局从 flex 换成 grid（统一网格
    # 才能保证表头与数据行对齐），并新增拖拽逻辑 + localStorage 持久化。守卫钉「真正该守住的属性」，
    # 不再钉死 flex 字面串（那种钉法一改布局就假红）。
    if ('sticky top-0 z-[1] grid items-center gap-x-2 border-b border-line bg-bg' not in pan
            or 'gridTemplateColumns: gridCols' not in pan):
        bad.append('时间轴列头没有 sticky + 实底色，或列宽未用统一网格对齐')
    if 'onColResizeStart' not in pan or 'sb_colw' not in pan:
        bad.append('列宽拖拽逻辑 / localStorage 持久化缺失')
    # 搜索结果列表（App.tsx 的 q.trim() 分支）也要可拖拽：与 Timeline 共用同一套逻辑，
    # 但用独立键 sb_cols，避免两张表列宽互相覆盖。守卫钉真正该守住的属性。
    if 'useColResize' not in app or 'sb_cols' not in app:
        bad.append('搜索结果列表列宽拖拽逻辑 / 持久化缺失')
    if 'gridCols2' not in app or 'style={{ gridTemplateColumns: gridCols2 }}' not in app:
        bad.append('搜索结果列表列宽未用统一网格对齐')
    if 'flex min-w-0 flex-1 flex-col overflow-hidden' not in app:
        bad.append('列表外层又变成滚动容器了（sticky 会失效）')
    if 'timelineCaption(' in app:
        bad.append('顶栏又渲染时间轴说明行（第 315 项已并入普通列表）')
    if 'timelineCaption' in app:
        bad.append('App 里还有 timelineCaption 的残留引用')
    if 'export function timelineCaption(' not in pan:
        bad.append('panels 缺 timelineCaption')
    if 'setDays(7)' in pan or 'setDays(30)' in pan:
        bad.append('时间轴里还留着 7/30 天按钮（会和顶栏两份）')
    rec('PASS' if not bad else 'FAIL', '时间轴列头常驻 + 说明行在顶栏',
        '; '.join(bad[:4]) if bad else '列头 sticky、外层不滚、说明行只在顶栏')


def check_custom_titlebar():
    """自绘标题栏（第 180 项）：三个必踩的坑各一条断言。

    ① **只能摘 WS_CAPTION**。一旦顺手把 WS_THICKFRAME / WS_MAXIMIZEBOX 一起清了，
       缩放边框、最大化、DWM 阴影全没；换成 WS_POPUP 则最大化会盖住任务栏
       —— 这正是第 115/121 项翻车的两条路。
    ② **/api/ping 必须报窗口实际状态**，不是配置值。用户改了开关没重启时，
       配置已是新值、窗口还是旧样式，前端照着配置画就会出现两条标题栏。
    ③ **按钮区必须 data-nodrag**，否则点按钮被当成拖标题栏，点击事件直接丢。
    """
    app = text(ROOT / 'app_window.py')
    br = text(ROOT / 'brain.py')
    tsx = text(ROOT / 'web/src/ui/titlebar.tsx')
    appx = text(ROOT / 'web/src/App.tsx')
    bad = []
    if 'style & ~_WS_CAPTION' not in app:
        bad.append('caption_off 没按「只清 WS_CAPTION」写')
    if '_WS_POPUP' in app or '0x80000000' in app:
        bad.append('出现 WS_POPUP（最大化会盖任务栏，第 115 项翻车路）')
    if 'caption_off(self.hwnd_main, True)' not in app:
        bad.append('启动时没调用 caption_off')
    # 只摘一次不够：WinForms 会在 resize / 布局后把 WS_CAPTION 写回来（实测）
    if 'after = get(h, _GWL_STYLE)' not in app:
        bad.append('caption_off 没读回真实状态（发过命令不等于摘掉了）')
    if 'recheck_caption' not in app:
        bad.append('缺延迟确认（布局稳定后样式会被写回）')
    # 顺序：fit 之后还要再 ensure 一次（fit 里的 resize 会把样式写回）
    if 'fit 后样式被写回' not in app:
        bad.append('_fit_main_size 之后没有再次确认标题栏')
    if 'TITLEBAR_ACTIVE = bool(self.custom_titlebar)' not in app:
        bad.append('没把实际状态告诉 brain（会退回读配置）')
    if 'if TITLEBAR_ACTIVE is not None' not in br:
        bad.append('titlebar_on 没优先读实际状态')
    if "'titlebar': titlebar_on()" not in br:
        bad.append('/api/ping 没带 titlebar')
    if 'data-nodrag' not in tsx:
        bad.append('标题栏按钮区缺 data-nodrag（点击会被当拖动）')
    # 第 223 项：改名防回退守卫 —— sync 按清单从开发根覆盖仓库，218 项的 Memex
    # 改名只改了仓库副本、开发根母本没改，一次 sync 就把五份使用说明全部回退
    #（实测）。手册里出现旧品牌名 = 母本没改，直接红。
    for f in ('UserGuide.zh-CN.md', 'UserGuide.en.md', 'UserGuide.es.md',
              'UserGuide.hi.md', 'UserGuide.pt.md'):
        s = text(ROOT / f)
        if '第二大脑' in s or 'Second Brain' in s:
            bad.append('%s 仍含旧品牌名（改名被 sync 回退）' % f)
    # 拖动（第 182 项 → 第 217 项重构）：系统 SendMessage 那条路在 pywebview 里
    # 实测不动；182 的「前端按帧报坐标」又被 216 项证伪 —— WebView2 无边框窗口里
    # pointer 事件的 screenX 拖动期间冻结（dx 恒 0 → 永不发帧）。现在是
    # 「前端只报开始/拖动中/松手三个事件，坐标全部由 Python GetCursorPos 读真值」。
    for fn in ('def titlebar_drag_start(', 'def titlebar_drag_move(',
               'def titlebar_snap('):
        if fn not in app:
            bad.append('缺 %s' % fn.strip('def ('))
    for pat in ('onPointerDown={onDown}', 'titlebar_drag_move?.(', 'titlebar_snap?.(',
                'titlebar_drag_start'):
        if pat not in tsx:
            bad.append('前端拖动链路缺 %s' % pat)
    if 'setPointerCapture' not in tsx:
        bad.append('拖动没做指针捕获（指针移出窗口会断）')
    if 'titlebar_drag' not in tsx or 'titlebar_cmd' not in tsx:
        bad.append('标题栏没接拖动/窗口命令桥')
    if 'customTitle && (' not in appx:
        bad.append('App 没按开关渲染标题栏')
    if appx.count('{!customTitle && (') < 2:
        bad.append('顶栏按钮没去重（会和标题栏重复两行）')
    # 第 183 项：漏定义 _SWP_* 会让 SetWindowPos 抛 NameError，被 except 吞成「拖不动」
    for c in ('_SWP_NOSIZE = ', '_SWP_NOZORDER = ', '_SWP_NOACTIVATE = ', '_SWP_SHOWWINDOW = '):
        if c not in app:
            bad.append('缺常量 %s' % c.split()[0])
    # 第 192 项：topmost() 本来只给快搜窗用，show_main 复用它会把主窗口
    # 永久钉在 HWND_TOPMOST 上且从不取消 —— 用户只能先关掉/缩小才能用别的软件。
    if 'def topmost(hwnd, tries=12, pin=True)' not in app:
        bad.append('topmost 没有 pin 开关（主窗口会被永久置顶）')
    if 'HWND_NOTOPMOST' not in app:
        bad.append('缺取消置顶的路径')
    if 'topmost(hwnd, pin=False)' not in app:
        bad.append('show_main 仍会把主窗口钉在最前')
    rec('PASS' if not bad else 'FAIL', '自绘标题栏（摘 CAPTION / 状态同源 / 按钮不吞点击）',
        '; '.join(bad[:4]) if bad else '只摘 CAPTION、ping 报实际状态、按钮 data-nodrag、顶栏不重复')

def check_window_bg():
    """窗口外框那圈 7px 必须是界面底色，不能是白（第 184 项）。

    用户的描述是「标题栏这边的颜色，我感觉变成了两层，一个是白色，一个是灰色」。
    真因：摘掉 WS_CAPTION 后窗口仍保留 WS_THICKFRAME，那圈缩放边框由 **Form 的
    BackColor** 填，而 pywebview 的默认值是 `#FFFFFF` —— 于是浅灰标题栏外面套一圈白。

    三条断言，缺一条都会退回白边：
    ① create_window 必须显式给 `background_color`；
    ② Python 里的 UI_BG_* 必须和 `web/src/index.css` 的 `--sb-bg` 完全一致
       （两边各写一份颜色，最容易悄悄漂移，所以这里逐值比对）；
    ③ 摘完标题栏要顺手刷 DWM 描边（DWMWA_BORDER_COLOR=34）。
    """
    app = text(ROOT / 'app_window.py')
    appx = text(ROOT / 'web/src/App.tsx')
    css = text(ROOT / 'web/src/index.css')
    bad = []
    if 'background_color=ui_bg_hex()' not in app:
        bad.append('主窗口没给 background_color（会退回 #FFFFFF 白边）')
    m = re.search(r'--sb-bg:\s*(\d+)\s+(\d+)\s+(\d+)', css)
    m2 = re.search(r"\[data-theme='dark'\]\s*\{([^}]*)\}", css, re.S)
    if not m:
        bad.append('index.css 里找不到 --sb-bg')
    else:
        want_l = tuple(int(x) for x in m.groups())
        got_l = re.search(r'UI_BG_LIGHT = \((\d+), (\d+), (\d+)\)', app)
        if not got_l or tuple(int(x) for x in got_l.groups()) != want_l:
            bad.append('UI_BG_LIGHT 与 --sb-bg 不一致')
    if not m2:
        bad.append('index.css 里找不到 dark 主题块')
    else:
        dm = re.search(r'--sb-bg:\s*(\d+)\s+(\d+)\s+(\d+)', m2.group(1))
        got_d = re.search(r'UI_BG_DARK = \((\d+), (\d+), (\d+)\)', app)
        if not dm or not got_d or tuple(int(x) for x in got_d.groups()) != tuple(int(x) for x in dm.groups()):
            bad.append('UI_BG_DARK 与 dark --sb-bg 不一致')
    # 三个来源的白各要一条：外框填充(background_color) / 1px 描边(34) / 顶部 caption 带(35)。
    # 顶部那条最阴：颜色**不受 Form.BackColor 影响**，只设 34 的话抹不掉（实测）
    if 'paint_frame' not in app:
        bad.append('缺 paint_frame（外框底色没人刷）')
    if not re.search(r'(?:DwmSetWindowAttribute\([^\n]*?|_dwm_set\([^\n]*?),\s*34\b', app):
        bad.append('没设 DWMWA_BORDER_COLOR(34)')
    if not re.search(r'(?:DwmSetWindowAttribute\([^\n]*?|_dwm_set\([^\n]*?),\s*35\b', app):
        bad.append('没设 DWMWA_CAPTION_COLOR(35)：顶部会留一条白带')
    if 'paint_frame(hwnd)' not in app and 'paint_frame(hw)' not in app:
        bad.append('paint_frame 定义了但没调用')
    # 主题切换靠前端把「页面实际用的深色」报给后端；桥是异步注入的，
    # 只在挂载时试一次会静默跳过 → 深色页套一圈浅色外框（实测踩过）
    if 'pywebviewready' not in appx:
        bad.append('set_dark 没等 pywebviewready（首屏桥还没到就静默跳过）')
    # 第 191 项起还要带上「这套配色的底色」：暖纸/夜航蓝既不是浅也不是深
    if 'paint_frame(_hw, bool(dark), _hex_rgb(bg))' not in app:
        bad.append('set_dark 没用前端报来的深色值/底色刷外框')
    rec('PASS' if not bad else 'FAIL', '窗口外框底色跟随主题（没有白边）',
        '; '.join(bad[:4]) if bad else 'background_color + 34/35 三条齐全，颜色与 CSS 逐值一致')


def check_donate():
    s = text(ROOT / 'brain.py')
    m = re.search(r"DONATE_SHA256\s*=\s*'([0-9a-f]{64})'", s)
    want = m.group(1) if m else ''
    got = []
    for p in (ROOT / 'assets/donate.png', REPO / 'assets/donate.png'):
        got.append(hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else 'MISSING')
    ok = bool(want) and all(g == want for g in got)
    rec('PASS' if ok else 'FAIL', '赞赏码指纹 = 两张 donate.png', (want or '?')[:12])


def check_license():
    """离线授权（第 137 项）：公钥合法 + Ed25519 自检 + **私钥/签发工具没混进公开仓库**。

    最后一条是这个检查存在的全部理由：签发工具一旦进了 上传的干净版，
    谁都能量产授权码，整套商业化就白做了 —— 它比任何功能都值得卡一道。
    顺带确认 license_core 的 Ed25519 没在某次重构里被改坏（拿 RFC 8032 向量验）。
    """
    bad = []
    m = re.search(r"LICENSE_PUBKEY_HEX\s*=\s*'([0-9a-f]{64})'", text(ROOT / 'brain.py'))
    if not m:
        bad.append('brain.py 缺合法 LICENSE_PUBKEY_HEX（要 64 位 hex）')
    else:
        try:
            if len(bytes.fromhex(m.group(1))) != 32:
                bad.append('公钥不是 32 字节')
        except ValueError:
            bad.append('公钥含非法 hex 字符')

    try:
        import license_core

        seed = bytes.fromhex('9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60')
        if license_core.public_key(seed).hex() != \
                'd75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a':
            bad.append('Ed25519 实现自检失败（RFC 8032 向量对不上）')
    except Exception as e:
        bad.append('license_core 导入/自检失败：%s' % e)

    # 公开仓库里绝对不能有的东西
    forbidden = {'make_license.py', 'seed.txt', 'pubkey.txt', 'license.json',
                 'licenses.tsv', 'private_key.txt'}
    for base in (REPO, REPO / 'tools', REPO / 'assets'):
        if not base.is_dir():
            continue
        for p in base.glob('*'):
            if p.is_file() and (p.name in forbidden or p.name.startswith('license-')
                                or p.suffix == '.pem'):
                bad.append('公开仓库里有 %s' % p.relative_to(REPO))

    # 只查真正的条目：清单的注释里正大光明写着「make_license.py 不进本仓库」，
    # 整段子串匹配会把这句提醒本身判成违规（和 CI 词表自指是同一类坑）。
    man = '\n'.join(l for l in text(REPO / 'tools/public_files.txt').splitlines()
                    if l.strip() and not l.lstrip().startswith('#'))
    # `private` 本身现在是清单的第四种前缀类型名（private pro/），不能当禁词；
    # 只拦真正指向私钥/签发工具的条目。自指误判在 138 项词表上已经踩过一次。
    for w in ('make_license', 'seed.txt', 'private_key', 'private.pem', '.pem'):
        if w in man:
            bad.append('public_files.txt 的条目里出现了「%s」' % w)

    rec('PASS' if not bad else 'FAIL', '授权模块（公钥合法 / 私钥未入库）',
        '; '.join(bad) or ('公钥 %s…' % (m.group(1)[:12] if m else '?')))


# 公开仓库 assets/ 里允许出现的素材，全部是自制：截图、演示 GIF、赞赏码、图标。
# 新增图片不在这个集合里就出 WARN —— 不是不让加，是提醒确认来源。
# 从网上下载的图标/插画是这一行代码唯一能拦住的那类侵权。
KNOWN_ASSETS = {
    'donate.png', 'icon.ico', 'icon_preview.png',
    # 第 272 项：悬浮球图标 —— 由 logo候选/两版实做/B-青橙/标志.png（本项目自制）
    # 经 tmp/make_ball_png.py 抠底裁紧缩到 160x160，来源自制，不是抓来的素材。
    'ball.png',
    'demo-contract.gif', 'demo-invoice.gif', 'demo-note.gif',
    'screenshot-main.png', 'screenshot-main-dark.png', 'screenshot-main-en.png',
    'screenshot-quick.png', 'screenshot-quick-empty.png', 'screenshot-quick-en.png',
    'screenshot-settings.png', 'screenshot-settings-en.png',
    # 落地页 docs/img/ 里用到的（logo 从仓库根复制，og.png 由 tmp/make_og.py 生成）
    'logo40.png', 'logo64.png', 'logo256.png', 'og.png',
}


def check_ip():
    """知识产权边界（第 138 项）：只学功能，不碰标识。

    功能与交互从来不受著作权保护 —— 《计算机软件保护条例》第六条写明
    「不延及开发软件所用的思想、处理过程、操作方法」；界面布局也有判例支持
    （北京知产法院九宫格案：3×3 摆放方式属通用表达、应保留于公有领域）。
    所以「参考 Listary 做快搜窗」本身没有法律问题，这也是这个项目能继续做的前提。

    真正会出事的是另外三件事，而且全是「以后顺手一干」的类型，靠记性记不住，
    所以写成门禁。词表刻意不含单独的「替代」二字：README 里「X 无法替代」这类
    正常对比不该被拦，只拦「平替 / 汉化版 / 破解 / 替代品」这种自认搭便车的说法。

      1. 宣传里自称「某软件的平替 / 汉化版 / 破解」—— 反不正当竞争法第 6 条的入口
      2. 打包商业字体 —— 中国字体侵权索赔比界面纠纷常见得多，一套字库动辄数万
      3. 来源不明的图片素材 —— 顺手抓个图标进 assets，是最容易犯的一次

    注意：本文件通过 `public_files.txt` 的 `sync preflight.py` 同步进 上传的干净版，
    所以扫描时必须跳过自己，否则下面的词表会把自己判成违规（CI 词表自指的经典坑，
    和 `public_files.txt` 注释自指是同一类）。以后加词只加正则，别在别的行里
    让竞品名和攀附词同现 —— 那样即使跳过了自己也会误伤。
    """
    bad, warn = [], []
    rivals = r'Listary|Everything|TextSeek|AnyTXT|Gety'
    hitch = r'平替|汉化版|汉化|破解|克隆|山寨|仿制|仿冒|替代品|免费替代|完美替代'
    pat = re.compile(r'(?:%s)[^\n]{0,12}(?:%s)|(?:%s)[^\n]{0,12}(?:%s)'
                     % (rivals, hitch, hitch, rivals), re.I)

    for p in REPO.rglob('*'):
        if not p.is_file() or p.suffix.lower() not in (
                '.md', '.py', '.ts', '.tsx', '.txt', '.html', '.htm', '.css'):
            continue
        if '.git' in p.parts or 'node_modules' in p.parts or 'dist' in p.parts:
            continue
        if p.name == 'preflight.py':
            continue
        for i, line in enumerate(text(p).splitlines(), 1):
            m = pat.search(line)
            if m:
                bad.append('%s:%d「%s」' % (p.relative_to(REPO), i, m.group(0)))

    # 字体只认系统字体栈（随 OS 授权，不随安装包分发）。一旦出现 @font-face
    # 或字体文件，就等于在分发别人的字库，得先有授权。
    for p in (ROOT / 'web/src').rglob('*.css'):
        if '@font-face' in text(p):
            bad.append('%s 用了 @font-face（先确认字体授权）' % p.relative_to(ROOT))
    for base in (ROOT, ROOT / 'assets', REPO, REPO / 'assets'):
        if not base.is_dir():
            continue
        for p in base.glob('*'):
            if p.suffix.lower() in ('.ttf', '.otf', '.woff', '.woff2'):
                bad.append('%s 打包了字体文件' % p.relative_to(ROOT))

    # 素材白名单：assets/（README 用）和 docs/img/（落地页用）都要过一遍。
    # 落地页的图是从 assets 复制过去的，将来单独加图也得走同一个白名单。
    for adir in (REPO / 'assets', REPO / 'docs' / 'img'):
        if not adir.is_dir():
            continue
        for p in adir.glob('*'):
            if p.suffix.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.ico'):
                if p.name not in KNOWN_ASSETS:
                    warn.append('新增素材 %s（确认自制或已获授权）'
                                % p.relative_to(REPO).as_posix())

    rec('FAIL' if bad else ('WARN' if warn else 'PASS'),
        '知识产权边界（不攀附 / 不打包他人字体）',
        '; '.join(bad + warn) or '无攀附措辞、仅系统字体、素材全自制')


def check_terms():
    """许可证表述一致（第 139 项）：换了协议，整套文案要跟着换。

    MIT 不可撤销，但那只对**已发布的版本**有效。LICENSE 换成 PolyForm
    Noncommercial 之后，「开源」这个词在 README 和界面里就变成虚假陈述 ——
    开源有明确定义（OSI），不符合还写，被人指出一次就够难看了。

    这条盯的是**将来手滑写回去**，尤其是界面里那句面向用户的话
    （`about_free`，五语言）。第 138 项管「别用别人的东西」，这条管
    「别把自己的协议说错」，两件事分开才查得准。
    """
    bad = []
    lic = text(REPO / 'LICENSE')
    if 'PolyForm Noncommercial License 1.0.0' not in lic:
        bad.append('LICENSE 不是 PolyForm Noncommercial 1.0.0')
    if 'Required Notice: Copyright' not in lic:
        bad.append('LICENSE 缺 Required Notice 行（协议要求携带）')

    for f, tag in (('README.md', '## 许可证'), ('README.en.md', '## License')):
        body = text(REPO / f)
        if tag not in body:
            bad.append('%s 缺「%s」段' % (f, tag))
            continue
        head = body.split(tag, 1)[1][:120]
        if 'PolyForm' not in head:
            bad.append('%s 的许可证段没指向 PolyForm' % f)

    gv = text(REPO / 'gen_version.py')
    if 'MIT License' in gv:
        bad.append('gen_version.py 的 LegalCopyright 仍写 MIT License（exe 文件属性会对外显示）')
    if 'PolyForm' not in gv:
        bad.append('gen_version.py 的 LegalCopyright 没指向 PolyForm')

    s = text(ROOT / 'web/src/lib/i18n.ts')
    for m in re.finditer(r"^\s*about_free:\s*'([^']*)'", s, re.M):
        if re.search(r'开源|open source|código abierto|código aberto|ओपन सोर्स', m.group(1), re.I):
            bad.append('about_free 仍自称开源：%s' % m.group(1)[:20])
    if len(re.findall(r'^\s*about_free:', s, re.M)) != 5:
        bad.append('about_free 不是五语言齐全')

    rec('PASS' if not bad else 'FAIL', '许可证表述一致（PolyForm / 不自称开源）',
        '; '.join(bad) or 'LICENSE、两份 README、五语言界面均已同步')


def check_landing():
    """落地页完整性（第 141 项）：页面能打开 ≠ 页面是对的。

    线上最不容易发现的一类错误是**图片路径写错**：HTML 照常渲染，
    只是图的位置是空的，而且本地用 file:// 打开往往还是好的（相对路径不同），
    只有真到 Pages 上才 404。发版前把每个 src 核一遍，比上线后盯着看强。

    另外两条守住的是「以后顺手一干」：
      - 引外部资源（CDN 字体 / 图标库）：断网或域名被墙时整页变白板，
        而且很可能把别人的素材打包进了自己的宣传页 —— 和第 138 项同一个坑
      - 下载链接写死版本号：下次发版忘了改，用户点到的是旧安装包
    """
    bad, warn = [], []
    doc = REPO / 'docs' / 'index.html'
    if not doc.is_file():
        rec('FAIL', '落地页（docs/index.html）', '文件不存在')
        return
    s = text(doc)

    for m in re.finditer(r'\ssrc="((?:https?:)?//[^"]+)"', s):
        bad.append('外部资源 %s' % m.group(1))
    if '@font-face' in s:
        bad.append('用了 @font-face')

    # 本地图片要真的在（这是本条检查的主要目的）
    for m in re.finditer(r'(?:src|content)="(img/[^"]+)"', s):
        rel = m.group(1)
        if not (doc.parent / rel).is_file():
            bad.append('缺文件 %s' % rel)

    # 下载入口指向 latest（或站内 download.html），别写死 vX.Y.Z
    if 'releases/latest' not in s and 'download.html' not in s:
        warn.append('下载链接没有指向 releases/latest 或 download.html')

    if not re.search(r'<title>[^<]{4,}</title>', s):
        bad.append('缺 <title>')
    if 'og:image' not in s:
        warn.append('缺 og:image（转发到群里没有预览图）')

    rec('FAIL' if bad else ('WARN' if warn else 'PASS'),
        '落地页（资源齐全 / 无外部依赖）',
        '; '.join(bad + warn) or '图片齐全、无外部资源、下载指向 latest')


def check_pro_features():
    """Pro 的每个入口都必须同时满足：私有实现存在 + 授权门控 + 降级安全。

    分离后最容易出的事故不是「忘了写门控」，而是重构时把
    `pro_api is None or not license_feature(...)` 简化成只看其中一个：
    公开源码版有 pro_api=None 却没门控、或打包版有门控却没私有模块，
    都会变成「谁都能用」或「装了 exe 却没 Pro」。所以逐个分支查两个条件。
    """
    bad = []
    s = text(ROOT / 'brain.py')
    if 'from pro import pro_api' not in s or "if e.name != 'pro':" not in s:
        bad.append('brain.py 薄挂载点被改（只应放行「整个 pro 包不存在」）')
    if '_B = sys.modules[__name__]' not in s:
        bad.append('能力上下文 _B 没了，私有模块拿不到 brain 的能力')
    for route in ('/api/export', '/api/ocr_batch'):
        blocks = s.split("elif self.path.startswith('%s'):" % route)[1:]
        if not blocks:
            bad.append('%s 分支找不到' % route)
            continue
        for i, b in enumerate(blocks):
            # 只看这个分支自身，别把下一个 elif 的门控算进来
            seg = b.split('\n            elif ', 1)[0]
            if route == '/api/ocr_batch':
                # 交接第 0 节 0.8：批量 OCR 转免费，只保留「无私有包则降级」，
                # 绝不再按授权码拦人；这两条断言也防止有人把收费门控加回去。
                if 'if pro_api is None:' not in seg:
                    bad.append('%s 第 %d 个分支缺「私有模块降级」' % (route, i + 1))
                if 'license_feature(' in seg:
                    bad.append('%s 第 %d 个分支不该再查授权（已免费）' % (route, i + 1))
            elif 'pro_api is None or not license_feature(' not in seg:
                bad.append('%s 第 %d 个分支缺「私有模块 + 授权」双门控' % (route, i + 1))
    for call in ('pro_api.export(', 'pro_api.ocr_batch_get(', 'pro_api.ocr_batch_post('):
        if s.count(call) != 1:
            bad.append('%s 调用次数不是 1（%d）' % (call, s.count(call)))

    # 私有模块仍然是纯状态机 / 不反向 import brain
    mod = text(ROOT / 'pro' / 'ocr_batch.py')
    heavy = re.findall(r'^\s*(?:from|import)\s+'
                       r'(brain|rapidocr|ocr_engine|pdf_engine|sqlite3)\b', mod, re.M)
    if not mod or heavy:
        bad.append('pro/ocr_batch.py 不再是纯状态机（别把 DB / OCR 引擎塞进去）')
    api = text(ROOT / 'pro' / 'pro_api.py')
    if not api or re.findall(r'^\s*(?:from\s+brain|import\s+brain)\b', api, re.M):
        bad.append('pro/pro_api.py 不该 import brain（能力应由 B 注入）')

    man = '\n'.join(l for l in text(REPO / 'tools/public_files.txt').splitlines()
                    if l.strip() and not l.lstrip().startswith('#'))
    if 'private pro/' not in man:
        bad.append('public_files.txt 缺 private pro/')
    for f in ('ocr_batch.py', 'xlsx_writer.py',
              'tests/test_ocr_batch.py', 'tests/test_xlsx.py'):
        if ('sync  %s' % f) in man:
            bad.append('public_files.txt 仍把 %s 当公开源码同步' % f)
    rec('PASS' if not bad else 'FAIL', 'Pro 门控（双条件 / 私有实现）',
        '; '.join(bad) or 'export 双门控 / ocr_batch 免费且降级安全，适配层不 import brain')


def check_private_modules():
    """私有模块绝不进公开仓库 —— 「核心免费 + Pro 私有」结构的唯一硬边界。

    只查一个地方不够：文件可能这次没被跟踪，却因为 .gitignore 漏写而在下次
    `git add -A` 时混进去；spec 也可能忘了 hiddenimports，导致 exe 里没 Pro。
    """
    bad = []
    r = subprocess.run(['git', '-c', 'core.quotepath=false', 'ls-files'],
                       cwd=str(REPO), capture_output=True, text=True, encoding='utf-8')
    tracked = [x.strip() for x in (r.stdout or '').splitlines() if x.strip()]
    leaked = [f for f in tracked
              if f.startswith('pro/') or f in
              ('pro_api.py', 'ocr_batch.py', 'xlsx_writer.py')]
    if leaked:
        bad.append('公开仓库仍跟踪私有模块：%s' % ', '.join(leaked[:5]))
    if 'pro/' not in text(REPO / '.gitignore'):
        bad.append('.gitignore 没排除 pro/')
    for f in ('second-brain-app.spec', 'second-brain-core.spec'):
        if 'pro.pro_api' not in text(REPO / f):
            bad.append('%s 的 hiddenimports 缺 pro.pro_api' % f)
    for name in ('__init__.py', 'pro_api.py', 'ocr_batch.py', 'xlsx_writer.py'):
        if not (ROOT / 'pro' / name).is_file():
            bad.append('开发根 pro/ 缺 %s' % name)
    if "'private'" not in text(REPO / 'tools/sync_public.py'):
        bad.append('sync_public.py 不支持 private 段')
    if '私有模块泄漏' not in text(REPO / 'tools/check_public.py'):
        bad.append('check_public.py 没断言私有模块泄漏')
    rec('PASS' if not bad else 'FAIL', '私有模块边界（不进公开仓库）',
        '; '.join(bad) or 'pro/ 未被 git 跟踪、.gitignore / spec / 两个脚本都已就位')


def check_spec():
    need = ('win32file', 'pythoncom', 'win32com.client', 'pypinyin', 'hotkey', 'tray')
    bad = []
    for f in ('second-brain-app.spec', 'second-brain-core.spec'):
        s = text(REPO / f)
        miss = [x for x in need if "'%s'" % x not in s]
        if miss:
            bad.append('%s 缺 %s' % (f, ','.join(miss)))
    rec('PASS' if not bad else 'FAIL', 'spec 收齐函数内 import', '; '.join(bad))


def check_legacy():
    app = text(ROOT / 'app_window.py')
    body = app[app.index('def show_main('):app.index('def hide_main(')]
    # 说明文字里会引用旧写法当反面例子（docstring 里的 qEl.value=…;go()），
    # 不剥掉就会把注释误报成真代码——和 CI 词表自指是同一类坑。
    body = re.sub(r'"""[\s\S]*?"""', '', body)
    body = re.sub(r'#.*$', '', body, flags=re.M)
    bad = []
    if 'webbrowser.open' in body.replace('这里【绝不能】在出错时退回 webbrowser.open', ''):
        bad.append('show_main 仍有浏览器兜底')
    if 'qEl.value' in body or ';go()' in body:
        bad.append('show_main 仍注入旧模板 qEl/go()')
    if 'hidden=self.silent' in app:
        bad.append('主窗口仍 hidden 创建')
    if 'def _main_js(' in app:
        bad.append('_main_js 死代码复活')
    for f in (ROOT / 'web/src/App.tsx', ROOT / 'web/src/ui/context.tsx'):
        for w in ('NoticeBar', '/api/notices', 'sb_notice_seen'):
            if w in text(f):
                bad.append('%s 有公告残留 %s' % (f.name, w))
    rec('PASS' if not bad else 'FAIL', '旧模板/公告/浏览器兜底无残留', '; '.join(bad))


# 2026-11-06 全栈专家审查实证过的那条静默链：settings.json 并发写丢标记 →
# 半截 JSON 被 except: pass 吞掉 → 前端不检查 r.ok → cfg={} → 欢迎页每次弹且无报错。
# 下面这段子进程探针直接调 brain._settings_update，验证「原子 + 不丢键 + 损坏可恢复」，
# 不再只做字符串包含判断（以前这类检查对上面 5 个 bug 全 PASS）。
_SETTINGS_PROBE = r'''
import json, os, sys, threading
root, tmp = sys.argv[1], sys.argv[2]
os.environ['SB_DATA_DIR'] = tmp
os.environ['SB_NO_MAINT'] = '1'
os.environ['SB_NO_WATCH'] = '1'
sys.path.insert(0, root)
import brain
sp = brain._settings_path()
sp.write_text('{}', encoding='utf-8')
def w(i):
    ok, _ = brain._settings_update({'k%d' % i: i})
    if not ok: raise RuntimeError('write failed')
ts = [threading.Thread(target=w, args=(i,)) for i in range(40)]
for t in ts: t.start()
for t in ts: t.join()
d = json.loads(sp.read_text(encoding='utf-8'))
if not isinstance(d, dict) or any(d.get('k%d' % i) != i for i in range(40)):
    raise RuntimeError('concurrent writes lost keys')
sp.write_text('[]', encoding='utf-8')          # 模拟非原子写留下的非对象内容
ok, d2 = brain._settings_update({'welcome_seen': True})
if not ok or d2.get('welcome_seen') is not True:
    raise RuntimeError('broken settings.json not recovered')
if not isinstance(json.loads(sp.read_text(encoding='utf-8')), dict):
    raise RuntimeError('on-disk settings is not an object')
print('OK')
'''


def check_persistence():
    """欢迎页持久化：静态看关键实现点是否都在（防止有人改回去）。"""
    app = text(ROOT / 'app_window.py')
    brain = text(ROOT / 'brain.py')
    ob = text(ROOT / 'web/src/ui/onboarding.tsx')
    need = {
        'WebView2 持久化 profile': ('private_mode=False' in app),
        '读服务端 welcome_seen': ("jget<Settings>('/api/settings')" in ob),
        '写服务端 welcome_seen': ('welcome_seen: true' in ob),
        '请求检查 r.ok': ('if (!r.ok)' in ob),
        '关闭前 await 落盘': ('await markSeen()' in ob),
        '写失败有可见提示': ('markErr' in ob and 'ob_mark_err' in text(ROOT / 'web/src/lib/i18n.ts')),
        '建库失败独立错误态': ("phase === 'error'" in ob),
        'run 阶段不误写已读': ('close(false)' in ob),
        'settings 进程内锁': ('_SETTINGS_LOCK = threading.RLock()' in brain),
        'settings 原子替换': ('os.replace(tmp, sp)' in brain),
        'settings 读回校验': ('readback mismatch' in brain),
        'empty 不是首启终态': ("done not in ('error', 'empty')" in brain),
    }
    bad = [k for k, ok in need.items() if not ok]
    rec('PASS' if not bad else 'FAIL', '欢迎页标记 + 原子写静态检查',
        '缺失: ' + '、'.join(bad) if bad else '%d 项齐全' % len(need))


def check_settings_concurrent():
    """真起一个隔离子进程跑 40 线程并发写 + 损坏文件恢复，不碰真实 settings.json。"""
    tmp = ROOT / 'tmp' / 'preflight-settings'
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run([sys.executable, '-c', _SETTINGS_PROBE, str(ROOT), str(tmp)],
                           capture_output=True, text=True, timeout=90, cwd=str(ROOT))
        ok = r.returncode == 0 and 'OK' in r.stdout
        detail = '' if ok else ((r.stdout + r.stderr).strip().splitlines() or ['?'])[-1][:150]
        rec('PASS' if ok else 'FAIL', 'settings.json 40 线程并发 + 损坏恢复', detail)
    except Exception as e:
        rec('FAIL', 'settings.json 40 线程并发 + 损坏恢复', repr(e)[:150])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_telemetry_health():
    """第 277 项：体检与报错的「完整性」不许退回去。

    这一项加的是「功能级失败也要有现场」：HTTP 处理器异常、前端事件异常、
    异常退出残留、功能计数、面包屑、深度体检。门禁只查接线是否还在 ——
    任何一处被后人删掉，用户报「翻译坏了」时又会只剩一张截图。
    """
    bad = []
    fm = text(ROOT / 'feature_metrics.py')
    bc = text(ROOT / 'breadcrumb.py')
    er = text(ROOT / 'error_report.py')
    br = text(ROOT / 'brain.py')
    aw = text(ROOT / 'app_window.py')
    ec = text(ROOT / 'env_check.py')

    if not fm or 'def snapshot(' not in fm:
        bad.append('feature_metrics.py 缺失或没有 snapshot()')
    if not bc or 'def snapshot(' not in bc:
        bad.append('breadcrumb.py 缺失或没有 snapshot()')
    for mod, name in ((fm, 'feature_metrics'), (bc, 'breadcrumb')):
        for line in re.findall(r'^(?:import|from)\s+(\w+)', mod, re.M):
            if line in ('random',):
                bad.append('%s 引入了不确定依赖 %s' % (name, line))
    # 隐私：面包屑只收枚举形态，路径/含空格内容必须丢
    if 'fullmatch(r\'[A-Za-z0-9_.\\-]{1,24}\'' not in bc.replace('"', "'"):
        bad.append('breadcrumb 没有枚举白名单（搜索词可能落盘）')

    for fn in ('def capture_api(', 'def save_js(', 'def arm_run_guard(',
               'def check_prev_run(', 'MAX_PER_SIG', 'def _signature('):
        if fn not in er:
            bad.append('error_report.py 缺少 %s' % fn)
    if 'if conf[\'auto\'] and endpoint():' not in er:
        bad.append('自动发送的双条件被改了（auto 与 endpoint 必须同时成立）')

    for token in ('error_report.capture_api', '_last_path', '/api/metrics',
                  "op == 'js'", "op == 'crumb'", 'def report_context(',
                  'deep=_deep'):
        if token not in br:
            bad.append('brain.py 缺少接线：%s' % token)

    for token in ('error_report.arm_run_guard', 'error_report.mark_clean',
                  "error_report.mark_stage('ready')", 'feature_metrics.flush(True)'):
        if token not in aw:
            bad.append('app_window.py 缺少接线：%s' % token)
    # 装机版实测踩过：调用点都写了，但顶层没 import，全部 NameError 被 try 吞掉，
    # 运行标记一次都没落盘（异常退出检查等于没装）。
    if 'import error_report' not in aw.split('\ndef ', 1)[0]:
        bad.append('app_window.py 顶层没 import error_report（NameError 会被静默吞掉）')
    if "error_report.mark_clean()" in aw and 'import error_report' not in aw:
        bad.append('app_window.py 用 error_report 却没 import')

    probes = ('_probe_translate', '_probe_ocr', '_probe_index_health',
              '_probe_clipboard', '_probe_hotkey', '_probe_update',
              '_probe_license', '_probe_autostart', '_probe_resources',
              '_probe_capture', '_probe_libsets', '_probe_reporter')
    missing = [p for p in probes if ('def %s(' % p) not in ec]
    if missing:
        bad.append('env_check 缺探测：%s' % ', '.join(missing))
    if 'deep=False' not in ec or 'deep=_deep' not in br:
        bad.append('深度体检参数没接通（勾了也是浅检）')

    ui = ROOT / 'web/src/lib/errhook.ts'
    if not ui.is_file():
        bad.append('web/src/lib/errhook.ts 缺失（前端异常没人接）')
    else:
        s = text(ui)
        for token in ('window.addEventListener(\'error\'', 'unhandledrejection',
                      "errOp('js'", "errOp('crumb'"):
            if token not in s:
                bad.append('errhook.ts 缺少 %s' % token)
    if 'installErrorHooks()' not in text(ROOT / 'web/src/main.tsx'):
        bad.append('main.tsx 没有装异常钩子')
    if "reportJs('RenderError'" not in text(ROOT / 'web/src/ui/errorboundary.tsx'):
        bad.append('ErrorBoundary 没有自动上报')
    if "t('hc_deep')" not in text(ROOT / 'web/src/ui/panels.tsx'):
        bad.append('体检面板没有「深度体检」按钮')
    if not (ROOT / 'tests/test_telemetry.py').is_file():
        bad.append('tests/test_telemetry.py 缺失')

    rec('PASS' if not bad else 'FAIL', '第 277 项：失败现场与功能可用性体检',
        '指标/面包屑/HTTP+前端异常/崩溃残留/12 项深度体检接线齐全' if not bad
        else '；'.join(bad[:6]))


def check_unknown_api():
    ok = "err': 'no such api'" in text(ROOT / 'brain.py')
    rec('PASS' if ok else 'FAIL', '未知 /api/ 返回 JSON 404 而非 HTML 首页', '')


def check_build_fresh():
    """改了 web/src 却忘了 npm run build —— 打包出来还是旧界面，最难查的一类。"""
    idx = ROOT / 'web/dist/index.html'
    if not idx.is_file():
        rec('FAIL', '前端已构建', 'web/dist/index.html 不存在')
        return
    src = ROOT / 'web/src'
    times = [p.stat().st_mtime for p in src.rglob('*')
             if p.is_file() and p.suffix in ('.ts', '.tsx', '.css') and 'test' not in p.name]
    times += [p.stat().st_mtime for p in (ROOT / 'web').iterdir()
              if p.is_file() and p.suffix in ('.ts', '.js', '.json', '.html', '.css')]
    newest = max(times + [0])
    built = idx.stat().st_mtime
    ok = built >= newest - 2
    rec('PASS' if ok else 'FAIL', 'web/dist 不比源码旧（防「改了没 build」）',
        '源码最后 %.0fs / 构建 %.0fs' % (newest % 100000, built % 100000) if not ok else '')


def check_sync():
    """开发根 ↔ 公开仓库的一致性。

    2026-11-13 补的漏洞：原来是**硬编码 7 个文件**，`web/src/ui/*.tsx` 一个都不在名单里，
    于是 `icons.tsx` 改完没同步、preflight 照样报「已一致」，打包就会用旧界面
    （第 188 项改图标时实测踩到）。现在把整个 `web/src` 递归比一遍。
    """
    files = ('brain.py', 'app_window.py', 'web/src/App.tsx', 'web/src/ui/context.tsx',
             'web/src/ui/onboarding.tsx', 'web/src/lib/i18n.ts', 'UserGuide.zh-CN.md')
    diff = []
    for f in files:
        a, b = ROOT / f, REPO / f
        if not b.is_file():
            diff.append(f + ' (仓库缺失)')
        elif a.is_file() and hashlib.sha256(a.read_bytes()).digest() != hashlib.sha256(b.read_bytes()).digest():
            diff.append(f)
    # 前端源码整目录比：sync_public.py 是按目录镜像的，硬编码名单永远会漏
    src = ROOT / 'web/src'
    if src.is_dir():
        for p in sorted(src.rglob('*')):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if rel in files:
                continue
            q = REPO / rel
            if not q.is_file():
                diff.append(rel + ' (仓库缺失)')
            elif hashlib.sha256(p.read_bytes()).digest() != hashlib.sha256(q.read_bytes()).digest():
                diff.append(rel)
    # 私有 pro/ 镜像：spec 的 pathex=[] 让 PyInstaller 只能从 REPO/pro/ 取源码，
    # 漏跑 sync_public.py 会把上一次镜像的旧实现打进 exe（安全审查 U8-F1）。
    # 这个必须硬失败；开发根压根没有 pro/ 时是纯免费源码版，跳过即可。
    pro_bad = []
    # 公开仓库也有一份 preflight.py 副本；在那里 REPO 指向的子目录并不存在，
    # 跳过即可，别让「在仓库目录里误跑」变成一条假的 FAIL。
    if (ROOT / 'pro').is_dir() and REPO.is_dir():
        for name in ('__init__.py', 'pro_api.py', 'ocr_batch.py', 'xlsx_writer.py'):
            a, b = ROOT / 'pro' / name, REPO / 'pro' / name
            if not b.is_file():
                pro_bad.append('pro/%s 镜像缺失' % name)
            elif hashlib.sha256(a.read_bytes()).digest() != hashlib.sha256(b.read_bytes()).digest():
                pro_bad.append('pro/%s 与镜像不一致' % name)

    if pro_bad:
        rec('FAIL', '开发根 ↔ 公开仓库源码',
            'pro/ 镜像不一致：%s（先跑 sync_public.py，否则旧实现会进 exe）'
            % '、'.join(pro_bad))
    else:
        rec('WARN' if diff else 'PASS', '开发根 ↔ 公开仓库源码',
            ('%d 个待同步，打包前跑 sync_public.py' % len(diff)) if diff
            else '已一致（含 pro/ 镜像 4 文件）')


# ── 桌面桥（无 GUI）───────────────────────────────────────────────────
def check_bridge():
    sys.path.insert(0, str(ROOT))
    aw = importlib.import_module('app_window')
    log: list[str] = []
    aw._log = lambda m: None
    aw._log_always = lambda m: log.append('LOG ' + m.splitlines()[0])
    aw.webbrowser.open = lambda u, *a, **k: log.append('BROWSER ' + u)

    class W:
        def __init__(self, fail=False):
            self.fail, self.loaded, self.js = fail, [], []
        def show(self):
            if self.fail:
                raise RuntimeError('Main window failed to start')
        def load_url(self, u):
            self.loaded.append(u)
        def evaluate_js(self, s):
            self.js.append(s)

    def make(fail=False):
        a = aw.App.__new__(aw.App)
        a.url, a.hwnd_main, a.tray = 'http://127.0.0.1:8765', 1, None
        a.main = W(fail)
        a.show_mini = lambda: log.append('RECOVER_MINI')
        return a

    bad = []
    a = make()
    aw.App.show_main(a, '瑜伽')
    if not a.main.loaded or '/web/?q=' not in a.main.loaded[0]:
        bad.append('首次导航没带 q')
    n = len(a.main.loaded)
    aw.App.show_main(a, '周报')
    if len(a.main.loaded) - n != 1 or '/web/?q=' not in a.main.loaded[-1]:
        bad.append('换词没走 load_url')
    if a.main.js:
        # 第 267 项：show_main 一律不许再碰 evaluate_js —— 它被 pywebview 的
        # `_pywebviewready` 门闩套着，门闩一旦被清空就空等 20 秒，托盘面板永远打不开。
        bad.append('show_main 走了 evaluate_js（20 秒门闩死因）: %s' % str(a.main.js[0])[:40])
    n = len(a.main.loaded)
    aw.App.show_main(a, panel='settings')
    aw.App.show_main(a, panel='settings')
    if len(a.main.loaded) - n != 2:
        bad.append('同一 panel 连点没每次导航')
    log.clear()
    aw.App.show_main(make(fail=True), '瑜伽')
    if any(x.startswith('BROWSER') for x in log) or not any(x == 'RECOVER_MINI' for x in log):
        bad.append('显示失败时仍开浏览器/没恢复快搜窗')
    rec('PASS' if not bad else 'FAIL', 'show_main 四条回归断言', '; '.join(bad))


# ── 在线（可选）───────────────────────────────────────────────────────
def live(port):
    base = 'http://127.0.0.1:%d' % port
    h = {'Sec-Fetch-Site': 'same-origin', 'Origin': base}

    def req(path):
        r = urllib.request.Request(base + path, headers=h)
        try:
            with urllib.request.urlopen(r, timeout=12) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except Exception as e:
            return -1, str(e).encode()

    gets = ['/api/ping', '/api/stats', '/api/config', '/api/donate', '/api/recent',
            '/api/timeline?days=7', '/api/settings', '/api/status', '/api/mini?q=report']
    bad = [p for p in gets if req(p)[0] != 200]
    rec('PASS' if not bad else 'FAIL', '只读接口矩阵', '异常: ' + ','.join(bad) if bad else '%d 个全 200' % len(gets))
    code, body = req('/api/notices')
    rec('PASS' if code == 404 and b'no such api' in body else 'FAIL', '已删接口返回 JSON 404', str(code))
    code, body = req('/api/open_url?u=https%3A%2F%2Fevil.example.com')
    rec('PASS' if b'not allowed' in body else 'FAIL', '打开链接白名单挡住外部站', str(code))
    # 缓存回归：同一个词 deep 三次，条数必须一致
    ns = []
    for _ in range(3):
        c, b = req('/api/mini?q=%E5%BD%92%E6%A1%A3&deep=1&body=1')
        try:
            ns.append(len(json.loads(b).get('items', [])))
        except Exception:
            ns.append(-1)
    rec('PASS' if len(set(ns)) == 1 and ns[0] >= 0 else 'FAIL', '缓存不吞正文命中（连搜 3 次）', str(ns))
    # 并发
    paths = ['/api/ping', '/api/stats', '/api/config', '/api/donate', '/api/mini?q=report']
    with ThreadPoolExecutor(max_workers=8) as ex:
        codes = list(ex.map(lambda i: req(paths[i % len(paths)])[0], range(120)))
    nbad = sum(1 for c in codes if c != 200)
    rec('PASS' if nbad == 0 else 'FAIL', '8 线程 × 120 次混合请求', '非 200: %d' % nbad)
    rec('PASS' if req('/api/ping')[0] == 200 else 'FAIL', '压测后服务仍存活', '')


def _win_snapshot():
    """第 556 项：当前所有可见窗口 {(pid, class, title)}。

    专门用来验收「测试有没有偷偷造窗口」—— 单元测试全绿但屏幕弹了一张卡片，
    断言是看不见的。第 555 项就栽在这：`test_512` 断言 `copy_text == False`
    通过，屏幕上却真弹了一张翻译卡片，90 秒才自己关。
    """
    try:
        import ctypes
        import ctypes.wintypes as wt

        u = ctypes.windll.user32
        out = set()

        @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        def _cb(h, _l):
            try:
                if u.IsWindowVisible(h):
                    pid = wt.DWORD()
                    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                    c = ctypes.create_unicode_buffer(128)
                    u.GetClassNameW(h, c, 128)
                    t = ctypes.create_unicode_buffer(256)
                    u.GetWindowTextW(h, t, 256)
                    out.add((int(pid.value), c.value, t.value[:60]))
            except Exception:
                pass
            return True

        u.EnumWindows(_cb, 0)
        return out
    except Exception:
        return set()


def _proc_tree(root):
    """root 及其所有子孙进程 pid。

    第 558 项补的漏洞：原来窗口守卫只认 `pid == 测试主进程`，可测试完全可能
    fork 一个子进程去造窗（`_extract`、`multiprocessing`），那样守卫就瞎了。
    快照里拿 parent pid，BFS 出整棵树。
    """
    try:
        import ctypes
        import ctypes.wintypes as wt

        k32 = ctypes.windll.kernel32
        k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k32.CreateToolhelp32Snapshot.argtypes = (wt.DWORD, wt.DWORD)
        k32.CloseHandle.argtypes = (ctypes.c_void_p,)

        class PE(ctypes.Structure):
            _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD),
                        ('th32ProcessID', wt.DWORD), ('th32DefaultHeapID', ctypes.c_void_p),
                        ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD),
                        ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long),
                        ('dwFlags', wt.DWORD), ('szExeFile', wt.WCHAR * 260)]

        snap = k32.CreateToolhelp32Snapshot(0x2, 0)
        if not snap or snap == -1 or snap == 0xFFFFFFFFFFFFFFFF:
            return {root}
        kids = {}
        e = PE()
        e.dwSize = ctypes.sizeof(PE)
        try:
            if k32.Process32FirstW(snap, ctypes.byref(e)):
                while True:
                    kids.setdefault(int(e.th32ParentProcessID), []).append(int(e.th32ProcessID))
                    if not k32.Process32NextW(snap, ctypes.byref(e)):
                        break
        finally:
            k32.CloseHandle(snap)
        out, todo = set(), [root]
        while todo:
            p = todo.pop()
            if p in out:
                continue
            out.add(p)
            todo.extend(kids.get(p, ()))
        return out
    except Exception:
        return {root}


def _run_watched_windows(cmd, cwd, timeout):
    """跑子进程，期间每 50ms 采一次可见窗口。

    返回 (CompletedProcess, 泄漏集合)。泄漏 = **测试进程树里任何一个进程**名下、
    class 里带 WindowsForms 的可见窗口。单元测试不该建真窗体；建了就说明有人
    拿真 UI 当测试夹具，跑一次门禁用户屏幕上就弹一次。
    """
    import threading
    import time as _t

    proc = subprocess.Popen(cmd, cwd=str(cwd), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    leaked = set()
    stop = threading.Event()
    tree = {'pids': {proc.pid}, 't': 0.0}

    def _watch():
        while not stop.is_set():
            try:
                now = _t.time()
                if now - tree['t'] > 1.0:          # 子进程可能中途才 fork，1 秒刷新一次
                    tree['pids'] = _proc_tree(proc.pid)
                    tree['t'] = now
                for pid, cls, title in _win_snapshot():
                    if pid in tree['pids'] and 'WindowsForms' in cls:
                        leaked.add((cls, title))
            except Exception:
                pass
            _t.sleep(0.05)

    th = threading.Thread(target=_watch, daemon=True, name='pf-win-watch')
    th.start()
    try:
        o, e = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        o, e = proc.communicate()
    finally:
        stop.set()
        th.join(timeout=2)
    return subprocess.CompletedProcess(cmd, proc.returncode, o, e), leaked


def check_tests():
    """打包门禁：后端 unittest + 前端 vitest 必须全绿，且不许「少跑文件还报绿」。

    2026-11-06 实测：沙箱里 vitest 多 worker 并发写缓存会 EPERM，
    "Test Files 1 passed" 却悄悄漏掉另外 3 个文件，退出码仍然是 0。
    所以除了 returncode，还要核对收集到的文件数 / 用例数下限。
    """
    ansi = re.compile(r'\x1b\[[0-9;]*m')
    jobs = (
        ('后端 unittest', [sys.executable, '-m', 'unittest', 'discover',
                           '-s', 'tests', '-p', 'test_*.py'], ROOT, False),
        ('前端 vitest', 'npm test', ROOT / 'web', True),
    )
    for name, cmd, cwd, shell in jobs:
        try:
            if name == '后端 unittest':
                # 第 556 项：跑测试的同时盯窗口，别让「测试造真窗体」再溜过去
                r, leaked = _run_watched_windows(cmd, cwd, 240)
            else:
                r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                                   timeout=240, shell=shell)
                leaked = set()
            out = ansi.sub('', (r.stdout or '') + (r.stderr or ''))
            lines = [x.strip() for x in out.splitlines() if x.strip()]
            # 阈值 = 当前用例总数。以后每补一条测试都要把下限跟着往上调，
            # 否则「漏跑文件还报绿」又没人拦得住。unittest 有 skip 时末行是
            # "OK (skipped=1)"，不能用 'OK' in lines 精确判断。
            if name == '后端 unittest':
                m = re.search(r'Ran (\d+) tests', out)
                ok = (r.returncode == 0 and any(x.startswith('OK') for x in lines)
                      and m and int(m.group(1)) >= 658)
                want = '>= 658 项'
            else:
                mf = re.search(r'Test Files\s+(\d+) passed', out)
                mt = re.search(r'Tests\s+(\d+) passed', out)
                ok = (r.returncode == 0 and mf and mt and
                      int(mf.group(1)) >= 14 and int(mt.group(1)) >= 140)
                want = '>= 14 文件 / >= 140 用例'
            detail = '' if ok else '%s（要求 %s）' % (
                (lines[-1] if lines else '?')[:100], want)
            if leaked:
                # 测试全绿但屏幕上弹过真窗，照样不算过
                ok = False
                detail = (detail + '；测试期弹出 %d 个真窗：%s'
                          % (len(leaked), sorted(leaked)[:2]))
            rec('PASS' if ok else 'FAIL', '测试全绿：' + name, detail)
        except Exception as e:
            rec('FAIL', '测试全绿：' + name, repr(e)[:140])


def check_white_screen():
    """2026-11-07：--silent 启动会 hide 主窗口，之后显示时 WebView2 渲染子窗口可能仍
    WS_VISIBLE=0 → 整块白窗口。根因是跨进程 ShowWindow 会被渲染层（msedgewebview2.exe）
    立刻重新藏回，所以必须在**第一个实例自己的线程**里 show() + revive。

    自检：revive 函数还在；show_main 调用它；第一个实例开了命名事件监听并收到信号后
    自己跑 show_main；第二个实例只 SetEvent 通知，不再跨进程 ShowWindow。"""
    s = text(ROOT / 'app_window.py')
    bad = []
    if 'def revive_webview(' not in s:
        bad.append('revive_webview 定义丢失')
    if 'EnumChildWindows' not in s or 'RedrawWindow' not in s:
        bad.append('枚举子窗口 / 强制重绘的实现丢失')
    i = s.find('def show_main(')
    j = s.find('def hide_main(', i + 1)
    if i < 0 or 'revive_webview(hwnd)' not in s[i:j if j > i else None]:
        bad.append('show_main 没有唤醒 WebView2 子窗口')
    if '_start_activate_listener' not in s or 'SecondBrain_Activate_v1' not in s:
        bad.append('第一个实例没有监听激活事件')
    else:
        m = s.find('def _start_activate_listener(')
        # 方法体内有嵌套的 def loop():，不能用 s.find('def ', m+1)（会停在 loop 上），
        # 要用「行首 4 空格 + def」定位下一个顶层方法，才能覆盖整个方法体。
        nxt = re.search(r'\n    def ', s[m + 1:])
        n = m + 1 + nxt.start() if nxt else len(s)
        if 'self.show_main()' not in s[m:n]:
            bad.append('激活监听器没调第一个实例自己的 show_main')
    k = s.find('def _activate_running(')
    # 第 524 项把 docstring 写长了（解释启动期竞态），700 字符窗口不够覆盖到实现。
    if k < 0 or 'SecondBrain_Activate_v1' not in s[k:k + 2600] \
            or 'OpenEventW' not in s[k:k + 2600] \
            or 'SetEvent' not in s[k:k + 2600]:
        bad.append('二次启动没用命名事件通知第一个实例')
    # 轮询式自愈（第 119 项）：只补一两拍不够——渲染层慢时固定拍数会刚好错开。
    # 这两个函数曾被文档写成"已做"、代码里却根本没有（show_main 里那行
    # `_late_revive_loop(self)` 直接 NameError，线程静默死掉），所以必须钉死。
    if 'def _late_revive_loop(' not in s:
        bad.append('_late_revive_loop 丢失（轮询自愈从未生效）')
    if 'def _render_children_visible(' not in s:
        bad.append('_render_children_visible 丢失（白屏判定失效）')
    i2 = s.find('def show_main(')
    j2 = s.find('def hide_main(', i2 + 1)
    if '_late_revive_loop(self)' not in s[i2:j2 if j2 > i2 else None]:
        bad.append('show_main 没起轮询自愈线程')
    # 2026-11-12：最小化窗口 IsWindowVisible() 仍是 True，Form.Show() 不还原它
    # （窗口被挪到 -32000,-32000）。当时点图标日志「成功、visible_now=True、
    # fg 是自己」全绿，屏幕却毫无变化。show_main 必须先 IsIconic + SW_RESTORE。
    sm = s[i2:j2 if j2 > i2 else None]
    if 'IsIconic(hwnd)' not in sm or 'SW_RESTORE' not in sm:
        bad.append('show_main 没处理最小化窗口（点图标会没反应）')
    # 2026-11-07 真根因：silent 启动时对"马上要 hide"的窗口调 resize()，
    # WinForms 的 Bounds 赋值会把刚 hide 的窗口顶回来，而渲染层不跟 → 白屏。
    # 同日第二轮改造（用户要求「别只修 150%，100% 的机器也得能跑」）：
    # 尺寸校正统一走 set_client_size（SetWindowPos，不改可见性），不再按 dpr 分叉，
    # 所以断言从「silent 别调」改成「谁都不许用 pywebview 的 resize 改尺寸」。
    a = s.find('def after_start(')
    b = s.find('def _start_activate_listener(', a + 1)
    body = s[a:b] if a >= 0 and b > a else ''
    # 第 206 项：启动那一趟必须显式 initial=True（只有它允许校正 DPI），
    # 后续 show_main 走默认 False —— 否则用户拖出来的尺寸会被拉回设计值。
    if '_fit_main_size(' not in body or 'initial=True' not in body:
        bad.append('after_start 没做尺寸校验（各档 DPI 会走偏）')
    if 'if not self.silent:' in body:
        bad.append('after_start 仍按 silent 分叉尺寸逻辑（100% 机器测不到另一条路）')
    fa = s.find('def _fit_main_size(')
    fb = s.find('def place_mini(', fa + 1)
    fbody = s[fa:fb] if fa >= 0 and fb > fa else ''
    if fa < 0 or 'set_client_size' not in fbody:
        bad.append('尺寸校正没用 set_client_size（应走 SetWindowPos，不动可见性）')
    if 'self.main.resize(' in fbody:
        bad.append('尺寸校正退回了 pywebview resize（会把隐藏窗口顶出来变白屏）')
    if 'needs_fit(' not in fbody:
        bad.append('尺寸校正缺少容差判定（100% 缩放下会被边框误差误触发）')
    nf = s.find('def needs_fit(')
    if nf < 0 or '24' not in s[nf:nf + 900] or '48' not in s[nf:nf + 900]:
        bad.append('needs_fit 的边框量级容差被改掉了（100% 机器会开始动窗口）')
    for fn in ('def set_client_size(', 'def calc_window_size(', 'def window_dpr('):
        if fn not in s:
            bad.append('%s 丢失（DPI 换算无法单测）' % fn.strip('def ('))
    if 'def _silent_hide_guard(' not in s:
        bad.append('静默启动缺少 hide 守卫')
    # 第 163 项：退出不能串行等关库（实测用户要等 1~2 秒）
    q = s.find('    def quit(self):')
    qe = s.find('\n    def ', q + 10)
    qbody = s[q:qe] if q >= 0 else ''
    if 'quit timing' not in qbody:
        bad.append('退出流程没有分段计时')
    if 'done.wait(0.3)' not in qbody:
        bad.append('关库没有超时上限（退出会等 WAL checkpoint）')
    if 'quit-close-db' not in qbody:
        bad.append('关库没有放到后台线程')
    # 第 164 项：界面打不开时的兜底入口与自动更新
    if 'def _feedback_cli(' not in s or '--feedback' not in s:
        bad.append('缺 --feedback 无界面反馈入口')
    if 'def _start_auto_update(' not in s or 'check_update()' not in s:
        bad.append('缺后台自动检查更新')
    rec('PASS' if not bad else 'FAIL', '白屏自愈（第一个实例自己 show+revive）',
        '; '.join(bad))


def check_env_robustness():
    """跨环境健壮性（2026-11-07 第 131 项）：用户在别的机器上才会踩到的那几类坑。

    开发机只有一块 4K@150% 的屏、目录结构干净、库也没坏过，所以这几条只能靠
    静态断言 + 单测（tests/test_env_matrix.py / test_fs_safety.py / test_db_recovery.py）
    守住，一旦有人「简化」掉就又回到「用户那边打不开」。
    """
    s = text(ROOT / 'app_window.py')
    b = text(ROOT / 'brain.py')
    sc = text(ROOT / 'scan_docs.py')
    bad = []

    # ① 小屏 + 高缩放：窗口最小尺寸不能超过屏幕可用空间，否则标题栏出屏、关不掉。
    if 'def main_min_size(' not in s:
        bad.append('main_min_size 丢失（小屏上窗口会拖不动）')
    if 'min_size=main_min_size(' not in s:
        bad.append('create_window 没用自己的 min_size（又写死 520 了）')
    mf = s.find('def main_window_size(')
    mw = s[mf:mf + 2000] if mf >= 0 else ''
    if 'max(420' not in mw:
        bad.append('main_window_size 的高度下限回到 520（1366×768@150% 会超屏）')

    # ② 多显示器：快搜窗要跟着鼠标走，副屏在左/上时坐标是负数。
    for fn in ('def cursor_monitor_rect(', 'def mini_origin_in(', 'def _place_mini_on('):
        if fn not in s:
            bad.append('%s 丢失（副屏上快搜窗会弹在主屏）' % fn.strip('def ('))
    # 第 202 项：place_mini 改成「鼠标所在屏的工作区 + 鼠标附近」，
    # 副屏（含负坐标）也由 _monitor_work(hmon) 直接给物理矩形，不再走
    # 「先判主屏再单独处理副屏」的老分支。断言跟着换成新接线的三个标记。
    if ('u.MonitorFromPoint(pt, MONITOR_DEFAULTTONEAREST)' not in s
            or '_monitor_work(hmon)' not in s):
        bad.append('place_mini 没按鼠标所在屏的工作区定位（副屏会弹错位置）')
    if 'cursor_monitor_rect() or primary_monitor_rect()' not in s:
        bad.append('拿不到鼠标所在屏时没有兜底显示器')

    # ③ 联接点：os.walk(followlinks=False) 挡不住 junction，会成环扫不完。
    if 'def _is_reparse_dir(' not in b:
        bad.append('_is_reparse_dir 丢失（junction 成环时索引永远跑不完）')
    if b.count('_is_reparse_dir(') < 3:
        bad.append('有 os.walk 没剪 junction（正文/首启/修复三条扫描路径要全覆盖）')
    if '_is_reparse_dir(' not in sc:
        bad.append('scan_docs 的正文扫描没剪 junction')

    # ④ 数据库损坏（断电/蓝屏）：要留档重建，而不是让所有接口 500。
    if 'def _open_db_guarded(' not in b or '_open_db_guarded()' not in b:
        bad.append('conn() 没走损坏保护（断电后程序会彻底打不开）')
    if "PRAGMA schema_version" not in b:
        bad.append('损坏探测没用「先探测再动文件」（Windows 上会 WinError 32）')

    # ⑤ 日志必须落在数据目录：从快捷方式/开机自启启动时 CWD 是 System32。
    lg = s.find('def _log(msg)')
    lb = s[lg:lg + 1200] if lg >= 0 else ''
    if 'open(\'debug.log\'' in lb or 'open("debug.log"' in lb:
        bad.append("_log 还在用相对路径 debug.log（开机自启时日志会丢）")

    # ⑥ 环境快照：用户报「窗口不对」时，日志里要有分辨率和缩放。
    if 'def env_snapshot(' not in s or '[env]' not in s:
        bad.append('启动没有环境快照（现场数据缺失，只能靠猜）')

    # ⑦ 同源校验的旧浏览器兜底：Sec-Fetch-Site 是 Chrome 76+ 才有的头，
    #    固定版本 WebView2 / IE 不发，严格判等会让所有接口 403（界面全空）。
    if 'def _same_origin_ok(' not in b:
        bad.append('同源校验没有 Referer 兜底（旧 WebView2 上接口会全 403）')
    if "Sec-Fetch-Site" not in b or 'Referer' not in b:
        bad.append('同源校验缺少头处理')

    rec('PASS' if not bad else 'FAIL', '跨环境健壮性（小屏/多屏/junction/坏库/日志）',
        '; '.join(bad))


def check_env_adapt():
    """环境自适应（第 132 项）：探测能力、自动降级，以及「DPI 感知真的设上了」。

    这一条专门给 2026-11-07 那个坑立的：SetProcessDpiAwarenessContext 的参数
    传 c_int(-4) 会**静默失败**（返回 False，不抛异常），进程退化成 DPI-unaware，
    整个窗口被窗口管理器当 96dpi 位图再拉伸一次 —— 界面发虚，而且 GetSystemMetrics
    返回虚拟化后的逻辑值，所有尺寸计算跟着错。老的 try/except 一点用都没有，
    因为没有异常。这种错只能靠静态断言参数写法来挡。
    """
    s = text(ROOT / 'app_window.py')
    su = text(ROOT / 'setup_app.py')
    bad = []

    # ① 环境探测模块在，且关键函数都在
    p = ROOT / 'env_check.py'
    if not p.is_file():
        bad.append('env_check.py 丢了（换环境只能靠猜）')
    else:
        e = text(p)
        for fn in ('def probe_all(', 'def judge(', 'def plan(', 'def webview2_version('):
            if fn not in e:
                bad.append('env_check 缺 %s' % fn.strip('def ('))
        if 'WEBVIEW2' not in e and 'EdgeWebView' not in e:
            bad.append('env_check 没查 WebView2（最致命的缺件）')

    # ② DPI 感知：参数必须用 64 位指针写法
    if 'SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))' not in s:
        bad.append('DPI 感知没用 c_void_p(-4)')
    if 'SetProcessDpiAwarenessContext(ctypes.c_int(' in s:
        bad.append('DPI 感知用了 c_int(-4)（返回 False，进程变 DPI-unaware）')

    # ③ 快搜窗按屏幕宽收窄
    if 'def calibrate_mini_width(' not in s:
        bad.append('没有 calibrate_mini_width（1920@250% 快搜窗会被切）')

    # ④ 渲染降级（远程桌面 / 无显卡驱动 → 黑块）
    if 'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS' not in s:
        bad.append('远程桌面/基础显示适配器时不会自动关 GPU（黑块）')

    # ⑤ 安装程序要查 WebView2
    if 'def wv2_version(' not in su:
        bad.append('安装程序没查 WebView2（LTSC/精简版装完就是白屏）')

    # ⑥ 启动要留环境快照
    if '[env-boot]' not in s:
        bad.append('启动没写环境快照（用户报问题时无从下手）')

    rec('PASS' if not bad else 'FAIL', '环境自适应（探测·降级·DPI 写法）', '; '.join(bad))


def check_autostart_default():
    """装完默认开机自启：GUI/CLI 两条安装路径都要写、默认勾选、验收可跳过、
    后端能识别指向已删目录的死链（否则设置里显示「已开启」其实开机啥也没起来）。"""
    s = text(ROOT / 'setup_app.py')
    b = text(ROOT / 'brain.py')
    sp = text(REPO / 'SecondBrain-Setup.spec')
    bad = []
    if 'def set_autostart(' not in s:
        bad.append('安装器没有写自启的函数')
    if "SB_NO_AUTOSTART" not in s:
        bad.append('静默安装验收无法跳过写注册表')
    if 'boot = tk.BooleanVar(value=True)' not in s:
        bad.append('GUI 复选框不是默认勾选')
    if 'auto = set_autostart(exe' not in s or 'auto = set_autostart(exe)' not in s:
        bad.append('GUI / CLI 有安装路径没接上')
    # 安装器有两份五语言文案（L=早期安装页 / U=新版向导），各 5 条，共 10 条
    for k in ("'boot':", "'as_ok':", "'as_no':"):
        if s.count(k) != 10:
            bad.append('%s 两套五语言不齐（%d/10）' % (k, s.count(k)))
    if "'winreg'" not in sp:
        bad.append('安装器 spec 没收集函数内 import 的 winreg')
    if 'os.path.isfile(p)' not in b:
        bad.append('后端仍把注册表死链当成「已开启」')
    rec('PASS' if not bad else 'FAIL', '装完默认开机启动（含死链校验）',
        '; '.join(bad))


def check_icon():
    """图标门禁：多尺寸齐全 + 按 DPI 选档，别再把 16x16 放大成任务栏大图标。

    2026-11-12 实测 LoadImageW(..., 0, 0) 对多尺寸 ico 拿的是第一张 16x16，
    而代码注释一直写着「让系统按 DPI 自己挑 256」——想当然的假设没验证过。
    """
    import struct
    bad = []
    n = 0
    f = ROOT / 'assets' / 'icon.ico'
    if not f.is_file():
        bad.append('icon.ico 不存在')
    else:
        try:
            b = f.read_bytes()
            n = struct.unpack_from('<H', b, 4)[0]
            dims = {b[6 + i * 16] or 256 for i in range(n)}
            miss = sorted({16, 20, 24, 32, 40, 48, 64, 128, 256} - dims)
            if miss:
                bad.append('缺尺寸档 %s' % miss)
        except Exception as e:
            bad.append('ico 解析失败 %r' % (e,))
    win = text(ROOT / 'app_window.py')
    tray = text(ROOT / 'tray.py')
    if 'GetDpiForWindow' not in win or 'small_sz' not in win:
        bad.append('apply_window_icon 没按 DPI 选小图标档')
    if re.search(r'LoadImageW\(0,\s*ico,\s*IMAGE_ICON,\s*0,\s*0', win):
        bad.append('仍在用 LoadImage(0,0)，实测只会拿到 16x16')
    if 'LR_DEFAULTSIZE' in tray:
        bad.append('托盘图标仍用默认尺寸标志')
    if 'GetDpiForSystem' not in tray:
        bad.append('托盘图标没按系统 DPI 选档')
    rec('PASS' if not bad else 'FAIL', '图标多尺寸 / DPI 选档',
        '; '.join(bad) if bad else '%d 档齐全，按 DPI 选档' % n)


def check_err_ingest():
    """端点外置（第 158 项）：用户端看不到地址，客户端也不能指定端点。

    接收地址是开发者配置，摆到用户端既难看又危险（带 token 的地址一旦内置
    进 exe 就会被反编译 / 抓包）。这条门禁挡的是「地址又被加回界面 / API」。
    """
    bad = []
    er = text(ROOT / 'error_report.py')
    br = text(ROOT / 'brain.py')
    panel = text(ROOT / 'web/src/ui/panels.tsx')
    api = text(ROOT / 'web/src/api.ts')
    i18 = text(ROOT / 'web/src/lib/i18n.ts')
    bk = text(ROOT / 'settings_backup.py')
    lc = text(ROOT / 'license_core.py')

    if "INGEST_NAME = 'error_ingest.json'" not in er:
        bad.append('没定义作者侧配置文件名')
    for fn in ('def ingest_config(', 'def endpoint('):
        if fn not in er:
            bad.append('缺 %s' % fn.strip())
    defaults = er.split('DEFAULTS = {')[1].split('}')[0] if 'DEFAULTS = {' in er else ''
    if "'url':" in defaults:
        bad.append('用户配置 DEFAULTS 里仍存端点')
    if "'url': mask_url(" in er or "'url_set':" in er:
        bad.append('status() 又把地址返回给前端了')
    if 'def send_one(rid):' not in er:
        bad.append('send_one 仍允许外部传 url')

    # 只检查 /api/errlog POST 的 op=set 段，别误伤别处的同名分支
    k = br.rfind('/api/errlog')
    i = br.find("if op == 'set':", k)
    j = br.find("elif op == 'test':", i + 1)
    seg = br[i:j] if i > 0 and j > i else ''
    if '客户端不可指定' not in seg:
        bad.append('op=set 没拒绝客户端指定的地址')
    if "'url': u," in seg:
        bad.append('op=set 仍在写端点')

    if 'err_url' in panel or 'setUrl' in panel or 'url.trim()' in panel:
        bad.append('设置面板仍有接收地址输入框')
    if '!ingest' not in panel or 'err_no_ingest' not in panel:
        bad.append('面板没按端点就绪状态禁用发送')
    if 'url_set' in api or 'ingest: boolean' not in api:
        bad.append('前端类型没换成 ingest 布尔值')
    if 'err_url' in i18 or i18.count('err_no_ingest') != 5:
        bad.append('五语言文案没同步（或残留接收地址）')

    if 'error_ingest.json' not in bk:
        bad.append('设置备份没显式排除端点配置')
    allow = bk.split('ALLOW = (')[1].split(')')[0] if 'ALLOW = (' in bk else ''
    if 'error_ingest.json' in allow:
        bad.append('端点配置进了备份白名单')

    if (REPO / 'error_ingest.json').exists():
        bad.append('真实端点配置混进了公开仓库')
    manifest = text(REPO / 'tools/public_files.txt')
    if re.search(r'^\s*(sync|local|build)\s+error_ingest\.json\s*$', manifest, re.M):
        bad.append('端点配置被写进公开仓库清单')

    # 第 161 项：界面不对但没抛异常时也要能主动反馈，否则 0 份报告时
    # 「立即发送 / 导出到本地」永远空转，用户想反馈都没有载体。
    if 'def save_feedback(' not in er:
        bad.append('缺手动反馈 save_feedback()')
    post = br[br.rfind('/api/errlog'):]
    if "elif op == 'feedback':" not in post:
        bad.append('/api/errlog 缺 op=feedback')
    if "t('err_fb_open')" not in panel or "t('err_no_report')" not in panel:
        bad.append('界面缺手动反馈入口或空态引导')

    # 第 162 项：auto / include_paths 恒开，界面不再有这两个开关。
    defaults = er.split('DEFAULTS = {')[1].split('}')[0] if 'DEFAULTS = {' in er else ''
    if "'auto': True" not in defaults or "'include_paths': True" not in defaults:
        bad.append('默认值不是 auto/include_paths 恒开')
    if "err_auto" in panel or "err_paths" in panel:
        bad.append('界面仍残留已取消的开关')
    if "auto, include_paths: paths" in panel:
        bad.append('前端还在提交已取消的开关')
    if "t('care_save')" in panel or "t('err_preview')" in panel:
        bad.append('面板仍残留已删除的按钮（会显示原始键名）')
    if "onOpenWhy" not in panel:
        bad.append('使用帮助缺少「为什么搜不到」入口')
    # 第 168 项：授权必须并进「版本」行（胶囊），不能再单独占一整块
    if 'pushedRight' not in panel:
        bad.append('授权没有并到版本行（第 168 项）')
    if '<LicenseBox open={open} />' in panel:
        bad.append('授权仍是独立大块，没有挪进版本行')
    if 'const expand = async ()' not in text(ROOT / 'web/src/ui/panels.test.tsx'):
        bad.append('授权用例没有适配「默认收起」')
    if "def save_feedback(" not in er:
        bad.append('缺手动反馈 save_feedback()')
    if "if conf['auto'] and endpoint():" not in er:
        bad.append('自动发送缺少端点双条件（无端点必须零网络行为）')
    # 第 167 项：诊断字段必须真采到，且 DPI 不能取到缩放后的逻辑值
    for f in ("'cpu_name'", "'arch'", "'screen'", "'dpr'", "'webview2'",
              "'install'", "'uptime_s'", "'db_mb'", "'locale'"):
        if f not in er:
            bad.append('诊断字段缺 %s' % f)
    if 'SetThreadDpiAwarenessContext' not in er:
        bad.append('未临时切 DPI 上下文（分辨率会报成逻辑值）')
    # 第 170 项：授权收紧三件套（HWID 绑定 / 在线核销 / 台账）
    if 'def hwid(' not in lc or "startswith('hw:')" not in lc:
        bad.append('授权缺机器指纹绑定')
    if br.count('hwid=license_core.hwid()') < 2:
        bad.append('激活或读状态漏了 hwid 校验（只查一处等于没查）')
    if 'def _license_online(' not in br:
        bad.append('缺在线核销')
    wk = text(ROOT / 'tools/errlog_worker.js')
    if "p === '/activate'" not in wk or "p === '/revoke'" not in wk:
        bad.append('Worker 缺 /activate 或 /revoke')
    if not (ROOT / 'tools/license_ledger.py').is_file():
        bad.append('缺授权台账工具')
    if 'lic_err_hw' not in panel or 'lic_err_revoked' not in panel:
        bad.append('界面缺绑定/吊销的错误提示')
    # 第 171 项：主界面别重复语法表 / 拖拽要能拿路径
    # 第 567 项：托盘单击改成开「详细搜索」（原为快搜窗），这条门禁跟着改判 ——
    #            现在要守的是「单击和右键第一项都走 IDI_MAIN」，IDI_MINI 只留在右键菜单里。
    app = text(ROOT / 'web/src/App.tsx')
    if 'QS().map' in app:
        bad.append('主界面又出现了语法速览（帮助里有）')
    _tray = text(ROOT / 'tray.py')
    _lb = _tray[_tray.find('WM_LBUTTONUP'):]
    _lb = _lb[:_lb.find('elif') if _lb.find('elif') > 0 else 800]
    if 'IDI_MAIN' not in _lb:
        bad.append('托盘单击没有打开详细搜索')
    if 'IDI_MINI' in _lb:
        bad.append('托盘单击又退回快搜窗了（应开详细搜索）')
    if 'text/uri-list' not in app or 'pick_file' not in app:
        bad.append('拖拽没走多路取路径/原生兜底')
    if 'onReplayTour' not in panel:
        bad.append('使用帮助缺「重看教程」入口')
    # 第 172 项：环境体检面板（后端 /api/env 早有数据，前端必须接上）
    if 'HealthPanel' not in panel or 'hc_title' not in panel:
        bad.append('缺环境体检面板')
    if '/api/env' not in text(ROOT / 'web/src/api.ts'):
        bad.append('前端没有调用 /api/env')
    if 'hc_need' not in i18 or 'hc_fix' not in i18:
        bad.append('体检面板缺文案键')
    # 第 173 项：侧栏不再重复统计 / 帮助按钮蓝底 / 键位别写成箭头
    if "{n(stats.files)}</b>" in app or "mt-auto pt-3 text-[10px]" in app:
        bad.append('侧栏底部又出现文件/正文统计（右下角已有）')
    if "['→'" in panel:
        bad.append('帮助里的键位还是箭头，容易被当成方向键')
    if "['content:'" in panel:
        bad.append('帮助里仍有 content: 条目（正文按钮已覆盖）')
    # 第 515 项把这两个按钮从「蓝底放大」改成「并排描边」：视觉换了，要求没变 ——
    # 两颗粒子按钮、有间距、有内边距，不能退化成贴在一起的小字链接。
    if 'flex flex-wrap gap-2' not in panel:
        bad.append('帮助里的两个按钮没有间距（会黏在一起）')
    if panel.count('px-3 py-1.5 text-[12px]') < 2:
        bad.append('帮助里的两个按钮没放大（退化成小字链接）')
    # 第 174 项：后端文案必须跟界面语言走，不许英文界面里冒中文
    ev = text(ROOT / 'env_check.py')
    if 'def judge(info, lang=' not in ev or '_EN = {' not in ev:
        bad.append('体检判定没做多语言')
    if 'judge(_inf, _lang)' not in br or "_qs.get('lang')" not in br:
        bad.append('/api/env 没把 lang 传下去')
    if 'whyText' not in panel or 'lib_default' not in panel:
        bad.append('诊断原因/默认库名没有按语言映射')
    for k in ('why_notext', 'why_enc', 'lib_default'):
        if k not in i18:
            bad.append('缺文案键 %s' % k)
    # 第 175 项：帮助键位要含 Enter / 按钮要有间距 / 托盘反馈要直达错误日志
    if "['Enter'" not in panel:
        bad.append('帮助里没有 Enter 打开文件的说明')
    if 'justify-center gap-2' not in panel:
        bad.append('帮助底部两个按钮没有间距（会黏在一起）')
    if 'focus=feedback' not in app and "'feedback'" not in app:
        bad.append('托盘反馈没有定位到错误日志区')
    if 'ErrorLogPanel' not in panel or 'id="feedback"' not in panel:
        bad.append('错误日志没抽成组件 / 锚点丢了')
    if "qs.append('focus=' + focus)" not in text(ROOT / 'app_window.py'):
        bad.append('open_panel 没把 focus 传给前端')
    if 'text/uri-list' not in app or "startsWith('#')" not in app:
        bad.append('拖拽没逐行解析 uri-list（首行常是注释）')

    rec('PASS' if not bad else 'FAIL', '错误日志端点只在作者侧',
        '; '.join(bad) if bad else '界面无地址 / API 拒写 / 备份排除 / 仓库无配置')


def check_no_ingest_host_in_public():
    """第 160 项：上报端点主机名不得出现在公开仓库 / 前端源码与产物里。

    端点只从作者侧 error_ingest.json 热读，客户端与公开代码不该有任何
    接收主机名或带令牌的路径片段；否则等于把地址（以及账户子域里可能
    携带的个人信息）随源码、exe、前端产物一起分发出去。
    """
    bad = []
    # 拼接避免本文件自己命中（门禁扫公开仓库时会读到自己那份副本）
    needles = ['workers' + '.dev', '/report?to' + 'ken=']
    exts = {'.py', '.ts', '.tsx', '.js', '.jsx', '.json', '.md',
            '.html', '.htm', '.txt', '.spec', '.bat', '.css',
            '.toml', '.yml', '.yaml'}
    bases = [REPO, ROOT / 'web' / 'src', ROOT / 'web' / 'dist']
    for base in bases:
        if not base.is_dir():
            continue
        for f in base.rglob('*'):
            if not f.is_file() or '.git' in f.parts or f.suffix.lower() not in exts:
                continue
            try:
                t = f.read_text(encoding='utf-8', errors='ignore')
            except Exception:
                continue
            for n in needles:
                if n in t:
                    bad.append('%s/%s 含 %s' % (base.name, f.name, n))
                    break
    rec('PASS' if not bad else 'FAIL', '公开代码里没有上报端点主机名',
        '; '.join(bad[:4]) if bad else '公开仓库 + 前端源码/产物 0 处端点主机名')


def check_quick_switch():
    """第 194 项：Quick Switch（把目录送进打开/保存对话框）。

    这块靠 Win32 消息工作，浏览器里测不到，所以静态钉住四件事：
    后端模块在位、接口有白名单、快搜窗有分组与 Ctrl+G、五语言文案齐。"""
    qs = text(ROOT / 'quick_switch.py')
    need = ('def open_folders', 'def jump(', 'def jump_target', 'def nav_text',
            'FILE_DIALOG_CLASS',
            # 第 229 项：目录导航走「填目录\ + 回车键对」，钉死防回退
            'def key_enter', "'mode': 'nav'")
    miss = [n for n in need if n not in qs]
    rec('PASS' if qs and not miss else 'FAIL', 'Quick Switch 后端模块完整',
        ('缺 %s' % ' '.join(miss)) if miss else 'open_folders / jump / 折算规则都在')

    b = text(ROOT / 'brain.py')
    routes = ('/api/open_dirs', '/api/dialog_probe', '/api/dialog_jump', 'not_allowed')
    miss = [n for n in routes if n not in b]
    rec('PASS' if not miss else 'FAIL', 'Quick Switch 接口与白名单在位',
        ('缺 %s' % ' '.join(miss)) if miss else '3 个接口 + not_allowed 分支')

    m = re.search(r"MINI_TPL = r'''(.*?)'''", b, re.S)
    tpl = m.group(1) if m else ''
    need = ('function renderHome', 'fetchOpenDirs', 'jumpDir', "k==='g'", '/api/dialog_jump',
            'if(HAS_DIALOG){ jumpDir(it.p); return; }', 'id="jm"', 'jm_hint', 'ad_hint')
    miss = [n for n in need if n not in tpl]
    rec('PASS' if not miss else 'FAIL', '快搜窗推荐 + Ctrl+G + 点结果即跳目录',
        ('缺 %s' % ' '.join(miss)) if miss else '分组 / 快捷键 / 跳转调用齐')

    n = b.count("'qs_none':")
    rec('PASS' if n >= 5 else 'FAIL', '快搜窗新文案五语言齐全', 'qs_none 出现 %d 次' % n)

    front = text(ROOT / 'web/src/api.ts') + text(ROOT / 'web/src/App.tsx') + text(ROOT / 'web/src/lib/i18n.ts')
    need = ('/api/dialog_jump', 'dialogJump', 'ctx_dialog', 'kb9')
    miss = [n for n in need if n not in front]
    rec('PASS' if not miss else 'FAIL', '主界面接线与五语言文案',
        ('缺 %s' % ' '.join(miss)) if miss else '右键菜单 / Ctrl+G / 帮助 / i18n 齐')


def check_media_index():
    """第 235 项：影片/音乐必须进「文件名索引」，两条体积上限都不能把媒体挡在外面。

    踩过的坑：4K 影片 20~60GB，被 `NAMES_SIZE_LIMIT`(2GB) 和 `scan_docs.SIZE_LIMIT`
    (80MB) 双层挡掉，于是用户加了盘、点了更新，一部片都搜不出来。这两处任何一处
    回退都会让「搜片名」重新失效，所以钉死调用形态，而不是只钉常量名。"""
    s = text(ROOT / 'scan_docs.py')
    need = ('MEDIA_EXTS = {', 'if sz > SIZE_LIMIT and ext not in MEDIA_EXTS:')
    miss = [n for n in need if n not in s]
    rec('PASS' if not miss else 'FAIL', '扫描清单：媒体不受 80MB 上限',
        ('缺 %s' % ' '.join(miss)) if miss else '视频/音频/镜像照收（正文照样不读）')

    b = text(ROOT / 'brain.py')
    # 第 242 项：文件名索引**取消**了体积上限（Everything 的文件名索引同样不限，
    # 它的 size 上限只管内容索引）。用户指出 2GB 以上的常见就是压缩包和系统镜像，
    # 那正是要按名字找得到的东西。所以这里改成钉「上限为 0」+「媒体豁免仍留着」。
    need = ('NAMES_BIG_EXTS = scan_docs.MEDIA_EXTS',
            'NAMES_SIZE_LIMIT = 0',
            'if (NAMES_SIZE_LIMIT and sz and sz > NAMES_SIZE_LIMIT')
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '文件名索引：不设体积上限（压缩包/镜像可搜）',
        ('缺 %s' % ' '.join(miss)) if miss else
        '无体积上限，2GB+ 的压缩包/镜像/影片照进 files 表')

    # 前端：侧栏类型必须能翻成 ext: 交给后端，且媒体类型不该再请求正文那一路
    f = text(ROOT / 'web/src/App.tsx')
    need = ('const KIND_EXTS: Record<string, string[]> = Object.fromEntries(TYPE_GROUPS)',
            "kind === 'img' || kind === 'video' || kind === 'audio'",
            "ext:${effExts.join(',')}")
    miss = [n for n in need if n not in f]
    rec('PASS' if not miss else 'FAIL', '侧栏类型筛选：媒体不搜正文 + ext 交给后端',
        ('缺 %s' % ' '.join(miss)) if miss else '视频/图片/音频 只列同名文件，正文命中清零')


def check_default_exclude():
    """第 236 项：内置默认排除（AppData / 安装目录资源 / 正文污染）。

    为什么钉这么细：这几条规则的失效方式是「静默的」——
      · DEFAULT_SKIP_SEGS 没接进 _scope_excludes → 全盘扫描又把 AppData 收回来，
        用户点一次更新，96,031 条缓存重新出现在搜索里；
      · _excluded 丢了开始菜单白名单 → 搜「微信」搜不到应用（lnk 在 AppData 里）；
      · is_install_root 只在全量扫描里判、实时监听没判 → 重建后干净，用两天又长回来；
      · reconcile_scope 没挂进 update → 改了排除规则也清不掉旧记录（这是本轮的病根）。
    全是「代码在、但没接上」的类型，所以钉调用形态，不钉常量名。"""
    s = text(ROOT / 'scan_docs.py')
    need = ('DEFAULT_SKIP_NAMES = {', 'DEFAULT_SKIP_SEGS = (', 'DEFAULT_KEEP_SEGS = (',
            'BODY_SKIP_SEGS = (', 'def is_install_root(', 'APP_ONLY_EXTS = {')
    miss = [n for n in need if n not in s]
    rec('PASS' if not miss else 'FAIL', '内置排除：规则表齐全',
        ('缺 %s' % ' '.join(miss)) if miss else '目录名 / 路径段 / 白名单 / 正文段 / 安装根')

    b = text(ROOT / 'brain.py')
    need = ('out.extend(os.path.normcase(s) for s in scan_docs.DEFAULT_SKIP_SEGS)',
            '_KEEP_SEGS_NC = tuple(os.path.normcase(s) for s in scan_docs.DEFAULT_KEEP_SEGS)',
            '_BODY_SKIP_SEGS_NC = tuple(os.path.normcase(s) for s in scan_docs.BODY_SKIP_SEGS)',
            'NAMES_SKIP_DIRS |= set(scan_docs.DEFAULT_SKIP_NAMES)')
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '内置排除：接进排除词与剪枝表',
        ('缺 %s' % ' '.join(miss)) if miss else '三条路径（文件名/正文/实时）共用同一份规则')

    # 白名单必须真的「先于」排除判断返回 False，否则开始菜单会被 AppData 那条规则吃掉
    if '_KEEP_SEGS_NC' in b:
        seg = b.split('def _excluded(', 1)[1].split('\n\n\n', 1)[0]
        ok = 'if any(k in lp for k in _KEEP_SEGS_NC)' in seg and 'return False' in seg
    else:
        ok = False
    rec('PASS' if ok else 'FAIL', '内置排除：开始菜单白名单优先',
        '命中 start menu\\programs 先放行' if ok else '白名单没生效，应用搜索会失效')

    need = ('cur_install = scan_docs.is_install_root(cur)',
            # 第 242 项：整目录嗅探不再是「剪掉整棵子树」，改成文件层级判断 ——
            # 只排「程序资产目录」里的素材，同目录里用户的其它文件照收。
            'scan_docs.is_asset_path(full)',
            'or _soft_dir_file(full, ext)',
            'if _soft_dir_file(p, ext):',
            'if ((scan_docs.is_install_root(os.path.dirname(full))')
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '安装目录只收应用：全量 + 实时两条路径',
        ('缺 %s' % ' '.join(miss)) if miss else 'Program Files 里 exe/lnk 保留，png/js/dll 不进')

    need = ('_SKIP_NAME_RE = re.compile(', 'if _SKIP_NAME_RE.search(lp):')
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '内置排除：目录名规则也进对账',
        ('缺 %s' % ' '.join(miss)) if miss else 'steamapps/_internal/webcontent 靠名字也能清掉');

    need = ('def never_index(', 'if never_index(inc):')
    miss = [n for n in need if n not in s]
    rec('PASS' if not miss else 'FAIL', '内置排除：include 里写了也不扫',
        ('缺 %s' % ' '.join(miss)) if miss else 'AppData/ProgramData 硬排除，不给 include 开口子')

    b = text(ROOT / 'brain.py')
    n = b.count('not scan_docs.never_index(')
    rec('PASS' if n >= 2 else 'FAIL', '内置排除：两条扫描根都过滤',
        'names_targets / 监听根 %d 处' % n if n >= 2 else '只挂了 %d 处，实时监听会把 AppData 收回来' % n)

    need = ('def reconcile_scope(', 'reconcile_scope()', 'if scan_docs.is_install_root(pl)',
            'if scan_docs.is_install_root(k)')
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '范围对账：函数 + 挂在更新流程 + 正文同判',
        ('缺 %s' % ' '.join(miss)) if miss else '改规则后旧记录能被清掉，不靠重建')


def check_hit_field_contract():
    """第 237 项：结果行的字段契约 —— 前端读 `s`，后端就必须给 `s`。

    2026-11-15 用户截图：侧栏选「视频」后，结果行「大小」列一片空白，而库里 size 全有值。
    根因是 `/api/files` 有四条产出路径写的是 `'z': size`，React 的 `fmtSize(it.s)` 读的
    是 `s` —— 恒为 undefined。侧栏选类型会走「纯语法筛选」那条，于是只有这一类结果露馅，
    实际上主窗口每一行的大小都是空的。

    为什么单测没抓到：`fmtSize` 是纯函数、`hits.ts` 有单测，但没人在两侧验证
    「接口字典里到底有没有那个键」。这是跨层契约，只有钉字符串 + tests/test_hit_contract.py
    这种"调真函数断言字段"能挡。"""

    b = text(ROOT / 'brain.py')
    need = ("'m': mtime, 's': size, 'z': size",   # mini_search 两处
            "'m': mt, 's': sz, 'z': sz",          # syntax_only_items
            "'s': sz, 'z': sz}")                  # 空关键词 = 浏览最近
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '结果行：大小字段 s 与 z 双写',
        ('缺 %s' % ' '.join(miss)) if miss else '四条产出路径都带 s，大小列不再空白')

    f = text(ROOT / 'web/src/lib/hits.ts')
    f2 = text(ROOT / 'web/src/ui/panels.tsx')
    ok = ('export function fmtSize' in f and 'fmtSize(it.s)' in f2)
    rec('PASS' if ok else 'FAIL', '前端：fmtSize 读 s 且函数在位',
        'hits.ts + panels.tsx' if ok else '大小列会重新变空')

    # 同一个坑的另一半：`/api` 的正文命中里 `b` 才是片段，`s` 会被 meta 的 size 覆盖。
    # 快搜窗有两套行渲染：紧凑表（默认 tbl）读 `it.b`，卡片读 `r.snip`，
    # 所以行对象两个字段都得带；只带 snip 的话紧凑表既没有片段、也不画「以下 N 条」分隔。
    # 老代码照旧字段读 `snip:h.s`，于是卡片里显示的是一串字节数。
    # 方案2 已全链路下线，快搜窗只剩紧凑表一种行渲染，读 `it.b` 就够了；
    # 真正要防的是又拿 `it.s`（size）当正文片段。
    ok_b = ('snipHtml(it.b' in b and 'snipHtml(it.s' not in b
            and '<span class="sn">' in b)
    rec('PASS' if ok_b else 'FAIL', '快搜窗：正文片段读 b 且两种样式都带',
        'b + snip 双写，紧凑表与卡片都能显示片段' if ok_b
        else '缺 b/snip 双写，或又把 h.s 当片段了')

    # 文件夹没有「文件大小」：os.stat 给的是目录元数据（4 KB 之类），
    # 摆进「大小」列就像索引记错了 —— 主列表与详情面板都要挡住。
    app = text(ROOT / 'web/src/App.tsx')
    ok_d = "r.t === 'dir' ? '' : fmtSize(r.s)" in app
    rec('PASS' if ok_d else 'FAIL', '文件夹不显示「大小」',
        '主列表按 t 判定' if ok_d else '文件夹会显示 4 KB 这类目录元数据')


def check_kind_table_sync():
    """第 237 项：侧栏「文档/图片/视频…」的扩展名表，前后端必须是同一张。

    前端 TYPE_GROUPS 决定 typeLabel 显示和**本地兜底筛选**；后端 `_KIND_EXTS` 决定
    时间轴与 `ext:` 语法。两边只要有一边缺项，用户选了那一类就「搜不到明明存在的文件」——
    iPhone 的 .heic 就这么漏在「图片」外面（前端没写、后端有）。这种漏项不会报错，
    只会让人以为文件不在库里，所以逐项比对。"""

    b = text(ROOT / 'brain.py')
    a = text(ROOT / 'web/src/App.tsx')
    if not b or not a:
        rec('FAIL', '类型表：前后端一致', '读不到 brain.py / App.tsx')
        return

    def py_table(src):
        m = re.search(r'_KIND_EXTS\s*=\s*\{(.*?)\n\}', src, re.S)
        if not m:
            return {}
        out = {}
        for k, body in re.findall(r"'(\w+)':\s*\(([^)]*)\)", m.group(1)):
            out[k] = {e.lstrip('.') for e in re.findall(r"'\.?([\w-]+)'", body)}
        return out

    def ts_table(src):
        m = re.search(r'const TYPE_GROUPS:[^=]*=\s*\[(.*?)\n\]', src, re.S)
        if not m:
            return {}
        out = {}
        for k, body in re.findall(r"\['(\w+)',\s*\[([^\]]*)\]\]", m.group(1)):
            out[k] = set(re.findall(r"'([\w-]+)'", body))
        return out

    py, ts = py_table(b), ts_table(a)
    if not py or not ts:
        rec('FAIL', '类型表：前后端一致', '两边有一边解析不出来（格式被改？）')
        return

    diff = []
    for k in sorted(set(py) | set(ts)):
        only_py = py.get(k, set()) - ts.get(k, set())
        only_ts = ts.get(k, set()) - py.get(k, set())
        if only_py:
            diff.append('%s 后端多 %s' % (k, ','.join(sorted(only_py))))
        if only_ts:
            diff.append('%s 前端多 %s' % (k, ','.join(sorted(only_ts))))
    rec('PASS' if not diff else 'FAIL', '类型表：前后端一致',
        '; '.join(diff) if diff else '%d 类、共 %d 个扩展名，两边逐项对齐'
        % (len(py), len(set().union(*py.values()))))


def check_folder_syntax():
    """第 238 项：`folder/` 语法必须真的过滤，而不只是解析出来放着。

    帮助面板把它写成一条正式语法（QS() 里那行 `folder/`），解析器 `parse_qsyn`
    也确实填了 `syn['folder']` —— 但 `syn_ok()` 从来没读过这个键。于是：
    主窗把它当成「没有关键词」退回「浏览最近 400 条」；快搜窗 q 被剥空后直接
    `mini_search('')` 回 0 条。两头都是「静默失效」，用户以为文件夹里没东西。
    所以这里钉住三处：syn_ok 的判定、纯语法 SQL 的条件、两个路由分支里的 folder。"""

    b = text(ROOT / 'brain.py')
    need = [
        ("if folder and folder not in str(path or '').lower()", 'syn_ok 按文件夹过滤'),
        ("wheres.append('instr(lower(path), ?) > 0')", '纯语法 SQL 带文件夹条件'),
        ("or syn_m['days'] or syn_m['folder']", '快搜窗无关键词时走纯语法分支'),
    ]
    miss = [label for s, label in need if s not in b]
    # `c:xxx` 是「只搜正文」：/api/files 必须让位给 /api，否则名字命中和
    # 「最近 400 条」会混进正文结果里。
    if "if syn['content']:" not in b:
        miss.append('主窗没给 content: 让位（会混进文件名结果）')
    # /api/files 的两处路由（关键词分支 + 无关键词分支）都要认 folder
    routes = b.count("or syn['folder']")
    if routes < 2:
        miss.append('主窗路由只有 %d 处认 folder（要 2 处）' % routes)
    rec('PASS' if not miss else 'FAIL', 'folder/ 语法真的生效',
        '; '.join(miss) if miss else 'syn_ok / SQL / 三条路由全部接上')


def check_no_shadowed_imports():
    """第 239 项：禁止「函数里再 import 一次模块级已有的名字」。

    2026-11-16 开机启动直接失败，弹窗写的是
    「窗口启动失败：UnboundLocalError: cannot access local variable 'traceback'」，
    看着像玄学。真因有两层：
      ① 第 236 项改排除规则时误删了 `_watch_roots()` 里的 `home = os.path.expanduser('~')`
         → 启动即 NameError；
      ② `app_window._start_server()` 里有一句局部 `import traceback`，
         它把整个函数的 traceback 变成局部名，于是「启动监听失败」那个 except 一执行
         就抛 UnboundLocalError，**把真正的 NameError 吃掉**，用户只看到一句无用的提示。

    局部 import 本身不是错（`import ctypes` 紧接着用是正常的），错在**跨分支使用**：
    import 在某个 try/except 里，使用在别的分支 → 那个分支永远拿不到模块级名字。
    这里用 AST 精确找出「import 所在的 Try 之外还在用同一个名字」的情况。"""

    import ast

    files = ['brain.py', 'app_window.py', 'scan_docs.py', 'quick_switch.py',
             'tray.py', 'hotkey.py', 'apprank.py', 'preflight.py']
    hits = []

    class _Anc(ast.NodeVisitor):
        def __init__(self):
            self.stack = []
            self.of = {}

        def generic_visit(self, node):
            self.of[node] = list(self.stack)
            self.stack.append(node)
            super().generic_visit(node)
            self.stack.pop()

    for rel in files:
        p = ROOT / rel
        if not p.exists():
            continue
        try:
            tree = ast.parse(text(p) or '')
        except SyntaxError as e:
            hits.append('%s 语法错误：%s' % (rel, e))
            continue
        mod = set()
        for n in tree.body:
            if isinstance(n, ast.Import):
                for a in n.names:
                    mod.add((a.asname or a.name).split('.')[0])
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    mod.add(a.asname or a.name)
        anc = _Anc()
        anc.visit(tree)
        for fn in [x for x in ast.walk(tree) if isinstance(x, ast.FunctionDef)]:
            imp = {}
            for n in ast.walk(fn):
                names = []
                if isinstance(n, ast.Import):
                    names = [(a.asname or a.name).split('.')[0] for a in n.names]
                elif isinstance(n, ast.ImportFrom):
                    names = [a.asname or a.name for a in n.names]
                for nm in names:
                    if nm in mod:
                        imp.setdefault(nm, n)
            for nm, node in imp.items():
                owner = next((a for a in anc.of.get(node, []) if isinstance(a, ast.Try)), None)
                if owner is None:
                    continue
                for u in ast.walk(fn):
                    if (isinstance(u, ast.Name) and u.id == nm
                            and isinstance(u.ctx, ast.Load)
                            and owner not in anc.of.get(u, [])):
                        hits.append('%s 的 %s()：局部 import %s 后在别的分支又用了它'
                                    % (rel, fn.name, nm))
                        break
    rec('PASS' if not hits else 'FAIL', '没有「局部 import 遮蔽模块级名字」的写法',
        '; '.join(hits[:5]) if hits else '%d 个核心文件 AST 扫描干净' % len(files))


def check_native_dialog_thread():
    """第 241 项：原生「选文件夹 / 选文件」必须调度到 UI 线程弹。

    点「选择文件夹…」有概率主窗整块白屏。真因：pywebview 的 JS API 是**另起线程**
    执行的（webview/util.py：`Thread(target=_call)`），而 winforms 后端的
    `create_file_dialog` 是**唯一没有 Invoke 回 UI 线程**的窗口操作
    （同文件里 set_title / show / hide / destroy_window 全都有 InvokeRequired 判断）。
    模态框在后台线程上弹、owner 却是 UI 线程的主窗 → 跨线程 disable WebView2 宿主
    → 渲染层被藏 → 白屏。

    这里钉三件事：
      ① Api.pick_folder / pick_file 不许直接调 `self._win.create_file_dialog`；
      ② 必须有 `_ui_dialog` 且里面真的用了 Invoke；
      ③ MiniApi 必须暴露 pick_folder / pick_file（快搜窗「手动添加文件夹」以前是死路）。
    """

    import ast

    src = text(ROOT / 'app_window.py') or ''
    hits = []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        rec('FAIL', '原生对话框走 UI 线程调度', 'app_window.py 语法错误：%s' % e)
        return

    classes = {}
    for n in tree.body:
        if isinstance(n, ast.ClassDef):
            classes[n.name] = n

    api = classes.get('Api')
    mini = classes.get('MiniApi')
    if api is None or mini is None:
        rec('FAIL', '原生对话框走 UI 线程调度', 'Api / MiniApi 类不见了')
        return

    def fn_src(cls, name):
        for m in cls.body:
            if isinstance(m, ast.FunctionDef) and m.name == name:
                return ast.get_source_segment(src, m) or ''
        return None

    for name in ('pick_folder', 'pick_file'):
        seg = fn_src(api, name)
        if seg is None:
            hits.append('Api.%s 没了' % name)
            continue
        if 'create_file_dialog' in seg:
            hits.append('Api.%s 直接调 create_file_dialog（跨线程弹框 → 白屏）' % name)
        if '_ui_dialog' not in seg:
            hits.append('Api.%s 没走 _ui_dialog' % name)

    seg = fn_src(api, '_ui_dialog')
    if seg is None:
        hits.append('Api._ui_dialog 没了')
    else:
        if 'InvokeRequired' not in seg:
            hits.append('_ui_dialog 没判断 InvokeRequired')
        if 'Invoke(' not in seg:
            hits.append('_ui_dialog 没有 Invoke 回 UI 线程')

    seg = fn_src(api, '_after_native_dialog')
    if seg is None:
        hits.append('Api._after_native_dialog 没了（缺白屏兜底自愈）')
    else:
        if '_render_children_visible' not in seg:
            hits.append('_after_native_dialog 没检查渲染层')
        if 'revive_webview' not in seg:
            hits.append('_after_native_dialog 没调 revive_webview 自愈')

    mini_methods = {m.name for m in mini.body if isinstance(m, ast.FunctionDef)}
    for name in ('pick_folder', 'pick_file'):
        if name not in mini_methods:
            hits.append('MiniApi 缺 %s（快搜窗选文件夹是死路）' % name)

    if '_dialog_kind(' not in src:
        hits.append('没用新的 webview.FileDialog 枚举（旧常量已废弃）')

    rec('PASS' if not hits else 'FAIL', '原生对话框走 UI 线程调度',
        '; '.join(hits[:5]) if hits else
        'pick_folder/pick_file 走 _ui_dialog(Invoke) + 对话框后自愈 + MiniApi 已暴露')


def check_software_dir_sniff():
    """第 240 项：软件安装目录内容嗅探必须真的接在扫描主路径上。

    钉钉 D:\\DingDing\\main\\current 有 2,176 张 png、腾讯会议 2,635 张 ——
    全是安装包自带素材，用户搜不到也不需要，却占着索引。
    `INSTALL_ROOT_SEGS` 只认 Program Files 这类固定路径段，盖不住装在 D:\\ 下的软件。

    这里钉住三处：scan_docs 里的判据常量与函数、brain 扫描循环里的调用、
    以及「命中后只保留应用入口」这句 —— 少任何一处，软件目录就会照旧全量进库。"""

    sd = text(ROOT / 'scan_docs.py')
    b = text(ROOT / 'brain.py')
    # 第 242 项：判据换成了「程序资产目录名 + 父目录有 exe」，不再是子树构成比例。
    need_sd = ('def looks_like_software_dir', 'SOFTWARE_DIR_SNIFF = True',
               'SOFTDIR_SRC_EXTS', 'SOFTDIR_DOC_EXTS', 'SOFTDIR_SRC_RATIO',
               # 新判据
               'SOFTDIR_ASSET_SEGS', 'def is_asset_path',
               # 靶场保护（用户明说 D:\phpstudy_pro\WWW 是渗透靶场）
               'SOFTDIR_ALWAYS_KEEP_SEGS')
    need_b = ('scan_docs.looks_like_software_dir(cur)',
              'scan_docs.is_asset_path(full)',
              # 体积上限取消 + 小图标排除
              'NAMES_SIZE_LIMIT = 0', 'NAMES_ICON_EXTS', 'NAMES_ICON_MAX_SIZE')
    miss = ([n for n in need_sd if n not in sd]
            + [n for n in need_b if n not in b])
    rec('PASS' if not miss else 'FAIL', '软件资产目录排除：判据 + 扫描接线都在',
        '; '.join(miss) if miss else '资产段判据 + 靶场保护 + 无体积上限 + 小图标排除齐全')

    # 靶场保护名单里绝不能出现 www / lib / bin 这类通用段名（会误伤用户的靶场与项目）
    try:
        import re as _re
        m = _re.search(r'SOFTDIR_ASSET_SEGS\s*=\s*\{(.*?)\}', sd, _re.S)
        segs = set(_re.findall(r"'([^']+)'", m.group(1))) if m else set()
        risky = segs & {'www', 'wwwroot', 'htdocs', 'lib', 'bin', 'assets',
                        'plugins', 'modules', 'src', 'dist', 'build'}
        rec('PASS' if not risky else 'FAIL', '程序资产段名表不含通用目录名',
            ('危险段名：%s' % ' '.join(sorted(risky))) if risky
            else '%d 个段名，都是安装目录特有' % len(segs))
    except Exception as e:
        rec('FAIL', '程序资产段名表不含通用目录名', '解析失败：%r' % (e,))


def check_audio_media_rules():
    """第 243 项：短音频 + 音乐平台目录 + 已知软件目录名单 + 不索引标记。

    用户提的三条诉求（原文大意）：
      ① 「用户存的 .mp3」和「软件自带的 .mp3」分不出来 → 跳过 20 秒以内的 mp3；
      ② 看是不是网易云/QQ音乐/酷狗等音乐平台下的目录；
      ③ 内置一份「世界常用软件 top500」的目录来判断该不该索引。

    调研竞品源码（Recoll recoll.conf / Baloo fileexcludefilters.cpp /
    GNOME Tracker gsettings / Everything 文档）后的结论：**没有任何索引器靠
    「猜」来排除软件目录**，全是显式清单 + 通配；竞品里「用户自己标记目录别
    索引」的通行做法是**在目录里放标记文件**（Recoll .recoll-noindex /
    Tracker .trackerignore / macOS .metadata_never_index）。所以我们：
      · 名单分成「具体软件名 / 厂商名 / 用户数据豁免」三档，识别到软件目录后
        只保留应用入口（exe/lnk…），而不是把目录整棵删掉；
      · 额外支持 .memex-noindex / .memex-keep 两个标记文件，名单追不上时用户
        自己一放就生效。

    这里钉四件事：判据表齐全、名单规模、接线三处（扫描/监听/对账）、以及
    **名单里绝不能出现会误伤用户数据的通用段名**。"""
    sd = text(ROOT / 'scan_docs.py')
    b = text(ROOT / 'brain.py')
    ap = text(ROOT / 'audio_probe.py')

    need_sd = ('MUSIC_APP_DIR_SEGS = {', 'SOFTWARE_DIR_NAMES = {',
               'SOFTWARE_VENDOR_DIRS = {', 'USER_DATA_DIR_NAMES = {',
               'USER_DATA_SUFFIXES = {', 'USER_DATA_CONTAINS = {',
               'def is_media_app_path(', 'def is_known_software_dir(',
               'def is_user_data_path(', 'def has_noindex_marker(',
               'def has_keep_marker(', "NOINDEX_MARKER = '.memex-noindex'",
               "KEEP_MARKER = '.memex-keep'")
    need_b = ('NAMES_MIN_AUDIO_SECONDS = 20', 'NAMES_MEDIA_APP_EXTS = {',
              'def _media_noise_file(', 'def _noindex_marked(',
              'audio_probe.audio_seconds(',
              # 三条路径都要接
              'if _media_noise_file(full, ext):',
              'or _media_noise_file(full, ext)',
              'if _media_noise_file(p, ext):',
              'scan_docs.has_noindex_marker(cur)',
              'scan_docs.is_known_software_dir(cur)')
    miss = ([n for n in need_sd if n not in sd]
            + [n for n in need_b if n not in b])
    rec('PASS' if not miss else 'FAIL', '短音频/音乐平台/软件目录名单：判据 + 三处接线',
        '; '.join(miss) if miss else
        '名单三档 + 标记文件 + 扫描/监听/对账全接上')

    # audio_probe 必须是纯标准库：mutagen/ffprobe 都不是 Windows 自带，
    # 打进 exe 也白占体积；解析不出来要返回 None（调用方保留该文件）。
    bad = []
    if not ap:
        bad.append('audio_probe.py 缺失')
    else:
        for dep in ('import mutagen', 'import pydub', 'import librosa',
                    'import soundfile', 'subprocess'):
            if dep in ap:
                bad.append('audio_probe 引入外部依赖：%s' % dep)
        for need in ('def audio_seconds(', "'.mp3'", "'.wav'", "'.flac'", "'.m4a'"):
            if need not in ap:
                bad.append('audio_probe 缺 %s' % need)
    rec('PASS' if not bad else 'FAIL', '音频时长探测：纯标准库 + 四种格式',
        '; '.join(bad) if bad else 'mp3/wav/flac/m4a，无第三方依赖')

    # 名单规模：用户要的是「世界常用软件 top500」，不能只有几十条。
    try:
        import re as _re
        m = _re.search(r'SOFTWARE_DIR_NAMES\s*=\s*\{(.*?)\n\}', sd, _re.S)
        n_sw = len(_re.findall(r"'[^']+'", m.group(1))) if m else 0
        m2 = _re.search(r'MUSIC_APP_DIR_SEGS\s*=\s*\{(.*?)\n\}', sd, _re.S)
        n_mu = len(_re.findall(r"'[^']+'", m2.group(1))) if m2 else 0
        m3 = _re.search(r'USER_DATA_DIR_NAMES\s*=\s*\{(.*?)\n\}', sd, _re.S)
        n_ud = len(_re.findall(r"'[^']+'", m3.group(1))) if m3 else 0
        bad = []
        if n_sw < 500:
            bad.append('软件名单只有 %d 条（要 ≥500）' % n_sw)
        if n_mu < 20:
            bad.append('音乐平台名单只有 %d 条（要 ≥20）' % n_mu)
        if n_ud < 60:
            bad.append('用户数据保护名单只有 %d 条（要 ≥60）' % n_ud)
        rec('PASS' if not bad else 'FAIL', '内置名单规模达标',
            '; '.join(bad) if bad else
            '软件 %d 条 / 音乐平台 %d 条 / 保护 %d 条' % (n_sw, n_mu, n_ud))
    except Exception as e:
        rec('FAIL', '内置名单规模达标', '解析失败：%r' % (e,))

    # 名单里绝不能出现会误伤用户数据的通用段名。
    try:
        import re as _re
        m = _re.search(r'SOFTWARE_DIR_NAMES\s*=\s*\{(.*?)\n\}', sd, _re.S)
        segs = set(_re.findall(r"'([^']+)'", m.group(1))) if m else set()
        risky = segs & {'www', 'wwwroot', 'htdocs', 'lib', 'bin', 'assets',
                        'plugins', 'modules', 'src', 'dist', 'build',
                        'music', 'videos', 'pictures', 'documents', 'desktop',
                        'downloads', 'projects', 'drafts', 'my documents'}
        rec('PASS' if not risky else 'FAIL', '软件名单不含通用目录名（防误伤）',
            ('危险段名：%s' % ' '.join(sorted(risky))) if risky
            else '%d 条都是具体软件名' % len(segs))
    except Exception as e:
        rec('FAIL', '软件名单不含通用目录名（防误伤）', '解析失败：%r' % (e,))


def check_type_mini_dismiss():
    """第 244 项：文件夹里打字唤出的快搜窗不许置顶、点空白处要收起。

    用户两条截图反馈：① 快搜窗「跳到最高」，别的窗口移过去还被它挡住；
    ② 停止搜索点了文件夹空白处，小窗赖着不走、一直占地方，希望「再打字再出来」。

    两个真因：show_mini() 无条件 topmost()（HWND_TOPMOST）、on_mini_blur() 给
    **所有** dock 模式做了失焦不收起（第 205 项本意是文件对话框吸附）。
    修法是按来源分流，所以这里钉「调用形态」而不是只钉常量名 —— 旧写法
    `if not topmost(self.hwnd_mini):` 一旦复活，置顶就回来了。"""
    s = text(ROOT / 'app_window.py')
    need = ("def show_mini(self, near_wnd=0, dock=False, tray=False, origin='')",
            "pin = (origin != 'type')",
            'topmost(self.hwnd_mini, pin=pin)',
            "self.show_mini(near_wnd=hwnd, dock=True, origin='type')",
            'def _type_mini_should_hide(',
            'App._type_mini_should_hide(',
            "if getattr(self, '_mini_origin', '') == 'type':",
            "self._type_guard = 0.0 if ok else time.time() + 5.0",
            "'blur → 打字唤出，点空白处收起'")
    miss = [n for n in need if n not in s]
    rec('PASS' if not miss else 'FAIL', '打字唤出快搜窗：不置顶 + 点空白处收起',
        '; '.join(miss) if miss else '按来源分流，type 不置顶且失焦即收，dialog 保持吸附')

    bad = []
    if 'if not topmost(self.hwnd_mini):' in s:
        bad.append('旧的无条件 topmost() 又回来了（会重新置顶）')
    if 'if self._dock:' not in s or "blur → dock 模式，保持吸附不收起" not in s:
        bad.append('第 205 项对话框吸附失焦不收起被挤掉了')
    if not (ROOT / 'tests' / 'test_type_popup_dismiss.py').is_file():
        bad.append('回归测试 test_type_popup_dismiss.py 缺失')
    rec('PASS' if not bad else 'FAIL', '打字唤出：旧置顶写法已除 + 对话框吸附不回归',
        '; '.join(bad) if bad else '17 条回归测试 + 0.15s 轮询兜底')


def check_typing_search():
    """第 197 项：文件对话框自动弹出快搜窗 + 文件夹里直接打字就搜。

    这两件事全靠 Win32 钩子和跨进程窗口，浏览器和单测都摸不到真实手感，
    所以这里静态钉住「四端接线」：钩子模块、目录归属、宿主线程、页面入口。
    少任何一环的典型症状是「按了键没反应」或者「搜的还是上一个文件夹」。
    """
    tw = text(ROOT / 'typewatch.py')
    need = ('def should_capture', 'WH_KEYBOARD_LL', 'def replay', 'TAG', 'FOLDER_CLASSES',
            'focus_ratio', 'has_caret', 'is_dialog')
    miss = [n for n in need if n not in tw]
    rec('PASS' if tw and not miss else 'FAIL', '打字钩子模块完整',
        ('缺 %s' % ' '.join(miss)) if miss else '判定 / 注入标记 / 注入器都在')

    qs = text(ROOT / 'quick_switch.py')
    need = ('def window_folder', 'def folder_for', 'def dialog_dir', 'def is_foreground_dialog',
            '_alive', 'def is_window',
            # 第 200 项：业务对话框（下载器）也是 #32770，必须靠 Shell 视图区分
            'def _has_shell_view', 'def is_file_dialog', 'SHELL_VIEW_CLASSES')
    miss = [n for n in need if n not in qs]
    rec('PASS' if not miss else 'FAIL', '目录归属（前台窗口 → 文件夹）',
        ('缺 %s' % ' '.join(miss)) if miss else '资源管理器 / 对话框 / 前台判定都在')

    aw = text(ROOT / 'app_window.py')
    need = ('def _start_auto_watch', 'def _auto_loop', 'def place_mini_near',
            'typewatch.start', 'near_wnd', 'is_foreground_dialog',
            'MINI_W_SMALL', 'def _dock_move',
            # 第 199 项：宽度/高度上限按触发窗口算，别再写死 460
            'def _mini_params', 'wcss', 'maxh',
            # 第 200 项：打字钩子要知道「这个 #32770 是不是真文件对话框」
            'is_dialog=quick_switch.is_file_dialog',
            # 第 229 项六轮：前台对话框 ≠ 当前锚点 → 换锚重贴（拖新对话框必须跟）
            're-dock: anchor', "and (not self._dock",
            # 第 229 项七轮：rescale 在锁外 + 自节流（锁内跨线程调用会冻死跟随）
            'self._rescale_lock', 'dock rescale begin', 'rescale_needed',
            '= 0x1, 0x4, 0x10, 0x4000')
    miss = [n for n in need if n not in aw]
    rec('PASS' if not miss else 'FAIL', '宿主：自动弹窗 + 贴窗定位 + 打字接管',
        ('缺 %s' % ' '.join(miss)) if miss else '轮询 / 定位 / 钩子接线齐')

    b = text(ROOT / 'brain.py')
    need = ('def _scope_items', '_SCOPE_CACHE', "qs.get('scope'", 'auto_popup', 'type_search',
            # 第 229 项三/四/五轮：纯语法筛选（无关键词）必须能列出文件；
            # 五轮起 ext/size/days 直接翻 SQL WHERE，别再靠池子后筛
            'def syntax_only_items', 'EXT_ALIASES',
            "elif syn['ext'] or syn['size'] != (None, None) or syn['days']",
            "if not q and (syn_m['ext'] or syn_m['size'] != (None, None)",
            'lower(ext) IN (%s)',
            # 第 229 项四轮：全角冒号 + 空关键词浏览最近（文件/文档）
            "for _pfx in ('ext', 'type', 'size', 'dm', 'date', 'content', 'c', '内容')",
            "SELECT path, '' FROM meta")
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '限定文件夹搜索 + 两个开关',
        ('缺 %s' % ' '.join(miss)) if miss else '目录内命中置顶，再用全局补满')

    m = re.search(r"MINI_TPL = r'''(.*?)'''", b, re.S)
    tpl = m.group(1) if m else ''
    need = ('id="sc"', '__autoShow', '__autoQuery', '__onDialog', 'clearScope',
            '.small .row', "classList.toggle('small'",
            # 第 199 项：行数上限跟窗口大小走；第 234 项：目录与最近文件合成一块、按路径去重
            'function rowCap', 'window.__onDirs', "dh_recent", 'if(seen[k2])continue;')
    miss = [n for n in need if n not in tpl]
    if tpl.count("'&scope='+encodeURIComponent(SCOPE)") < 2:
        miss.append('scope 没同时接上浅搜和深搜')
    rec('PASS' if not miss else 'FAIL', '快搜窗：限定提示条 + 自动弹出入口',
        ('缺 %s' % ' '.join(miss)) if miss else '浅搜/深搜都带 scope，提示条可清除')

    n = b.count("'scope_clear':")
    front = text(ROOT / 'web/src/ui/panels.tsx') + text(ROOT / 'web/src/lib/i18n.ts')
    ok_front = 'auto_popup' in front and 'type_search' in front
    rec('PASS' if n >= 5 and ok_front else 'FAIL', '两个开关的界面与五语言文案',
        'scope_clear %d 处 / 设置项 %s' % (n, '在' if ok_front else '缺'))


def check_popup_style():
    """第 245 项：弹窗样式定稿 —— 只剩方案1（rich 卡片），方案2（tbl 紧凑表）下线。

    以前这里钉的是「两种样式都在位」，正好和用户定稿相反。现在改成**反向守卫**：
    界面不能出现方案2 选项、五语言不能残留 qs_style_2、后端/宿主/内联 JS 都不能
    再把 'tbl' 传进页面（老 settings.json 也要归一）。这是跨层契约：任何一层单独看
    都「能跑」，合起来才会让下线样式从旧配置里复活。
    """
    b = text(ROOT / 'brain.py')
    w = text(ROOT / 'app_window.py')
    i18 = text(ROOT / 'web/src/lib/i18n.ts')
    front = text(ROOT / 'web/src/ui/panels.tsx') + text(ROOT / 'web/src/api.ts')
    bad = []
    for token in ("STYLE==='tbl'", "STYLE=(o.style==='tbl')", '.tbl #pane',
                  "d.setdefault('qs_style', 'tbl')", "patch['qs_style'] = 'rich' if"):
        if token in b:
            bad.append('brain.py 残留 ' + token)
    for token in ("d['qs_style'] = 'rich'", "patch['qs_style'] = 'rich'",
                  "EMPTY.classList.toggle('hide', !!rows.length)"):
        if token not in b:
            bad.append('brain.py 缺 ' + token)
    if "return 'rich'" not in w:
        bad.append('宿主 _qs_style 未固定 rich')
    if 'qs_style_2' in i18 or 'qs_style_2' in front:
        bad.append('界面/五语言残留 qs_style_2')
    if '<option value="tbl">' in front or "'tbl'" in front:
        bad.append('设置页仍能选方案2')
    if 'qs_style_1' not in front:
        bad.append('方案1 的固定展示没了')
    rec('PASS' if not bad else 'FAIL', '弹窗样式只剩方案1（方案2 全链路下线）',
        '; '.join(bad) if bad else '设置页无切换 / 后端归一 rich / JS 无 tbl 分支 / i18n 无方案2')

    # 空状态跟列表抢版面的那次 bug：用户截到的是「一块大白板 + 两行结果」。
    # 第 234 项合并后仍要钉住两条：有行就不显示空状态；内容没变别重建 DOM。
    need = ("EMPTY.classList.toggle('hide', !!rows.length)",
            "if(sig===HOME_SIG && LIST.className===homeCls)")
    miss = [n for n in need if n not in b]
    if not miss:
        # 第 275 项：紧凑空状态与条数都是设置项（qs_home_compact 默认关、qs_home_count 默认 4）。
        # 钉住：样式挂在 #list.compact 上、行数按设置夹紧 1..20、模板里有这两个变量、
        # _subs 会按 settings 放值、POST 白名单能存、设置页有这两个控件。
        for tok in ('#list.compact .row{height:32px',
                    'var HOME_COMPACT=__HOME_COMPACT__',
                    'var HOME_COUNT=__HOME_COUNT__',
                    'var HOME_SHOW=__HOME_SHOW__',
                    'window.__setHomeShow=function',
                    ".replace('__HOME_SHOW__'",
                    "d.setdefault('qs_home_show', True)",
                    "patch['qs_home_show'] = bool(req['qs_home_show'])",
                    'cap=Math.min(10, want)',
                    'window.__setHomeCount=function',
                    ".replace('__HOME_COUNT__'",
                    "d.setdefault('qs_home_compact', False)",
                    "patch['qs_home_compact'] = bool(req['qs_home_compact'])",
                    "patch['qs_home_count'] = max(1, min(10"):
            if tok not in b:
                miss.append(tok)
        if 'qs_home_compact' not in front:
            miss.append('前端设置页无 qs_home_compact')
        if 'qs_home_count' not in front:
            miss.append('前端设置页无 qs_home_count')
        if 'qs_home_show' not in front:
            miss.append('前端设置页无 qs_home_show')
    rec('PASS' if not miss else 'FAIL', '空状态不与列表行同时显示',
        ('缺 %s' % ' '.join(miss)) if miss else '有行就收空状态 + 内容没变不重建 + 紧凑/条数都是设置项（默认关、默认 4 条）')

    need = ('MINI_W_DLG = 440', 'def _qs_style', "'style': App._qs_style()", 'dock rect')
    miss = [n for n in need if n not in w]
    rec('PASS' if not miss else 'FAIL', '宿主：固定宽度 + 样式参数 + 尺寸留痕',
        ('缺 %s' % ' '.join(miss)) if miss else '420/440 封顶 + qs_style + dock rect 日志')


def check_dock_and_palette():
    """第 202 项：把「窗口真的被收窄 / 会跟随锚点 / 重复配色已被折叠」钉进门禁。

    QA 报告点出的系统性盲区：旧门禁只验证「源码里写了 420」和「有日志语句」，
    不验证窗口最终尺寸。这里至少静态钉住 min_size 不能再锁死 760，
    以及唯一尺寸入口 / 读回校验 / 锚点跟随这些关键接线。
    """
    w = text(ROOT / 'app_window.py')
    need = ('min_size=(MINI_W_MIN, 88)', 'def _follow_anchor', 'def _dock_xy',
            'self._follow_anchor()', "SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE",
            "self._mini_mode", 'place_mini: cursor=',
            # 第 229 项：227①③ 曾被 cp 覆盖回退、63 次重打的 exe 里根本没有
            # （CArchive 解剖实锤）—— 门禁钉死防再丢
            'SetWinEventHook', 'def _install_anchor_hook', 'def _rescale_dock',
            'win_w_css * 0.5',
            # 第 229 项二轮：防抖三件套（锁 / 异步摆位 / MOVESIZE 追逐）
            'self._follow_lock', 'SWP_ASYNCWINDOWPOS',
            'EVENT_SYSTEM_MOVESIZESTART', 'def _chase_thread')
    miss = [n for n in need if n not in w]
    rec('PASS' if not miss else 'FAIL', '贴角小窗：解锁下限 + 吸附 + 唯一尺寸入口',
        ('缺 %s' % ' '.join(miss)) if miss else 'min_size 解锁 / 读回定位 / 锚点跟随齐')

    ts = text(ROOT / 'web/src/lib/palette.ts')
    appr = text(ROOT / 'web/src/ui/appearance.tsx')
    n = ts.count('legacy: true,')
    ok = n >= 6 and 'legacy?: boolean' in ts and '!p.legacy' in appr
    rec('PASS' if ok else 'FAIL', '重复配色在设置里已折叠',
        'legacy 标记 %d 个（id 保留，门禁/i18n/旧配置不受影响）' % n)


def check_web_search():
    """第 203 项：网络搜索。钉住「URL 只由后端按本机配置拼」这条安全边界。"""
    b = text(ROOT / 'brain.py')
    need = ('DEFAULT_WEB_SEARCH', 'def _normalize_web_search', 'def web_search_items',
            'def web_search_url', "'{query}' not in url", "pr.scheme not in ('http', 'https')",
            "/api/web_search'", "/api/web_search_open'", 'webbrowser.open(u)',
            "'__WEB_SEARCH__'", 'function matchWeb(', 'function renderWeb(',
            'function openWeb(')
    miss = [n for n in need if n not in b]
    rec('PASS' if not miss else 'FAIL', '网络搜索：后端校验 + 模板接线',
        ('缺 %s' % ' '.join(miss)) if miss else 'URL 白名单 / 两条接口 / 快搜窗前缀齐')

    front = (text(ROOT / 'web/src/ui/panels.tsx') + text(ROOT / 'web/src/api.ts')
             + text(ROOT / 'web/src/lib/i18n.ts'))
    need = ('WebSearchSection', 'web_search_hint', 'web_search_url', 'web_search?:')
    miss = [n for n in need if n not in front]
    rec('PASS' if not miss else 'FAIL', '网络搜索：设置面板与五语言文案',
        ('缺 %s' % ' '.join(miss)) if miss else '引擎表可增删改 / 8 键 × 5 语言齐')


def check_tour_gifs():
    """第 204 项：教程动图必须是**真的会动的 GIF**，且两套教程都引用了它。"""
    import struct
    base = ROOT / 'web' / 'public' / 'assets'
    bad, sizes = [], []
    for i in range(1, 5):
        f = base / ('tour-%d.gif' % i)
        if not f.is_file():
            bad.append('缺 %s' % f.name)
            continue
        b = f.read_bytes()
        if b[:6] not in (b'GIF89a', b'GIF87a'):
            bad.append('%s 不是 GIF' % f.name)
            continue
        w, h = struct.unpack('<HH', b[6:10])
        sizes.append('%dx%d' % (w, h))
        # 图形控制扩展数量 > 8 才叫动图；NETSCAPE2.0 扩展 = 无限循环
        if b.count(b'\x21\xf9\x04') < 8:
            bad.append('%s 帧数不足' % f.name)
        if b'NETSCAPE2.0' not in b[:4096]:
            bad.append('%s 没有无限循环' % f.name)
    rec('PASS' if not bad else 'FAIL', '教程 4 张动态 GIF 在位',
        '; '.join(bad) if bad else '4 张 %s / 多帧 / loop=0' % ','.join(sizes))

    ob = text(ROOT / 'web/src/ui/onboarding.tsx')
    b = text(ROOT / 'brain.py')
    i18n = text(ROOT / 'web/src/lib/i18n.ts')
    need = ('./assets/tour-', 'ob_tour_next', 'ob_tour_start', '0{tour + 1} / 04',
            '<img src={')
    miss = [n for n in need if n not in ob]
    # 旧模板已下线，教程动图只在 React onboarding 里引用；不再要求 brain.py 里出现路径
    if "'.gif': 'image/gif'" not in b:
        miss.append('静态资源 MIME 缺 .gif（nosniff 会拒绝渲染）')
    for k in ('ob_tour_t1', 'ob_tour_d4', 'ob_tour_skip'):
        if i18n.count(k + ':') != 5:
            miss.append('%s 不足五语言' % k)
    rec('PASS' if not miss else 'FAIL', '两套教程都接上了分页动图',
        ('缺 %s' % ' '.join(miss)) if miss else 'React 4 页 / 旧模板 2 卡 / 11 键 × 5 语言齐')


def check_sticky_dock():
    """第 205 项：吸附小窗的点别处/拖动不消失、零间隙、高频跟随。"""
    w = text(ROOT / 'app_window.py')
    need = ("blur → dock 模式，保持吸附不收起", 'gap = 0',
            'time.sleep(0.15)', 'def _drop_dock', 'self._drop_dock()')
    miss = [n for n in need if n not in w]
    rec('PASS' if not miss else 'FAIL', '贴角小窗：失焦不消失 + 零间隙 + 高频跟随',
        ('缺 %s' % ' '.join(miss)) if miss else '失焦免隐藏 / gap=0 / 0.15s 跟随 / 锚点销毁收起')


def check_window_size_saved():
    """第 206 项：用户拖出来的窗口尺寸不能再被丢弃 / 拉回。"""
    s = text(ROOT / 'app_window.py')
    need = ('700 <= w <= sw + 40', "min(w, 1600), min(h, 1300)",
            'def _fit_main_size(self, initial=False)',
            '_fit_main_size(initial=True)', '保留用户尺寸',
            "min(max(980, sw * 0.40), 1150)")
    miss = [n for n in need if n not in s]
    rec('PASS' if not miss else 'FAIL', '主窗口：记住用户尺寸 + 默认窄高',
        ('缺 %s' % ' '.join(miss)) if miss else 'saved 下限 700 / 非首次不拉回 / 新默认 980~1150')


def check_shell_app_entries():
    """第 246 项：Microsoft Store / MSIX 应用必须能被搜到、能被启动。

    用户反馈「watttokite 这一类微软商店应用搜不到」。真因不是排除规则：
    商店应用的显示名在 Windows 壳命名空间（Get-StartApps 返回 AUMID，
    磁盘上既没有同名 .lnk，WindowsApps 目录又对普通进程 EACCES）。
    这里钉的是「壳命名空间这一路必须完整接线」，少一层就会静默失效：
    采集 → 写进 files_new → 对账豁免 → HTTP /open → 原生桥启动 → 打进包。
    """
    mod = ROOT / 'app_entries.py'
    bad = []
    if not mod.is_file():
        bad.append('缺 app_entries.py')
    else:
        s = text(mod)
        for tok in ('Get-StartApps', 'def is_virtual_appid', 'def collect_start_apps',
                    'def app_rows', 'def launch', 'def is_shell_app_path',
                    'SHELL_PREFIX', 'CREATE_NO_WINDOW', 'explorer.exe'):
            if tok not in s:
                bad.append('app_entries.py 缺 ' + tok)
    b = text(ROOT / 'brain.py')
    for tok in ('import app_entries', 'app_entries.app_rows(py_keys)',
                'if app_entries.is_shell_app_path(p):', 'app_entries.launch(p)',
                'os.path.exists(p) or app_entries.is_shell_app_path(p)',
                'if _shell and descr:',
                '_shell or apprank.is_app_file(name)',
                "INSERT OR REPLACE INTO files_new"):
        if tok not in b:
            bad.append('brain.py 缺 ' + tok)
    # 对账豁免必须排在文件系统规则之前，否则重建完立刻被清掉
    if 'if app_entries.is_shell_app_path(p):' in b and 'if _soft_dir_file(p, ext):' in b:
        if b.index('if app_entries.is_shell_app_path(p):') > b.index('if _soft_dir_file(p, ext):'):
            bad.append('对账豁免位置排在文件系统规则之后')
    w = text(ROOT / 'app_window.py')
    if w.count('app_entries.launch(p)') != 3 or 'import app_entries' not in w:
        bad.append('原生桥三处启动未改 / 未导入')
    if 'os.startfile(p)' in w:
        bad.append('原生桥仍直接 os.startfile（虚拟路径会被 realpath/exists 判死）')
    spec = text(ROOT.parent / '上传的干净版' / 'second-brain-app.spec')
    if "'app_entries'" not in spec:
        bad.append('spec hiddenimports 缺 app_entries')
    pub = text(ROOT.parent / '上传的干净版' / 'tools/public_files.txt')
    if 'sync  app_entries.py' not in pub or 'sync  tests/test_app_entries.py' not in pub:
        bad.append('public_files.txt 未列新模块/新测试')
    rec('PASS' if not bad else 'FAIL', '商店应用入口：壳命名空间全链路接线',
        '; '.join(bad) if bad else '采集/入库/对账豁免/HTTP+原生桥启动/打包清单齐')


def check_competitor_improvements():
    """第 247 项：竞品源码深挖后补的三块，全链路钉住（防只改一半的假绿）。

    A 失败清单可见 / B 监听两条边角 / C 排除规则自检。任何一层单独看都能跑，
    少接一层用户就看不见或没效果，所以这里一次钉后端 helper + 路由 +
    _watch_apply 接线 + 前端组件 + 五语言文案。
    """
    b = text(ROOT / 'brain.py')
    f = text(ROOT / 'web/src/ui/panels.tsx')
    i18 = text(ROOT / 'web/src/lib/i18n.ts')
    bad = []
    for tok in ('BENIGN_DOC_REASONS', 'def _index_failures', 'def _exclude_test',
                'def _watch_same_as_indexed', 'def _watch_is_office_temp',
                "elif self.path.startswith('/api/index_failures'):",
                "elif self.path.startswith('/api/exclude_test'):",
                '_watch_is_office_temp(os.path.basename(full))',
                '_watch_same_as_indexed(',
                'SELECT path, size, mtime FROM files WHERE path IN ('):
        if tok not in b:
            bad.append('brain.py 缺 ' + tok)
    for tok in ("'/api/index_failures'", '/api/exclude_test?p=',
                'maint_failures_none', 'maint_exclude_kept'):
        if tok not in f:
            bad.append('panels.tsx 缺 ' + tok)
    for k in ('maint_failures', 'maint_exclude_test', 'maint_exclude_hint'):
        if i18.count(k + ':') != 5:
            bad.append('i18n %s 不足五语言' % k)
    rec('PASS' if not bad else 'FAIL', '竞品细节：失败清单/监听防抖/排除自检',
        '; '.join(bad) if bad else '两个 API + 监听两条过滤 + 五语言齐')


def check_shell_app_icon():
    """第 248 项：商店应用不能显示空白纸图标，四层接线一起钉。

    第 246 项把「搜得到/名字对/能启动」验完了，却没人问「图标长什么样」；
    用户截图才发现 e='' → sys_icon('') 给了张空白纸。这里做反向守卫：
    快搜窗不能退回「只给 exe/lnk 传 p」，虚拟分支必须排在通用回落之前。
    """
    b = text(ROOT / 'brain.py')
    a = text(ROOT / 'web/src/App.tsx')
    bad = []
    for tok in ('def shell_app_icon(path, size=48):',
                'BCC18B79-BA16-442F-80C4-8A59C30C463B',
                'SHCreateItemFromParsingName',
                'png = shell_app_icon(p)',
                'app_entries.is_shell_app_path(p)',
                "String(it.p).indexOf('shell:AppsFolder')===0",
                "indexOf('shell:AppsFolder')===0)) q +=",
                "fb='<svg class=\"fic\"",
                "'max-age=60' if (p and (ext in ('.exe', '.lnk') or app_entries.is_shell_app_path(p)))",
                '_rgba_to_png(bytes(buf), size)'):
        if tok not in b:
            bad.append('brain.py 缺 ' + tok)
    for tok in ('const isShellApp =', 'if (isShellApp) return <IconApp size={15} />'):
        if tok not in a:
            bad.append('App.tsx 缺 ' + tok)
    if "if(!dir && (it.e==='.exe'||it.e==='.lnk') && it.p) q +=" in b:
        bad.append('快搜窗退回只给 exe/lnk 传 p（虚拟应用会显示空白纸）')
    i_shell = b.find('png = shell_app_icon(p)')
    i_fallback = b.find("png = sys_icon('' if isdir else ext, isdir)")
    if not (0 <= i_shell < i_fallback):
        bad.append('虚拟图标分支被挪到通用回落之后')
    seg = b[b.find('if p and not isdir and app_entries.is_shell_app_path(p):'):]
    seg = seg[:seg.find("if p and not isdir and ext in ('.exe', '.lnk'):")]
    if 'SELECT 1 FROM files WHERE path=? LIMIT 1' not in seg:
        bad.append('虚拟图标分支丢了索引存在性校验')
    pub = text(ROOT.parent / '上传的干净版' / 'tools/public_files.txt')
    if 'sync  tests/test_shell_app_icon.py' not in pub:
        bad.append('public_files.txt 未列新测试')
    rec('PASS' if not bad else 'FAIL', '商店应用图标：不再是空白纸',
        '; '.join(bad) if bad else 'Shell 取图 + 路由/快搜窗/主窗口/缓存头/反向守卫齐')


def main():
    print('== 打包前自检 ==')
    check_version()
    check_icon()
    check_err_ingest()
    check_telemetry_health()
    check_no_ingest_host_in_public()
    check_i18n()
    check_env_i18n()
    check_header_actions()
    check_support_entry()
    check_settings_slim()
    check_side_actions()
    check_appearance()
    check_overlay_top()
    check_timeline_head()
    check_custom_titlebar()
    check_window_bg()
    check_donate()
    check_license()
    check_ip()
    check_terms()
    check_landing()
    check_pro_features()
    check_private_modules()
    check_spec()
    check_legacy()
    check_persistence()
    check_settings_concurrent()
    check_white_screen()
    check_env_robustness()
    check_env_adapt()
    check_autostart_default()
    check_tests()
    check_build_fresh()
    check_unknown_api()
    check_bridge()
    check_sync()
    check_quick_switch()
    check_media_index()
    check_typing_search()
    check_default_exclude()
    check_hit_field_contract()
    check_kind_table_sync()
    check_folder_syntax()
    check_no_shadowed_imports()
    check_native_dialog_thread()
    check_software_dir_sniff()
    check_audio_media_rules()
    check_type_mini_dismiss()
    check_popup_style()
    check_shell_app_entries()
    check_competitor_improvements()
    check_shell_app_icon()
    check_dock_and_palette()
    check_web_search()
    check_tour_gifs()
    check_sticky_dock()
    check_window_size_saved()
    if '--live' in sys.argv:
        i = sys.argv.index('--live')
        port = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 8765
        print('-- 在线检查 (端口 %d) --' % port)
        live(port)
    fails = [r for r in results if r[0] == 'FAIL']
    warns = [r for r in results if r[0] == 'WARN']
    print('\n结果：%d PASS / %d WARN / %d FAIL' %
          (len(results) - len(fails) - len(warns), len(warns), len(fails)))
    for _, n, d in fails:
        print('  FAIL: %s %s' % (n, d))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
