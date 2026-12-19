"""Site icon lookup for bookmarks.

Icons are fetched once from the bookmarked site itself (root favicon or
apple-touch-icon) and cached on disk. The renderer only requests same-origin
`/library/bookmarks/{id}/icon` URLs, which keeps the app CSP intact.
"""
from __future__ import annotations

import hashlib
import ipaddress
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from app.shared.config import settings

_MAX_BYTES = 512 * 1024
_MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"\x00\x00\x01\x00", "image/x-icon"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF8", "image/gif"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"<svg", "image/svg+xml"),
)
_ICON_PATHS = ("/favicon.ico", "/apple-touch-icon.png")
_NEGATIVE_TTL_SEC = 600
_MAX_FETCHES = 8

_guard = threading.Lock()
_host_locks: dict[tuple[str, str], threading.Lock] = {}
_negative: dict[tuple[str, str], float] = {}
_fetch_slots = threading.BoundedSemaphore(_MAX_FETCHES)


def _state_key(host: str) -> tuple[str, str]:
    # 缓存文件位于 db 所在目录；测试/切换数据根时不要把失败状态串库。
    return (str(Path(settings.db_path).parent), host)


def clear_lookup_state() -> None:
    """测试/切换数据根时清空进程内负缓存与单飞锁。"""
    with _guard:
        _negative.clear()
        _host_locks.clear()


def _cache_dir() -> Path:
    root = Path(settings.db_path).parent / "bookmark-icons"
    root.mkdir(parents=True, exist_ok=True)
    return root


def cache_path(host: str) -> Path:
    digest = hashlib.sha256(host.lower().encode("utf-8")).hexdigest()
    return _cache_dir() / f"{digest}.bin"


def media_type(data: bytes) -> str | None:
    head = data[:64].lstrip()
    for magic, media_type in _MAGIC:
        if head.startswith(magic):
            return media_type
    return None


def _is_public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return False
    for info in infos:
        address = info[4][0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        if not ip.is_global:
            return False
    return bool(infos)


def _fetch_remote(host: str) -> bytes | None:
    if not host or not _is_public_host(host):
        return None
    for path in _ICON_PATHS:
        request = urllib.request.Request(
            f"https://{host}{path}",
            headers={"User-Agent": "SourceManager/1.0 (+local bookmark icons)"},
        )
        try:
            with urllib.request.urlopen(request, timeout=4) as response:
                if response.status != 200:
                    continue
                data = response.read(_MAX_BYTES + 1)
        except (urllib.error.URLError, TimeoutError, OSError):
            continue
        if data and len(data) <= _MAX_BYTES and media_type(data) is not None:
            return data
    return None


def load_icon(host: str) -> tuple[bytes, str] | None:
    """Return cached icon bytes + media type, fetching and caching on first use.

    Every bookmark card asks for its icon. A large import has hundreds of them;
    hundreds of simultaneous remote favicon downloads used to saturate the HTTP
    connection pool and make unrelated requests (e.g. batch-delete) hit the 10s
    client timeout. Serialize per host, cap concurrent network fetches, and
    remember "no icon" hosts briefly so repeated cards do not retry.
    """
    host = (host or "").strip().lower()
    if not host:
        return None
    key = _state_key(host)
    with _guard:
        lock = _host_locks.setdefault(key, threading.Lock())
        if _negative.get(key, 0.0) > time.monotonic():
            return None
    with lock:
        with _guard:
            if _negative.get(key, 0.0) > time.monotonic():
                return None
        path = cache_path(host)
        if path.is_file():
            data = path.read_bytes()
            kind = media_type(data)
            if kind is not None:
                return data, kind
            path.unlink(missing_ok=True)
        with _fetch_slots:
            data = _fetch_remote(host)
        if data is None:
            with _guard:
                _negative[key] = time.monotonic() + _NEGATIVE_TTL_SEC
            return None
        kind = media_type(data)
        if kind is None:
            return None
        path.write_bytes(data)
        with _guard:
            _negative.pop(key, None)
        return data, kind
