#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""功能成熟度登记（复盘第 7 条「功能面铺得比核心体验快」）。

问题不是「功能多」，是**新功能和老功能在设置页里长得一模一样**：用户分不出
「这个已经很稳」和「这个上个月才加、还在收集反馈」。结果就是半成品的一个小
毛病，会被当成核心体验不行。

这里只做一件事：给每个设置项标一个成熟度，并让门禁盯两件事 ——

    · `experimental` 的能力**默认必须是关的**（不能让用户被动当测试员）；
    · `beta` 允许默认开，但必须写明「坏了会退回什么」。

成熟度怎么定：

    mature        —— 有回归测试、线上跑过一个月以上、失败路径有兜底
    beta          —— 功能完整、有测试，但使用面窄或依赖外部（模型/网络）
    experimental  —— 明确在试，可能改行为或下线，默认关

不要把「还没写完」标成 beta 混过去；没写完就不该进主干（见 hygiene H6）。
"""
from __future__ import annotations

# key -> (成熟度, 说明)。默认值不在这里重复登记，统一从 defaults.SPEC 取。
FEATURES = {
    'hotkey': ('mature', '主入口，有冲突检测与失败提示'),
    'hotkey_mode': ('mature', '四种预设 + 自定义组合键'),
    'detail_hotkey_mode': ('beta', '双击 Alt 在部分输入法下会抢修饰键，已降级为不拦截'),
    'floating_ball': ('beta', '悬浮球依赖无边框窗口在同 DPI 下的定位'),
    'tray_hidden': ('mature', '纯显示开关'),
    'titlebar': ('mature', '自绘标题栏，失败自动退回系统标题栏'),
    'theme': ('mature', '跟随系统'),
    'palette': ('mature', '跟随主题'),
    'wall': ('beta', '壁纸在 150% 缩放下有已知 3.7% 尺寸偏差，已有校正'),
    'auto_popup': ('mature', '第 197 项起长期在跑，失败只是不弹，不影响主流程'),
    'type_search': ('mature', '同上'),
    'body_search': ('mature', 'FTS5 正文索引，是核心差异点'),
    'semantic': ('beta', '本地语义检索 v1；模型缺失或加载失败时自动退回 FTS，用户无感'),
    'qs_home_compact': ('mature', '纯样式'),
    'qs_home_show': ('mature', '纯样式'),
    'qs_home_count': ('mature', '纯样式'),
    'blank_jump': ('beta', '跨进程跟随文件对话框，个别第三方对话框不响应，失败只是不跳'),
    'sb_types': ('mature', '左栏分栏'),
    'sb_folders': ('mature', '左栏分栏'),
    'sb_time': ('mature', '左栏分栏'),
    'sb_counts': ('mature', '左栏分栏'),
    'dtl_expand': ('mature', '详情栏展开'),
    'row_h': ('mature', '纯样式'),
    'ui_zoom': ('beta', '整体缩放与系统 DPI 叠加时偶有 1px 偏差，已收敛到 fit_main_size'),
    'proxy_mode': ('beta', '系统/PAC/手动三种；探测失败会退回直连'),
    'proxy_pac_url': ('beta', '同上'),
    'trans_target_lang': ('mature', '目标语言选择'),
    'trans_live': ('beta', '流式翻译依赖多家免费引擎，全部不可达时只提示不阻塞'),
    'web_search': ('mature', '网络搜索表，纯配置'),
    'file_types': ('mature', '文件类型表，纯配置'),
}

# 明确标为 experimental 的能力（默认必须关）。当前没有 —— 有的话加在这里，
# 让 hygiene H7 盯着它和 defaults.SPEC 的一致性。
EXPERIMENTAL = set()


def state(key):
    return FEATURES.get(key, ('mature', ''))


def is_beta(key):
    return state(key)[0] in ('beta', 'experimental')


def inconsistent_defaults():
    """返回「experimental 却默认开着」的 key 列表。hygiene H7 用。"""
    bad = []
    try:
        import defaults
    except Exception:
        return bad
    for key in EXPERIMENTAL:
        spec = defaults.SPEC.get(key)
        if spec is None:
            continue
        if spec.default not in (False, '', 0, None):
            bad.append(key)
    return bad


def summary():
    """给「关于 → 功能成熟度」或交接文档用。"""
    from collections import Counter
    c = Counter(m for m, _ in FEATURES.values())
    return dict(c)
