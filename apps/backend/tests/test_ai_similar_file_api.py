"""API-level regression tests for upload-based similar-image search."""

from __future__ import annotations

import base64
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.ai.api import router as ai_router
from app.ai.application.errors import AIServiceError
from app.ai.application.schemas import AISimilarFileRequest, AISimilarResponse


def _response() -> AISimilarResponse:
    return AISimilarResponse(mode="auto", indexed=0, returned=0, items=[], scores=[])


class SimilarFileApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_endpoint_decodes_base64_and_forwards_options(self) -> None:
        service = SimpleNamespace(similar_file=AsyncMock(return_value=_response()))
        body = AISimilarFileRequest(
            filename="query.png",
            data_base64=base64.b64encode(b"image-bytes").decode("ascii"),
            mode="semantic",
            limit=999,
        )

        with patch.object(ai_router, "_service", return_value=service):
            result = await ai_router.similar_file(body, session=None)

        self.assertEqual(result.returned, 0)
        service.similar_file.assert_awaited_once_with(
            b"image-bytes", "query.png", "semantic", 100
        )

    async def test_endpoint_rejects_invalid_base64(self) -> None:
        body = AISimilarFileRequest(data_base64="not-base64!!")

        with self.assertRaises(HTTPException) as raised:
            await ai_router.similar_file(body, session=None)

        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(raised.exception.detail, "图片数据无效")

    async def test_endpoint_maps_service_errors_to_http_status(self) -> None:
        service = SimpleNamespace(
            similar_file=AsyncMock(side_effect=AIServiceError("缺少模型", 409))
        )
        body = AISimilarFileRequest(
            data_base64=base64.b64encode(b"image-bytes").decode("ascii")
        )

        with patch.object(ai_router, "_service", return_value=service):
            with self.assertRaises(HTTPException) as raised:
                await ai_router.similar_file(body, session=None)

        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(raised.exception.detail, "缺少模型")
