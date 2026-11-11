"""校验会由服务端主动访问的外部 URL，防止被用来访问内网（SSRF）。"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
from typing import Optional
from urllib.parse import urlparse

# 本机代理（Clash 等 fake-ip 模式）把所有域名解析到这两个测试保留段，真实目标由代理决定，无法在此校验
PROXY_FAKE_IP_NETS = (ipaddress.ip_network("198.18.0.0/15"), ipaddress.ip_network("2001:2::/48"))


async def check_public_http_url(url: str, *, allow_private: bool = False) -> Optional[str]:
    """合法时返回 None，否则返回面向用户的原因。

    只做解析时检查：目标服务的重定向和 DNS 重绑定不在覆盖范围内，公网部署仍应限制出站网络。
    """
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return "只支持 http/https 链接"
    if parsed.username or parsed.password:
        return "链接不能包含账号信息"
    if allow_private:
        return None
    try:
        port = parsed.port
    except ValueError:
        return "链接端口无效"
    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, parsed.hostname, port)
    except (socket.gaierror, UnicodeError, ValueError):
        return "无法解析链接的域名"
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if any(ip in net for net in PROXY_FAKE_IP_NETS):
            continue
        if not ip.is_global or ip.is_multicast:
            return "不允许访问内网或保留地址"
    return None
