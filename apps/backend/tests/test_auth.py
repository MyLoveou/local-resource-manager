"""鉴权：Bearer 校验、豁免清单、空 token 放行、环境变量映射。

用例刻意选「在触库之前就会返回」的请求，避免测试创建真实库文件
（沿用 test_api_envelope / test_library_types 的既有做法）。
"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.shared.config import Settings, settings
from app.shared.constants import is_auth_exempt
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate
from app.shared.media_auth import sign_media_path

TOKEN = "s3cret-token"
PROTECTED = "/library/resources"
VALIDATION_ONLY = "/library/resources/batch"
OVER_LIMIT_IDS = list(range(1, 202))


class AuthTests(unittest.TestCase):
    def setUp(self) -> None:
        # 自带临时库：不依赖本机是否已有开发库（CI 上曾经因此报 no such table: files）
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        settings.db_path = Path(self._tmpdir.name).resolve() / "auth.db"
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        self._previous = settings.token
        settings.token = TOKEN

    def tearDown(self) -> None:
        settings.token = self._previous
        settings.db_path = self._previous_db
        db_module._engine = None
        db_module._async_session_factory = None
        self._tmpdir.cleanup()

    def _client(self) -> TestClient:
        return TestClient(app)

    def test_missing_header_is_unauthorized(self) -> None:
        res = self._client().get(PROTECTED)
        self.assertEqual(res.status_code, 401)
        body = res.json()
        self.assertEqual(body["code"], 401)
        self.assertEqual(body["status"], "error")
        self.assertEqual(body["message"], "未授权")
        self.assertIsNone(body["data"])

    def test_wrong_token_is_unauthorized(self) -> None:
        res = self._client().get(PROTECTED, headers={"Authorization": "Bearer wrong"})
        self.assertEqual(res.status_code, 401)

    def test_non_bearer_scheme_is_unauthorized(self) -> None:
        res = self._client().get(PROTECTED, headers={"Authorization": f"Token {TOKEN}"})
        self.assertEqual(res.status_code, 401)

    def test_valid_token_passes_through(self) -> None:
        # 201 个 id 在鉴权之后才被校验 → 422 说明请求已到达路由，未被 401 拦下。
        # 这是本文件唯一会触库的用例：用 with 跑 lifespan，让引擎在同一事件循环里
        # 建/dispose，避免连接线程在循环关闭后才回收（R4 的 "Event loop is closed"）。
        with TestClient(app) as client:
            res = client.post(
                VALIDATION_ONLY,
                json={"action": "trash", "ids": OVER_LIMIT_IDS},
                headers={"Authorization": f"Bearer {TOKEN}"},
            )
        self.assertEqual(res.status_code, 422)

    def test_cors_preflight_is_not_blocked(self) -> None:
        # 浏览器预检不带 Authorization；被 401 拦下会导致真实请求根本发不出去
        res = self._client().options(
            PROTECTED,
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "http://localhost:5173")

    def test_unauthorized_response_keeps_cors_headers(self) -> None:
        # CORS 预检通过后，真正请求仍返回 401，但必须保留 CORS 头
        res = self._client().get(PROTECTED, headers={"Origin": "http://localhost:5173"})
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "http://localhost:5173")

    def test_unlisted_origin_does_not_receive_cors_header(self) -> None:
        res = self._client().get(PROTECTED, headers={"Origin": "https://evil.example"})
        self.assertEqual(res.status_code, 401)
        self.assertIsNone(res.headers.get("access-control-allow-origin"))

    def test_health_paths_are_exempt(self) -> None:
        client = self._client()
        for path in ("/health", "/library/health"):
            with self.subTest(path=path):
                self.assertEqual(client.get(path).status_code, 200)

    def test_openapi_is_exempt_and_unwrapped(self) -> None:
        res = self._client().get("/openapi.json")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("status", res.json())

    def test_media_proxy_is_not_exempt(self) -> None:
        self.assertFalse(is_auth_exempt("/scrape/proxy-image"))
        client = self._client()
        self.assertEqual(client.get("/scrape/proxy-image").status_code, 401)
        self.assertEqual(
            client.get(
                "/scrape/proxy-image",
                params={"url": "https://image.tmdb.org/poster.jpg"},
            ).status_code,
            401,
        )
        self.assertEqual(
            client.get(
                "/scrape/proxy-image",
                params={"url": "https://image.tmdb.org/poster.jpg"},
                headers={"Authorization": "Bearer wrong"},
            ).status_code,
            401,
        )
        # 带合法 Bearer 才进入路由（缺 url → 422 校验错误，不触网）
        res = client.get(
            "/scrape/proxy-image", headers={"Authorization": f"Bearer {TOKEN}"}
        )
        self.assertEqual(res.status_code, 422)

    def test_media_proxy_returns_image_for_authenticated_request(self) -> None:
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
        fetch = AsyncMock(return_value=(png, "image/png"))
        with patch("app.scrape.api.router.fetch_poster_bytes", new=fetch):
            res = self._client().get(
                "/scrape/proxy-image",
                params={"url": "https://image.tmdb.org/poster.jpg"},
                headers={"Authorization": f"Bearer {TOKEN}"},
            )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("content-type"), "image/png")
        self.assertEqual(res.content, png)
        fetch.assert_awaited_once_with("https://image.tmdb.org/poster.jpg")

    def test_media_content_requires_token(self) -> None:
        self.assertFalse(is_auth_exempt("/library/resources/1/content"))
        self.assertFalse(is_auth_exempt("/library/resources/1/files/2/content"))
        client = self._client()
        self.assertEqual(client.get("/library/resources/1/content").status_code, 401)
        self.assertNotEqual(
            client.get(sign_media_path("/library/resources/1/content") or "").status_code,
            401,
        )
        self.assertFalse(is_auth_exempt(PROTECTED))
        self.assertFalse(is_auth_exempt("/library/resources/batch"))

    def test_token_value_is_not_logged(self) -> None:
        with self.assertLogs("backend", level="WARNING") as captured:
            res = self._client().get(PROTECTED, headers={"Authorization": f"Bearer {TOKEN}-leak"})
        self.assertEqual(res.status_code, 401)
        joined = "\n".join(captured.output)
        self.assertNotIn(TOKEN, joined)
        self.assertIn(PROTECTED, joined)

    def test_empty_token_disables_auth(self) -> None:
        settings.token = ""
        res = self._client().post(
            VALIDATION_ONLY,
            json={"action": "trash", "ids": OVER_LIMIT_IDS},
        )
        self.assertNotEqual(res.status_code, 401)
        self.assertEqual(res.status_code, 422)

    def test_backend_token_env_is_mapped(self) -> None:
        with mock.patch.dict(os.environ, {"BACKEND_TOKEN": "from-env"}, clear=False):
            self.assertEqual(Settings().token, "from-env")


if __name__ == "__main__":
    unittest.main()
