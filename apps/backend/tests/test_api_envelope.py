"""JSON 信封：成功与错误均含 code/status/message/data。"""

from __future__ import annotations

import json
import types
import unittest

from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.main import app
from app.shared.api_envelope import (
    app_error_handler,
    http_exception_handler,
    wrap_json_envelope,
)
from app.shared.constants import (
    API_CODE_OK,
    API_MESSAGE_ERROR,
    API_STATUS_ERROR,
    API_STATUS_SUCCESS,
)
from app.shared.errors import AppError


def _body(response) -> dict:
    return json.loads(response.body)


class StructuredDetailTests(unittest.IsolatedAsyncioTestCase):
    """结构化 detail（dict）不被压成 message="error"（F18）。

    409 duplicate 这类错误必须让前端读到 code/name/id，才能做「重名→改名后重试」
    的可恢复交互；message 则给用户一句能直接展示的话。
    """

    async def test_http_exception_dict_detail_keeps_payload(self) -> None:
        exc = StarletteHTTPException(
            status_code=409,
            detail={
                "code": "duplicate",
                "message": "resource already exists",
                "name": "作品A",
                "id": 42,
            },
        )
        body = _body(await http_exception_handler(None, exc))

        self.assertEqual(body["code"], 409)
        self.assertEqual(body["status"], API_STATUS_ERROR)
        self.assertEqual(body["message"], "resource already exists")
        self.assertEqual(body["data"]["code"], "duplicate")
        self.assertEqual(body["data"]["name"], "作品A")
        self.assertEqual(body["data"]["id"], 42)

    async def test_dict_detail_message_falls_back_to_code(self) -> None:
        exc = StarletteHTTPException(status_code=409, detail={"code": "export_running"})
        body = _body(await http_exception_handler(None, exc))
        self.assertEqual(body["message"], "export_running")
        self.assertEqual(body["data"], {"code": "export_running"})

    async def test_dict_detail_without_message_or_code_keeps_data(self) -> None:
        detail = {"files": ["a.mkv"]}
        exc = StarletteHTTPException(status_code=409, detail=detail)
        body = _body(await http_exception_handler(None, exc))
        self.assertEqual(body["message"], API_MESSAGE_ERROR)
        self.assertEqual(body["data"], detail)

    async def test_app_error_dict_detail_preserved(self) -> None:
        exc = AppError(
            status_code=409,
            detail={"code": "export_not_running", "message": "export not running"},
        )
        body = _body(await app_error_handler(None, exc))
        self.assertEqual(body["code"], 409)
        self.assertEqual(body["message"], "export not running")
        self.assertEqual(body["data"]["code"], "export_not_running")

    async def test_string_detail_unchanged(self) -> None:
        exc = StarletteHTTPException(status_code=404, detail="collection not found")
        body = _body(await http_exception_handler(None, exc))
        self.assertEqual(body["message"], "collection not found")
        self.assertIsNone(body["data"])

    async def test_middleware_wraps_raw_dict_detail(self) -> None:
        request = types.SimpleNamespace(url=types.SimpleNamespace(path="/library/imports"))

        async def call_next(_request):
            return JSONResponse(
                {"detail": {"code": "plan_expired", "message": "plan expired", "id": 7}},
                status_code=409,
            )

        body = _body(await wrap_json_envelope(request, call_next))
        self.assertEqual(body["code"], 409)
        self.assertEqual(body["message"], "plan expired")
        self.assertEqual(body["data"]["code"], "plan_expired")
        self.assertEqual(body["data"]["id"], 7)


class ApiEnvelopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_wrapped(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["code"], API_CODE_OK)
        self.assertEqual(body["status"], API_STATUS_SUCCESS)
        self.assertIn("message", body)
        self.assertEqual(body["data"]["status"], "ok")

    def test_not_found_wrapped(self) -> None:
        res = self.client.get("/this-route-does-not-exist")
        self.assertEqual(res.status_code, 404)
        body = res.json()
        self.assertEqual(body["code"], 404)
        self.assertEqual(body["status"], API_STATUS_ERROR)
        self.assertEqual(body["message"], "Not Found")
        self.assertIsNone(body["data"])

    def test_openapi_not_wrapped(self) -> None:
        res = self.client.get("/openapi.json")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("openapi", body)
        self.assertNotIn("status", body)

    def test_envelope_keeps_cors_header(self) -> None:
        res = self.client.get("/health", headers={"Origin": "http://localhost:5173"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "http://localhost:5173")

    def test_validation_wrapped(self) -> None:
        res = self.client.post("/library/imports", json={})
        self.assertEqual(res.status_code, 422)
        body = res.json()
        self.assertEqual(body["code"], 422)
        self.assertEqual(body["status"], API_STATUS_ERROR)
        self.assertEqual(body["message"], "validation error")
        self.assertIsNotNone(body["data"])


if __name__ == "__main__":
    unittest.main()
