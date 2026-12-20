"""公网 HTTP 客户端：把 DNS 校验与 TCP 连接绑定。

`validate_http_url` 的校验和 httpx 真正的连接是两次 DNS 解析，攻击者控制的域名
可以在两次之间改掉解析结果（DNS rebinding / TOCTOU）。这里提供一个
httpcore network backend：建连时重新解析、校验全部地址，然后**直接连接已校验的
IP 字面量**；TLS SNI 与 Host 头仍由 httpcore 按原主机名填写，证书校验不受影响。

限制：走 HTTP(S) 代理时目标域名由代理解析，本进程无法固定对端 IP。
`public_async_client` 保留系统/设置代理的既有行为（该模式下仍保留请求前的
`validate_http_url` 校验与调用方的逐跳重定向校验，但不提供连接级 IP 固定）。
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpcore
import httpx

from app.shared.utils.ssrf import resolve_public_addresses


class PinnedPublicNetworkBackend(httpcore.AsyncNetworkBackend):
    """连接前解析并校验全部地址，然后只连已校验的 IP 字面量。"""

    def __init__(self, inner: httpcore.AsyncNetworkBackend | None = None) -> None:
        self._inner = inner or httpcore.AnyIOBackend()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Any = None,
    ) -> httpcore.AsyncNetworkStream:
        addresses = await asyncio.to_thread(resolve_public_addresses, host)
        last_error: Exception | None = None
        for address in addresses:
            try:
                return await self._inner.connect_tcp(
                    address,
                    port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except httpcore.ConnectError as exc:
                # 一个地址连不上时再试下一个，但每个地址都来自同一次已校验的解析。
                last_error = exc
        raise last_error or httpcore.ConnectError("无法连接")

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options: Any = None,
    ) -> httpcore.AsyncNetworkStream:
        raise httpcore.ConnectError("不允许 Unix socket 连接")

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


def pinned_public_transport(**kwargs: Any) -> httpx.AsyncHTTPTransport:
    """返回只允许直连公网 IP 的 httpx transport（不走环境代理）。"""
    transport = httpx.AsyncHTTPTransport(trust_env=False, **kwargs)
    pool = getattr(transport, "_pool", None)
    if not isinstance(pool, httpcore.AsyncConnectionPool):
        # 当前锁定的 httpx 0.28.x 使用 AsyncConnectionPool；其他实现无法保证固定 IP。
        raise RuntimeError("当前 httpx 版本不支持公网连接固定")
    pool._network_backend = PinnedPublicNetworkBackend(pool._network_backend)
    return transport


def env_proxy_applies(url: str) -> bool:
    """该 URL 是否会被环境变量（HTTP_PROXY/NO_PROXY 等）的代理接管。"""
    try:
        from httpx._utils import URLPattern, get_environment_proxies
    except ImportError:  # pragma: no cover - httpx 内部结构变化
        return False
    try:
        target = httpx.URL(url)
    except Exception:
        return False
    for pattern, proxy in get_environment_proxies().items():
        if proxy and URLPattern(pattern).matches(target):
            return True
    return False


def public_async_client(
    *,
    url: str | None = None,
    timeout: Any = None,
    headers: Any = None,
    follow_redirects: bool = False,
    **kwargs: Any,
) -> httpx.AsyncClient:
    """构造直连公网的 httpx 客户端；若该 URL 走环境代理则保留原有代理行为。

    传入 `url` 用于判断代理是否适用于目标主机；不传则一律使用固定公网 IP 的
    transport（完全忽略环境代理）。
    """
    options: dict[str, Any] = {
        "timeout": timeout,
        "headers": headers,
        "follow_redirects": follow_redirects,
        **kwargs,
    }
    if url is not None and env_proxy_applies(url):
        # 代理会代替本进程解析目标域名，无法在 TCP 层固定目标 IP；保持缓存/代理兼容。
        return httpx.AsyncClient(**options)
    return httpx.AsyncClient(
        transport=pinned_public_transport(),
        trust_env=False,
        **options,
    )
