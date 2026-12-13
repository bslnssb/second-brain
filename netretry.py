# -*- coding: utf-8 -*-
"""第 571 项：统一的重试 + 退避。

为什么单开一个模块：以前重试是散着写的 —— 错误上报自己「先直连再走代理」，
更新检查发三个镜像、翻译各家失败后进冷却，AI 请求干脆不重试。同样是「网络抖了一下」，
在不同功能里表现完全不同：有的等两秒就好，有的一击即溃，有的把限流当成断网猛撞。

这里只回答一个问题：**这次失败，值不值得再试一次。**
- 值得：超时、连接被重置/中断、DNS 暂时失败、502/503/504 这类网关临时错。
- 不值得：401/403（密钥或权限不对）、404（地址写错）、429（对方在限流）——
  再试只会把用户的配额烧得更快，翻译那边的「冷却」机制才是对的解法。

调用方自己决定试几次、退避多久；测试可以注入 sleep，不真等。
"""
from __future__ import annotations

import random
import socket
import sys
import time
import urllib.error

# 网关类临时错误：这类再试一次常常就通了
RETRY_STATUS = (408, 425, 500, 502, 503, 504)
# 明确「别试了」的状态：密钥、权限、地址、限流
NO_RETRY_STATUS = (400, 401, 403, 404, 405, 422, 429)


def is_transient(exc, statuses=RETRY_STATUS):
    """这个异常是不是「再试一次可能就好」。"""
    if isinstance(exc, urllib.error.HTTPError):
        try:
            code = int(getattr(exc, 'code', 0) or 0)
        except Exception:
            code = 0
        return code in (statuses or ())
    if isinstance(exc, (TimeoutError, socket.timeout, ConnectionError,
                        ConnectionResetError, ConnectionAbortedError,
                        BrokenPipeError)):
        return True
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, 'reason', None)
        if isinstance(reason, (TimeoutError, socket.timeout, ConnectionError)):
            return True
        return isinstance(reason, OSError)
    if isinstance(exc, OSError):
        # Windows 的 WSAECONNRESET / WSAETIMEDOUT / WSAHOST_NOT_FOUND
        return getattr(exc, 'errno', None) in (10053, 10054, 10060, 11001, 10061)
    return False


def call(fn, attempts=3, base=0.5, factor=2.0, cap=4.0, jitter=0.2,
         retry_on=None, on_retry=None, sleep=time.sleep, label=''):
    """执行 fn()；瞬时失败按指数退避重试，其它异常原样抛出。

    attempts  总尝试次数（含第一次），<1 按 1 算
    base      第一次退避秒数；factor 逐次乘，cap 是上限
    jitter    随机抖动比例（0.2 = 0~20%），避免多线程同时醒来撞在一起
    retry_on  自定义判断；默认 is_transient
    on_retry  (第几次重试, 异常, 计划等待秒数) -> None，用来记日志
    sleep     注入点：测试传 lambda s: None 就不真等
    """
    n = max(1, int(attempts or 1))
    judge = retry_on or is_transient
    last = None
    for i in range(n):
        try:
            return fn()
        except Exception as e:
            last = e
            if i >= n - 1 or not _safe_judge(judge, e):
                raise
            delay = min(float(cap), float(base) * (float(factor) ** i))
            if jitter:
                delay += random.uniform(0.0, max(0.0, delay * float(jitter)))
            if on_retry is not None:
                try:
                    on_retry(i + 1, e, delay)
                except Exception as cb_err:
                    _note('[netretry] on_retry 回调出错：%r' % (cb_err,))
            try:
                sleep(delay)
            except Exception as sl_err:
                _note('[netretry] sleep 被中断，继续重试：%r' % (sl_err,))
    if last is not None:
        raise last


def _note(msg):
    """不依赖 logging 的观测点：打包成窗口程序时 stderr 可能为 None。"""
    try:
        if sys.stderr:
            sys.stderr.write(msg + '\n')
    except Exception:
        return


def _safe_judge(judge, exc):
    try:
        return bool(judge(exc))
    except Exception:
        return False
