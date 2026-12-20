"""URL 安全校验（SSRF 防护）：拒绝非 HTTP(S) 与解析到私网的地址。

原属 download 应用（2026-10-07 下载功能移除，D-20261007-01），
scrape 的 OG/图片页面链接校验仍需要，迁至 shared 复用。
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from app.shared.errors import DownloadError


def validate_http_url(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        raise DownloadError("请填写地址", 400)
    lowered = text.lower()
    if lowered.startswith("magnet:"):
        raise DownloadError("仅支持 HTTP(S) 链接", 400)
    if lowered.startswith("file:"):
        raise DownloadError("不支持本地文件地址", 400)
    parsed = urlparse(text)
    if parsed.scheme not in ("http", "https"):
        raise DownloadError("仅支持 HTTP(S) 链接", 400)
    if parsed.username or parsed.password:
        raise DownloadError("地址不能包含账号信息", 400)
    host = (parsed.hostname or "").strip().rstrip(".")
    if not host:
        raise DownloadError("地址缺少主机名", 400)
    _assert_public_host(host)
    return text


def require_public_host(host: str) -> None:
    _assert_public_host(host)


def _assert_public_host(host: str) -> None:
    resolve_public_addresses(host)


def resolve_public_addresses(host: str) -> list[str]:
    """解析主机并校验**全部**地址都是公网；返回去重后的地址字符串。

    `validate_http_url` 只做请求前校验；真正建连的 transport（见
    `shared.utils.safe_http`）会再次调用本函数，并直接连接返回的 IP 字面量，
    避免校验与连接之间的 DNS rebinding（TOCTOU）。
    """
    text = (host or "").strip().rstrip(".")
    if not text:
        raise DownloadError("地址缺少主机名", 400)
    try:
        literal = ipaddress.ip_address(text)
    except ValueError:
        literal = None
    if literal is not None:
        if _blocked_ip(literal):
            raise DownloadError("不允许访问内网或本机地址", 400)
        return [str(literal)]
    try:
        infos = socket.getaddrinfo(text, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise DownloadError("无法解析主机", 400) from exc
    if not infos:
        raise DownloadError("无法解析主机", 400)
    addresses: list[str] = []
    for info in infos:
        packed = info[4][0]
        # IPv6 链路本地地址可能带 scope id（fe80::1%eth0），ipaddress 不接受
        ip = ipaddress.ip_address(packed.split("%", 1)[0])
        if _blocked_ip(ip):
            raise DownloadError("不允许访问内网或本机地址", 400)
        normalized = str(ip)
        if normalized not in addresses:
            addresses.append(normalized)
    if not addresses:
        raise DownloadError("无法解析主机", 400)
    return addresses


def _blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    # is_global 同时覆盖 private/loopback/link-local/reserved/unspecified 与
    # CGNAT(100.64/10)、基准测试段等 is_private 未覆盖的非公网地址。
    return not ip.is_global
