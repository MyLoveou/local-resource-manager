"""SSRF 地址判定：按 is_global 拒绝所有非公网地址（含 CGNAT 等保留段）。"""

from __future__ import annotations

import ipaddress
import unittest
from unittest.mock import patch

from app.library.application import bookmark_icons
from app.shared.errors import DownloadError
from app.shared.utils.ssrf import _blocked_ip, validate_http_url


def _addr(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    return ipaddress.ip_address(value)


class BlockedIpTests(unittest.TestCase):
    def test_rejects_non_global_addresses(self) -> None:
        for value in (
            "127.0.0.1",
            "10.0.0.1",
            "172.16.0.1",
            "192.168.1.1",
            "169.254.1.1",
            "100.64.0.1",
            "0.0.0.0",
            "::1",
            "fc00::1",
            "::ffff:127.0.0.1",
        ):
            with self.subTest(value=value):
                self.assertTrue(_blocked_ip(_addr(value)))

    def test_allows_global_addresses(self) -> None:
        for value in ("1.1.1.1", "93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"):
            with self.subTest(value=value):
                self.assertFalse(_blocked_ip(_addr(value)))

    def test_validate_http_url_rejects_cgnat_literal(self) -> None:
        with self.assertRaises(DownloadError):
            validate_http_url("http://100.64.0.1:8080/admin")

    def test_validate_http_url_rejects_non_http_scheme(self) -> None:
        with self.assertRaises(DownloadError):
            validate_http_url("file:///C:/Windows/win.ini")


class BookmarkHostTests(unittest.TestCase):
    def _infos(self, address: str) -> list[tuple]:
        return [(2, 1, 6, "", (address, 443))]

    def test_rejects_cgnat_resolution(self) -> None:
        with patch(
            "app.library.application.bookmark_icons.socket.getaddrinfo",
            return_value=self._infos("100.64.0.1"),
        ):
            self.assertFalse(bookmark_icons._is_public_host("cgnat.example"))

    def test_accepts_global_resolution(self) -> None:
        with patch(
            "app.library.application.bookmark_icons.socket.getaddrinfo",
            return_value=self._infos("93.184.216.34"),
        ):
            self.assertTrue(bookmark_icons._is_public_host("example.com"))


if __name__ == "__main__":
    unittest.main()
