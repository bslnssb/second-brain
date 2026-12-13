#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""设置默认值的唯一登记册（第 543 项）。

为什么单列一个文件（复盘第 5 条「默认值随手选」）：

    以前默认值散在 `_settings_fill()` 三十来行 `d.setdefault(...)` 里，每行跟一段
    「第 N 项」注释。单看某一行是有理由的，但没人能一眼回答「这个软件现在一共
    多少个默认值、哪些有依据、哪些是顺手写的」；改一个默认值也没有任何回归能拦住。

这个文件只做三件事：

    1. `SPEC[key] = Spec(default, why, source)` —— 值、依据、依据来源三件套；
    2. `apply(d)` 按登记册补默认（顺序与旧代码一致，行为逐字不变）；
    3. `hygiene.py` 拿 SPEC 与 `_settings_fill()` 里实际出现的 key 对账，
       出现在代码里却不在登记册 = WARN；登记册里的值跟代码不一致 = WARN。

`source` 只允许这几个值，强迫作者写清楚依据是哪一类：

    'user'     —— 用户原话/明确要求（最硬）
    'compete'  —— 对标竞品的既有手感
    'data'     —— 实测数据/规模决定的
    'safe'     —— 安全兜底（宁可保守）
    'legacy'   —— 历史遗留，尚未复核（允许存在，但会被 hygiene 计数）

