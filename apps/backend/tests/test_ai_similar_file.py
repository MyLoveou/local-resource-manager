"""Regression tests for upload-based similar-image search.

These tests isolate the query-side pipeline: no model download and no database
are involved. The person detector, image encoder, dHash helper and the final
candidate query are all replaced with deterministic fakes.
"""

from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import numpy as np

from app.ai.application import search
from app.ai.application.errors import AIServiceError
from app.ai.application.schemas import AISimilarResponse
from app.ai.application.service import AIService
from app.ai.infrastructure.person_detector import PersonDetection, person_detector
from app.ai.infrastructure.runtime import runtime


def _empty_response() -> AISimilarResponse:
    return AISimilarResponse(mode="auto", indexed=0, returned=0, items=[], scores=[])


class SimilarFileTests(unittest.IsolatedAsyncioTestCase):
    async def _call_similar_file(
        self,
        detection: PersonDetection | None,
        *,
        encoded: list[np.ndarray | None] | None = None,
        data: bytes = b"image-bytes",
    ) -> tuple[AISimilarResponse, object]:
        vector = np.zeros(512, dtype="float32")
        vector[0] = 1.0
        response = _empty_response()
        with (
            patch.object(search, "is_installed", return_value=True),
            patch.object(runtime, "dependency_ready", return_value=True),
            patch.object(
                runtime,
                "encode_images",
                return_value=encoded if encoded is not None else [vector],
            ),
            patch.object(runtime, "encode_text", side_effect=RuntimeError("offline")),
            patch.object(search, "dhash_many", return_value=["0000000000000000"]),
            patch.object(person_detector, "count_many", return_value=[detection]),
            patch.object(
                AIService,
                "_similar_from_query",
                new=AsyncMock(return_value=response),
            ) as similar,
        ):
            result = await AIService(None).similar_file(data, "query.jpg", "auto", 30)
        insight = similar.await_args.args[5]
        return result, insight

    async def test_similar_file_uses_detected_orientation(self) -> None:
        detection = PersonDetection(count=1, width=200, height=100, confidence=0.9)

        result, insight = await self._call_similar_file(detection)

        self.assertEqual(result.returned, 0)
        self.assertEqual(insight.source, "image")
        self.assertEqual(insight.person_count, 1)
        self.assertEqual(insight.orientation, "横图")

    async def test_similar_file_without_detection_keeps_orientation_unknown(self) -> None:
        _, insight = await self._call_similar_file(None)

        self.assertIsNone(insight.orientation)
        self.assertIsNone(insight.person_count)

    async def test_similar_file_rejects_empty_payload(self) -> None:
        with (
            patch.object(search, "is_installed", return_value=True),
            patch.object(runtime, "dependency_ready", return_value=True),
        ):
            with self.assertRaises(AIServiceError) as raised:
                await AIService(None).similar_file(b"", "query.jpg", "auto", 30)

        self.assertEqual(raised.exception.status_code, 400)

    async def test_similar_file_rejects_unreadable_image(self) -> None:
        with self.assertRaises(AIServiceError) as raised:
            await self._call_similar_file(None, encoded=[None])

        self.assertEqual(raised.exception.status_code, 415)

    async def test_similar_file_requires_installed_model(self) -> None:
        with patch.object(search, "is_installed", return_value=False):
            with self.assertRaises(AIServiceError) as raised:
                await AIService(None).similar_file(b"image-bytes", "query.jpg")

        self.assertEqual(raised.exception.status_code, 409)
        self.assertIn("安装 AI 模型", str(raised.exception))

    async def test_similar_file_requires_runtime_dependency(self) -> None:
        with (
            patch.object(search, "is_installed", return_value=True),
            patch.object(runtime, "dependency_ready", return_value=False),
        ):
            with self.assertRaises(AIServiceError) as raised:
                await AIService(None).similar_file(b"image-bytes", "query.jpg")

        self.assertEqual(raised.exception.status_code, 409)
        self.assertIn("运行依赖", str(raised.exception))

    async def test_similar_file_adds_labels_when_encoder_is_available(self) -> None:
        vector = np.zeros(512, dtype="float32")
        vector[0] = 1.0
        insight = None

        async def capture(_query_vector, _query_hash, _mode, _limit, _source, query_insight):
            nonlocal insight
            insight = query_insight
            return _empty_response()

        with (
            patch.object(search, "is_installed", return_value=True),
            patch.object(runtime, "dependency_ready", return_value=True),
            patch.object(runtime, "encode_images", return_value=[vector]),
            patch.object(runtime, "encode_text", return_value=np.ones((1, 512), dtype="float32")),
            patch.object(
                search,
                "select_labels",
                return_value=[(SimpleNamespace(label="测试标签"), 0.9)],
            ),
            patch.object(search, "dhash_many", return_value=["0000000000000000"]),
            patch.object(person_detector, "count_many", return_value=[None]),
            patch.object(AIService, "_similar_from_query", side_effect=capture),
        ):
            await AIService(None).similar_file(b"image-bytes", "query.jpg")

        self.assertIsNotNone(insight)
        self.assertEqual(insight.labels, ["测试标签"])

    async def test_similar_file_normalizes_unsupported_extension_to_jpeg(self) -> None:
        suffixes: list[str] = []
        vector = np.zeros(512, dtype="float32")
        vector[0] = 1.0

        def encode(paths: list[Path]) -> list[np.ndarray]:
            suffixes.extend(path.suffix for path in paths)
            return [vector]

        with (
            patch.object(search, "is_installed", return_value=True),
            patch.object(runtime, "dependency_ready", return_value=True),
            patch.object(runtime, "encode_images", side_effect=encode),
            patch.object(runtime, "encode_text", side_effect=RuntimeError("offline")),
            patch.object(search, "dhash_many", return_value=["0000000000000000"]),
            patch.object(person_detector, "count_many", return_value=[None]),
            patch.object(
                AIService,
                "_similar_from_query",
                new=AsyncMock(return_value=_empty_response()),
            ),
        ):
            await AIService(None).similar_file(b"image-bytes", "query.tiff")

        self.assertEqual(suffixes, [".jpg"])

    async def test_similar_file_removes_temporary_upload(self) -> None:
        seen: list[Path] = []

        def encode(paths: list[Path]) -> list[np.ndarray]:
            seen.extend(paths)
            vector = np.zeros(512, dtype="float32")
            vector[0] = 1.0
            return [vector]

        with (
            patch.object(search, "is_installed", return_value=True),
            patch.object(runtime, "dependency_ready", return_value=True),
            patch.object(runtime, "encode_images", side_effect=encode),
            patch.object(runtime, "encode_text", side_effect=RuntimeError("offline")),
            patch.object(search, "dhash_many", return_value=["0000000000000000"]),
            patch.object(person_detector, "count_many", return_value=[None]),
            patch.object(
                AIService,
                "_similar_from_query",
                new=AsyncMock(return_value=_empty_response()),
            ),
        ):
            await AIService(None).similar_file(b"image-bytes", "query.jpg", "auto", 30)

        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].exists())
