# -*- coding: utf-8 -*-
"""macOS 证书链兜底。

PyInstaller 打出来的 .app 用的是自带 OpenSSL，不会读 macOS 钥匙串，
默认证书路径又常指向构建机上的 Python.framework —— 到用户机器上就
CERTIFICATE_VERIFY_FAILED，所有 HTTPS 引擎（翻译 / 网搜 / 更新）全静默失败。

启动时把 certifi 的 cacert.pem 指给 OpenSSL；没装 certifi 就退到 macOS
自带的 /etc/ssl/cert.pem。必须在任何网络请求之前调用。
"""
from __future__ import annotations

import os
import sys


def install() -> str:
    if sys.platform != 'darwin':
        return ''
    ca = ''
    try:
        import certifi  # type: ignore
        ca = certifi.where()
    except Exception:
        ca = ''
    if not ca or not os.path.exists(ca):
        fallback = '/etc/ssl/cert.pem'
        ca = fallback if os.path.exists(fallback) else ''
    if ca:
        # setdefault：用户/系统已经显式指定证书时不要覆盖
        os.environ.setdefault('SSL_CERT_FILE', ca)
        os.environ.setdefault('REQUESTS_CA_BUNDLE', ca)
        os.environ.setdefault('CURL_CA_BUNDLE', ca)
    return ca
