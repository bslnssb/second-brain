#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""时序 / 重试参数集中表（复盘第 2 条「治标式改参数」）。

这条复盘点的是我们过去的惯性：用户报「有 5 秒白屏」，就去把 `sleep(1)` 改成
`sleep(3)`；用户报「偶尔唤不出来」，就把重试从 6 次改成 25 次。次数是加了，
但**为什么是这个数、加到什么时候算够、加够了还失败怎么办**，全在作者脑子里。

这个文件定三条规矩：

    1. 所有「等待 / 重试」的数字只在这里出现，并且必须带 `why`；
    2. 每个重试**必须有终点**，终点必须产生一条可检索的日志（见调用点）；
    3. 调大一个数之前，先回答「原值失败的真实原因是什么」——如果原因是
       竞态（比如第二实例比第一实例的监听器先起来），加大是正当的；如果是
       逻辑错（比如句柄建错地方），加大只是把错误推迟。

调用方一律 `from tuning import X` 或 `tuning.X`，不要再写字面量。
"""
from __future__ import annotations

# ---- 单实例激活：第一实例等第二实例的信号 ----------------------------------
# 第 524 项实测：开机自启 --silent 的首实例要 3~5 秒才把事件监听器建起来，
# 用户在这几秒里双击图标会「一闪就没」。25 × 0.4s = 10s 覆盖这段启动期。
# 为什么是 10 秒：冷启动 + 杀软扫描 + 8 万条索引加载的 P95 实测约 7.5 秒。
ACTIVATE_WAIT_TRIES = 25
ACTIVATE_GAP = 0.4

# SetEvent 发出后回读主窗可见性的次数。12 × 0.4s = 4.8s 足够 WebView2 完成一次
# 显示同步；超过就判定「事件机制没生效」，走 ShowWindow 兜底并记一条 always 日志。
ACTIVATE_VERIFY_TRIES = 12

# 监听器收到信号后连续补 show_main 的次数。启动期窗口可能还没建好，
# 8 × 0.4s 覆盖建窗时间；8 次仍不可见说明是真故障，必须记日志（不许静默）。
ACTIVATE_SETTLE_TRIES = 8

# ---- 页面加载 ---------------------------------------------------------------
# 等 WebView2 的 loaded 事件。30 秒是「正常机器肯定够」的线；
# 超时后如果渲染子窗还活着，再给 60 秒（机械盘 + 杀软扫描的 P99 实测约 78 秒）。
LOAD_WAIT_SECS = 30
LOAD_WAIT_EXTRA_SECS = 60

# ---- 双击 Alt 唤出后的聚焦重试 ---------------------------------------------
# 页面可能还在导航，focus_search() 会失败。24 × 0.15s = 3.6s。
DETAIL_FOCUS_TRIES = 24
DETAIL_FOCUS_GAP = 0.15

# ---- 后台预热 ---------------------------------------------------------------
# 启动后延迟这么久再预热 OCR / 截图遮罩，避开首屏争抢 IO。
PREWARM_DELAY_SECS = 2.0

# ---- show_main 并发 ---------------------------------------------------------
# 托盘三连点时后到的请求最多等这么久；等不到就丢弃并记日志（不堆线程）。
SHOW_LOCK_TIMEOUT_SECS = 3.0

# ---- 托盘悬停提示 -----------------------------------------------------------
TRAY_TIP_INTERVAL_SECS = 1.0

# ---- UI 卡死看门狗 ----------------------------------------------------------
# 只观测。主线程超过这么久没有消息泵心跳，记一条日志（不杀进程、不弹窗）。
UI_HANG_WARN_SECS = 8.0
UI_HANG_INTERVAL_SECS = 2.0

# ---- 提权重启接力 -----------------------------------------------------------
# 旧进程收尾（WebView2/DB）可能要十几秒，轮询等它真的没了再拉新实例。
RELAUNCH_WAIT_SECS = 60.0
RELAUNCH_POLL_GAP = 0.25
# 计划任务从 Running 变 Ready 有半拍延迟，/run 失败要重试。
RELAUNCH_TASK_RETRY = 20
RELAUNCH_TASK_GAP = 0.5
# 新实例是 --silent 起的，靠命名事件叫醒主窗，给它这么久把事件建好。
RELAUNCH_WAKE_SECS = 30.0
RELAUNCH_WAKE_GAP = 0.5


def describe():
    """给「深度体检」/交接文档用的一行摘要。"""
    return {
        'activate_wait': '%d×%.1fs' % (ACTIVATE_WAIT_TRIES, ACTIVATE_GAP),
        'activate_settle': '%d×%.1fs' % (ACTIVATE_SETTLE_TRIES, ACTIVATE_GAP),
        'load_wait': '%ds(+%ds)' % (LOAD_WAIT_SECS, LOAD_WAIT_EXTRA_SECS),
        'detail_focus': '%d×%.2fs' % (DETAIL_FOCUS_TRIES, DETAIL_FOCUS_GAP),
    }
