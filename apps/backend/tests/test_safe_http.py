"""L-7：DNS 校验与 TCP 连接绑定，关闭 DNS rebinding（TOCTOU）窗口。"""

from __future__ import annotations

import asyncio
import socket
import unittest
from unittest.mock import patch

import httpcore

from app.shared.errors import DownloadError
from app.shared.utils.safe_http import (
    PinnedPublicNetworkBackend,
    pinned_public_transport,
    public_async_client,
)
from app.shared.utils.ssrf import resolve_public_addresses, validate_http_url


def _infos(*addresses: str) -> list[tuple]:
    return [
        (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, 0))
        for address in addresses
    ]


class _FakeStream:
    pass


class _FakeBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, fail_for: set[str] | None = None) -> None:
        self.calls: list[tuple[str, int]] = []
        self._fail_for = fail_for or set()

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        self.calls.append((host, port))
        if host in self._fail_for:
            raise httpcore.ConnectError("refused")
        return _FakeStream()

    async def connect_unix_socket(self, path, timeout=None, socket_options=None):
        raise AssertionError("unexpected unix socket")

    async def sleep(self, seconds: float) -> None:
        pass


class PinnedBackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_connects_to_validated_ip_not_hostname(self) -> None:
        inner = _FakeBackend()
        backend = PinnedPublicNetworkBackend(inner)
        with patch(
            "app.shared.utils.ssrf.socket.getaddrinfo",
            return_value=_infos("93.184.216.34"),
        ) as lookup:
            stream = await backend.connect_tcp("rebind.example", 443)
        self.assertIsInstance(stream, _FakeStream)
        self.assertEqual(inner.calls, [("93.184.216.34", 443)])
        self.assertEqual(lookup.call_count, 1)

    async def test_rejects_when_any_answer_is_non_public(self) -> None:
        inner = _FakeBackend()
        backend = PinnedPublicNetworkBackend(inner)
        with patch(
            "app.shared.utils.ssrf.socket.getaddrinfo",
            return_value=_infos("93.184.216.34", "10.0.0.5"),
        ):
            with self.assertRaises(DownloadError):
                await backend.connect_tcp("mixed.example", 443)
        self.assertEqual(inner.calls, [])

    async def test_rebinding_between_validation_and_connect_is_rejected(self) -> None:
        # 第一次（validate_http_url）解析到公网，第二次（真正建连）解析到回环
        answers = iter([_infos("93.184.216.34"), _infos("127.0.0.1")])
        inner = _FakeBackend()
        backend = PinnedPublicNetworkBackend(inner)
        with patch(
            "app.shared.utils.ssrf.socket.getaddrinfo",
            side_effect=lambda *args, **kwargs: next(answers),
        ):
            validate_http_url("https://rebind.example/poster.jpg")
            with self.assertRaises(DownloadError):
                await backend.connect_tcp("rebind.example", 443)
        self.assertEqual(inner.calls, [])

    async def test_falls_back_to_next_validated_address(self) -> None:
        inner = _FakeBackend(fail_for={"93.184.216.34"})
        backend = PinnedPublicNetworkBackend(inner)
        with patch(
            "app.shared.utils.ssrf.socket.getaddrinfo",
            return_value=_infos("93.184.216.34", "93.184.216.35"),
        ):
            stream = await backend.connect_tcp("multi.example", 443)
        self.assertIsInstance(stream, _FakeStream)
        self.assertEqual(
            inner.calls, [("93.184.216.34", 443), ("93.184.216.35", 443)]
        )

    async def test_private_literal_is_rejected_without_dns(self) -> None:
        backend = PinnedPublicNetworkBackend(_FakeBackend())
        with patch(
            "app.shared.utils.ssrf.socket.getaddrinfo",
            side_effect=AssertionError("literal must not hit DNS"),
        ):
            with self.assertRaises(DownloadError):
                await backend.connect_tcp("127.0.0.1", 80)

    async def test_unix_socket_is_refused(self) -> None:
        backend = PinnedPublicNetworkBackend(_FakeBackend())
        with self.assertRaises(httpcore.ConnectError):
            await backend.connect_unix_socket("/tmp/sock")

    async def test_pinned_transport_installs_guarded_backend(self) -> None:
        transport = pinned_public_transport()
        try:
            self.assertIsInstance(
                transport._pool._network_backend, PinnedPublicNetworkBackend
            )
        finally:
            await transport.aclose()

    async def test_connect_uses_resolved_ip_and_keeps_host_header(self) -> None:
        """本地服务器扮演“公网主机”：连接落在解析出的 IP，Host 仍是原域名。"""
        seen: dict[str, str] = {}

        async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            data = await reader.readuntil(b"\r\n\r\n")
            for line in data.decode("latin1").split("\r\n")[1:]:
                if line.lower().startswith("host:"):
                    seen["host"] = line.split(":", 1)[1].strip()
            writer.write(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n"
                b"Content-Length: 2\r\nConnection: close\r\n\r\nok"
            )
            await writer.drain()
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        try:
            with (
                # 仅本测试为了让本地服务器充当目标而放开回环；验证的是连接绑定机制
                patch("app.shared.utils.ssrf._blocked_ip", return_value=False),
                patch(
                    "app.shared.utils.ssrf.socket.getaddrinfo",
                    return_value=_infos("127.0.0.1"),
                ) as lookup,
                patch("app.shared.utils.safe_http.env_proxy_applies", return_value=False),
            ):
                async with public_async_client(
                    url=f"http://rebind.test:{port}/", timeout=5.0
                ) as client:
                    res = await client.get(f"http://rebind.test:{port}/hello")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.text, "ok")
            self.assertEqual(seen.get("host"), f"rebind.test:{port}")
            self.assertEqual(lookup.call_args[0][0], "rebind.test")
        finally:
            server.close()
            await server.wait_closed()


class ResolveAddressesTests(unittest.TestCase):
    def test_returns_all_public_addresses_deduplicated(self) -> None:
        with patch(
            "app.shared.utils.ssrf.socket.getaddrinfo",
            return_value=_infos("93.184.216.34", "93.184.216.34", "93.184.216.35"),
        ):
            self.assertEqual(
                resolve_public_addresses("example.com"),
                ["93.184.216.34", "93.184.216.35"],
            )

    def test_ipv6_scope_id_is_stripped_and_rejected_as_link_local(self) -> None:
        infos = [
            (socket.AF_INET6, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("fe80::1%eth0", 0, 0, 0))
        ]
        with patch("app.shared.utils.ssrf.socket.getaddrinfo", return_value=infos):
            with self.assertRaises(DownloadError):
                resolve_public_addresses("linklocal.example")


if __name__ == "__main__":
    unittest.main()