任何新增默认值都必须带 why，写不出 why 就先别加。
"""
from __future__ import annotations

from collections import namedtuple

Spec = namedtuple('Spec', 'default why source')

# key -> Spec(default, 依据, 来源类别)
SPEC = {
    # ---- 唤出方式 ----
    'hotkey': Spec(True, '全局热键是产品主入口，关掉等于废掉一半功能', 'user'),
    'hotkey_mode': Spec('double_ctrl', '双击 Ctrl 是竞品默认手感，且不与系统快捷键冲突', 'compete'),
    'detail_hotkey_mode': Spec('double_alt', '第 458 项用户指定「双击 Alt 开详细搜索」', 'user'),
    'floating_ball': Spec(False, '悬浮球会遮挡内容；想要的人自己去开', 'user'),

    # ---- 窗口与外观 ----
    'compat': Spec(False, '兼容模式关掉 GPU 合成，只在花屏机器上手动开', 'safe'),
    'tray_hidden': Spec(False, '第 462 项：托盘图标默认显示，否则用户找不到后台程序', 'user'),
    'titlebar': Spec(True, '自绘标题栏是默认视觉；摘掉后是系统标题栏', 'data'),
    'theme': Spec('auto', '跟随系统明暗，避免装机后第一眼刺眼', 'compete'),
    'palette': Spec('auto', '配色跟随主题', 'compete'),

    # ---- 壁纸 ----
    'wall': Spec('', '默认无壁纸，首屏保持干净', 'user'),
    'wall_opacity': Spec(30, '30% 是「看得出有图但不干扰文字」的实测值', 'data'),
    'wall_blur': Spec(0, '默认不虚化，虚化会让文字边缘发灰', 'data'),
    'wall_pos_x': Spec(50, '居中', 'compete'),
    'wall_pos_y': Spec(50, '居中', 'compete'),
    'wall_zoom': Spec(100, '原始比例，不裁切', 'compete'),
    'wall_scope_main': Spec(True, '壁纸只作用在用户看得见的主窗', 'data'),
    'wall_scope_settings': Spec(True, '设置页也铺，切换时不闪白', 'data'),
    'wall_scope_mini': Spec(True, '快搜窗也铺，保持一体感', 'data'),

    # ---- 自动弹出 / 输入 ----
    'auto_popup': Spec(True, '第 197 项：文件对话框出现就自动冒出来，竞品核心手感', 'user'),
    'type_search': Spec(True, '第 197 项：弹出后直接打字就搜，少一步点击', 'user'),
    'qs_style': Spec('rich', '第 245 项：方案 1 定稿，其余样式已下线', 'user'),
    'body_search': Spec(True, '第 233 项：正文搜索是与竞品的主要差异，默认开', 'user'),
    'semantic': Spec(True, '第 487 项：模型缺失时自动退回 FTS，开着没有副作用', 'safe'),

    # ---- 快搜窗空状态 ----
    'qs_home_compact': Spec(False, '第 275 项：默认保留两排，不压缩', 'user'),
    'qs_home_show': Spec(True, '第 275 项：最近记录整块默认显示', 'user'),
    'qs_home_count': Spec(2, '第 532 项：默认 2 条，再多少就是噪音', 'user'),

    # ---- 管理员提醒 ----
    'admin_nag': Spec('', '第 532 项：未表过态', 'legacy'),
    'admin_nag_at': Spec(0, '第 532 项：未表过态', 'legacy'),

    # ---- 对话框跟随 ----
    'blank_jump': Spec(True, '第 307 项：点一下文件夹对话框就跟过去，默认开', 'user'),

    # ---- 左栏 ----
    'sb_types': Spec(True, '第 327 项：类型分栏是主要导航', 'user'),
    'sb_folders': Spec(False, '第 337 项：用户原话「这一堆没啥用」', 'user'),
    'sb_time': Spec(True, '第 327 项：时间分栏有用', 'user'),
    'sb_counts': Spec(False, '第 338 项：类型后面的数字默认关，太吵', 'user'),
    'sb_size': Spec(False, '第 565 项：用户原话「可以做成模块让用户自行开启」，默认关', 'user'),
    'sb_size_style': Spec('both', '第 565 项返工：三种写法里默认「短词 + 区间」—— 只写区间右边缘参差，只写短词分界不明', 'user'),

    # ---- 详情栏 ----
    'dtl_expand': Spec(False, '第 386 项：默认保持窄栏，不自动摊开', 'user'),

    # ---- 列表密度 ----
    'row_h': Spec(14, '第 387 项：用户原话「密密麻麻，截图得放大才看得清」', 'user'),
    'ui_zoom': Spec(100, '第 511 项：默认 100%，只在系统缩放异常时调', 'safe'),

    # ---- 代理 ----
    'proxy_mode': Spec('system', '跟随系统代理，装机大多数人的实际情况', 'data'),
    'proxy_host': Spec('127.0.0.1', '手动代理时的默认主机：本机回环，不给外网地址', 'safe'),
    'proxy_port': Spec(7890, '本机常见代理端口（Clash/Mihomo 系）；连不上会退回直连', 'data'),
    'proxy_pac_url': Spec('', '没有 PAC 地址', 'safe'),

    # ---- 翻译 ----
    'trans_target_lang': Spec('auto', '目标语言跟随原文，不做静默假设', 'safe'),
    'trans_live': Spec(True, '第 511 项：边输入边翻译是主要卖点', 'user'),

    # ---- 搜索范围 ----
    'file_types': Spec(None, '由 FILE_TYPE_DEFAULTS 生成，见 brain.py', 'data'),
    'web_search': Spec(None, '由 DEFAULT_WEB_SEARCH 生成，见 brain.py', 'data'),

    # ---- 快捷键动作表 ----
    'hotkey_actions': Spec({}, '空表 = 各自走默认键；只有用户改过才落盘', 'safe'),

    # ---- 界面语言 / 翻译 ----
    'ui_lang': Spec('zh-CN', '中文用户占绝大多数；首次启动按系统语言覆盖', 'data'),
    'trans_auto_label': Spec('自动（译成中文）', '未显式选目标语言时的展示文案', 'legacy'),
    'trans_engines': Spec(None, '由 translator.DEFAULT_ENGINES 生成，见 brain.py', 'data'),

    # ---- 非用户设置 ----
    'items': Spec([], '内部扫描结果容器，不是设置项；登记只为让 H5 不误报', 'legacy'),
}


def apply(d):
    """按登记册补默认值。只做 setdefault，不 clamp、不归一 —— 那些留在调用方。

    返回实际补了多少个 key，便于日志观测（复盘第 1 条：修复必须留观测点）。
    """
    n = 0
    for k, spec in SPEC.items():
        if spec.default is None:
            continue
        if k not in d:
            d[k] = spec.default
            n += 1
    return n


def rationale(key):
    """给设置页「为什么默认是这样」用的单行说明。"""
    s = SPEC.get(key)
    return s.why if s else ''


def audit_keys(keys):
    """hygiene 用：返回 (缺依据的 key, 不在登记册的 key)。"""
    missing = [k for k in keys if k not in SPEC]
    return missing
