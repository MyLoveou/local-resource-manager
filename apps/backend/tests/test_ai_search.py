"""Local AI vector search tests (no model download)."""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.ai.application.query import parse_query
from app.ai.application.image_actions import has_pending_vectors, pending_ocr
from app.ai.application.image_source import OCR_PROCESSOR, VECTOR_PROCESSOR, analysis_key
from app.ai.application import image_actions, image_work
from app.ai.application.image_results import image_results, record_result
from app.ai.application.index_versions import publish_version, restore_version
from app.ai.application.jobs import Job, JobManager
from app.ai.application.subtitle_search import find_subtitles, run_subtitle_index
from app.ai.infrastructure.image_ocr import MODEL_ID as OCR_MODEL
from app.ai.application.service import AIService
from app.ai.infrastructure.model_store import MODEL_ID
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.library.infrastructure.repositories_subtitles import SubtitleRepository
from app.shared.db.migrations import migrate


class AISearchTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        # 这些用例用假向量验证检索逻辑，不该依赖本机是否装了 CLIP 模型。
        # service 与 search 各自 `from ... import is_installed`，两处都要 patch。
        for target in (
            "app.ai.application.service.is_installed",
            "app.ai.application.search.is_installed",
        ):
            patcher = patch(target, return_value=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _resource(self, session, title: str) -> int:
        repo = ResourceRepository(session)
        resource = await repo.create(
            Resource(type=ResourceType.IMAGE, title=title, status=ResourceStatus.ACTIVE)
        )
        assert resource.id is not None
        await repo.add_file(
            resource.id,
            path=str(self.root / f"{title}.jpg"),
            sha256=f"{title:0<64}"[:64],
            size=3,
            format_="jpg",
            role="primary",
        )
        return resource.id

    def test_query_parser_extracts_hard_features(self) -> None:
        two = parse_query("两个人 室内")
        self.assertEqual(two.text, "室内")
        self.assertEqual([(item.feature, item.op, item.value) for item in two.filters], [("person_count", "eq", 2)])

        group = parse_query("合影 横图")
        self.assertEqual(group.text, "人物合影")
        self.assertEqual(
            [(item.feature, item.op, item.value) for item in group.filters],
            [("person_count", "gte", 2), ("orientation", "eq", "landscape")],
        )

        red_hat = parse_query("红帽子")
        self.assertEqual(red_hat.labels, ["红色帽子"])

    async def test_resumes_only_uncommitted_image_work(self) -> None:
        async with self.factory() as session:
            finished = await self._resource(session, "finished")
            remaining = await self._resource(session, "remaining")
            await image_work.enqueue(session, "restart", "ocr", [finished, remaining])
            await image_work.complete(session, "restart", finished, failed=False)
        manager = JobManager()
        runner = AsyncMock()
        with (
            patch.object(image_actions, "jobs", manager),
            patch.object(image_actions, "get_session_factory", return_value=self.factory),
            patch.object(image_actions, "_run_one", runner),
        ):
            async with self.factory() as session:
                await image_actions.recover_image_work(session)
            for _ in range(500):
                if manager.get("restart").status == "done":
                    break
                await asyncio.sleep(0.01)
            self.assertEqual(manager.get("restart").done, 2)
            self.assertEqual(manager.get("restart").status, "done")
            self.assertEqual([call.args[2] for call in runner.await_args_list], [remaining])
            async with self.factory() as session:
                self.assertEqual(await image_work.incomplete_runs(session), [])

    async def test_staged_vectors_switch_on_publish_and_keep_previous_version(self) -> None:
        async with self.factory() as session:
            rid = await self._resource(session, "versioned")
            params = {"id": rid, "model": MODEL_ID}
            await session.execute(text(
                "INSERT INTO ai_vectors (resource_id, model_id, dim, vector) VALUES (:id, :model, 1, X'01000000')"
            ), params)
            await session.execute(text(
                "INSERT INTO ai_hashes(resource_id, dhash) VALUES (:id, 'old-hash')"
            ), params)
            await session.execute(text(
                "INSERT INTO ai_index_stage_vectors "
                "(resource_id, model_id, dim, vector, updated_at) "
                "VALUES (:id, :model, 1, X'02000000', datetime('now'))"
            ), params)
            await session.commit()
            self.assertEqual(await session.scalar(text("SELECT hex(vector) FROM ai_vectors")), "01000000")
            await publish_version(session, "rebuild")
            self.assertEqual(await session.scalar(text("SELECT hex(vector) FROM ai_vectors")), "02000000")
            versions = (await session.execute(text(
                "SELECT hex(vector) FROM ai_index_version_vectors ORDER BY version_id"
            ))).scalars().all()
            self.assertEqual(versions, ["01000000", "02000000"])
            self.assertEqual(await session.scalar(text("SELECT count(*) FROM ai_index_stage_vectors")), 0)
            first = await session.scalar(text("SELECT min(id) FROM ai_index_versions"))
            await restore_version(session, first, "rollback")
            self.assertEqual(await session.scalar(text("SELECT hex(vector) FROM ai_vectors")), "01000000")
            self.assertEqual(await session.scalar(text("SELECT dhash FROM ai_hashes")), "old-hash")

    async def test_searches_indexed_subtitle_and_returns_the_video_not_the_subtitle_file(self) -> None:
        subtitle = self.root / "line.srt"
        subtitle.write_text("1\n00:01:23,250 --> 00:01:25,000\n<b>字幕验收</b>\n", encoding="utf-8")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(Resource(type=ResourceType.VIDEO, title="影片"))
            video = await repo.add_file(resource.id, path=str(self.root / "video.mp4"),
                                       role="primary", sha256=None, size=0, format_="mp4")
            track = await repo.add_file(resource.id, path=str(subtitle),
                                       role="subtitle", sha256=None, size=subtitle.stat().st_size, format_="srt")
            await SubtitleRepository(session).attach(resource.id, track.id, title="简体")
            await session.commit()
        with patch("app.ai.application.subtitle_search.get_session_factory", return_value=self.factory):
            await run_subtitle_index(Job(id="subtitles", kind="subtitle-index"))
        async with self.factory() as session:
            hit, = await find_subtitles(session, "字幕", 10)
            self.assertEqual((hit.file_id, hit.start_ms, hit.excerpt), (video.id, 83250, "字幕验收"))

    async def test_changed_image_is_requeued_for_ocr(self) -> None:
        async with self.factory() as session:
            rid = await self._resource(session, "editable")
            path = self.root / "editable.jpg"
            path.write_bytes(b"original")
            await record_result(
                session, rid, "ocr", OCR_MODEL, input_key=analysis_key(path, OCR_MODEL, OCR_PROCESSOR),
            )
            self.assertEqual(await pending_ocr(session), [])
            path.write_bytes(b"changed image data")
            self.assertEqual(await pending_ocr(session), [rid])

    async def test_short_chinese_text_is_recalled_without_a_vector_model(self) -> None:
        async with self.factory() as session:
            resource_id = await self._resource(session, 'screenshot')
            await record_result(session, resource_id, 'ocr', 'local-ocr', searchable_text='车站出口 横图标记',
                                result={'lines': [{'text': '车站出口 横图标记', 'confidence': 0.9,
                                                   'box': [[0, 0], [1, 0], [1, 1], [0, 1]]}]})
            await record_result(session, resource_id, 'ocr', 'local-ocr', error='再次识别失败')
            await session.commit()
            with patch('app.ai.application.service.is_installed', return_value=False):
                for term in ('站', '出口', '横图'):
                    response = await AIService(session).search(term)
                    self.assertEqual([item.id for item in response.items], [resource_id])
                    self.assertEqual(response.indexed, 0)
                    self.assertIn('OCR 文字命中', response.explanations[0].reasons)
                    self.assertNotIn('横图', response.explanations[0].reasons)
            ocr = (await image_results(session, resource_id))[0]
            self.assertEqual(ocr.status, 'error')
            self.assertEqual(ocr.lines[0].box[2], (1, 1))

    async def test_trashed_index_does_not_mask_a_new_image(self) -> None:
        async with self.factory() as session:
            old = await self._resource(session, 'old')
            new = await self._resource(session, 'new')
            (self.root / 'new.jpg').touch()
            await ResourceRepository(session).trash(old)
            await session.execute(text('''INSERT INTO ai_vectors(resource_id, model_id, dim, vector, source_path)
                VALUES (:id, :model, 1, X'0000803F', '')'''), {'id': old, 'model': MODEL_ID})
            await session.commit()
            self.assertTrue(await has_pending_vectors(session))
            await record_result(session, new, 'vector', MODEL_ID, error='invalid image',
                                input_key=analysis_key(self.root / 'new.jpg', MODEL_ID, VECTOR_PROCESSOR))
            self.assertFalse(await has_pending_vectors(session))

    async def test_text_search_orders_by_cosine(self) -> None:
        vector_a = np.zeros(512, dtype="float32")
        vector_a[0] = 1
        vector_b = np.zeros(512, dtype="float32")
        vector_b[1] = 1
        query = vector_a.copy()

        async with self.factory() as session:
            first = await self._resource(session, "a")
            second = await self._resource(session, "b")
            for resource_id, vector in ((first, vector_a), (second, vector_b)):
                await session.execute(
                    text(
                        "INSERT INTO ai_vectors "
                        "(resource_id, model_id, dim, vector, source_path, updated_at) "
                        "VALUES (:rid, :model, 512, :vector, '', datetime('now'))"
                    ),
                    {"rid": resource_id, "model": MODEL_ID, "vector": vector.tobytes()},
                )
            await session.commit()

            with (
                patch("app.ai.application.service.is_installed", return_value=True),
                patch("app.ai.application.service.runtime.dependency_ready", return_value=True),
                patch("app.ai.application.service.runtime.encode_text", return_value=np.stack([query])),
            ):
                result = await AIService(session).search("a", 2)

        self.assertEqual([item.id for item in result.items], [first, second])
        self.assertAlmostEqual(result.scores[0], 1.0, places=5)
        self.assertAlmostEqual(result.scores[1], 0.0, places=5)
        self.assertIsNotNone(result.query_insight)
        self.assertEqual(result.query_insight.source, "text")
        self.assertEqual(result.query_insight.semantic_text, "a")
        self.assertEqual(len(result.explanations), 2)
        self.assertIn("CLIP 语义相似度", result.explanations[0].reasons[0])

    async def test_similar_excludes_self_and_finds_near_duplicate(self) -> None:
        vector = np.zeros(512, dtype="float32")
        vector[0] = 1

        async with self.factory() as session:
            first = await self._resource(session, "first")
            second = await self._resource(session, "second")
            for resource_id in (first, second):
                await session.execute(
                    text(
                        "INSERT INTO ai_vectors "
                        "(resource_id, model_id, dim, vector, source_path, updated_at) "
                        "VALUES (:rid, :model, 512, :vector, '', datetime('now'))"
                    ),
                    {"rid": resource_id, "model": MODEL_ID, "vector": vector.tobytes()},
                )
            await session.execute(
                text(
                    "INSERT INTO ai_hashes (resource_id, dhash, updated_at) "
                    "VALUES (:first, '00000000000000ff', datetime('now')), "
                    "(:second, '00000000000000fe', datetime('now'))"
                ),
                {"first": first, "second": second},
            )
            await session.commit()

            with (
                patch("app.ai.application.service.is_installed", return_value=True),
                patch("app.ai.application.service.runtime.dependency_ready", return_value=True),
            ):
                result = await AIService(session).similar(first, "auto", 10)

        self.assertEqual(result.items, [])
        self.assertEqual([item.id for item in result.duplicates], [second])
        self.assertNotIn(first, [item.id for item in result.duplicates])
        self.assertEqual(result.duplicate_scores[0], 1.0 - 1 / 64)
        self.assertIsNotNone(result.query_insight)
        self.assertEqual(result.query_insight.source, "image")
        self.assertEqual(result.duplicate_explanations[0].dhash_distance, 1)
        self.assertIn("近似重复", result.duplicate_explanations[0].reasons[0])

    async def test_fusion_excludes_source_and_returns_ranked_candidates(self) -> None:
        source_vec = np.zeros(512, dtype="float32")
        source_vec[0] = 1
        other_vec = source_vec.copy()
        text_vec = np.zeros(512, dtype="float32")
        text_vec[1] = 1

        async with self.factory() as session:
            source = await self._resource(session, "source")
            other = await self._resource(session, "other")
            third = await self._resource(session, "third")
            for resource_id, vector in (
                (source, source_vec),
                (other, other_vec),
                (third, text_vec),
            ):
                await session.execute(
                    text(
                        "INSERT INTO ai_vectors "
                        "(resource_id, model_id, dim, vector, source_path, updated_at) "
                        "VALUES (:rid, :model, 512, :vector, '', datetime('now'))"
                    ),
                    {"rid": resource_id, "model": MODEL_ID, "vector": vector.tobytes()},
                )
            await session.commit()

            with (
                patch("app.ai.application.service.is_installed", return_value=True),
                patch("app.ai.application.service.runtime.dependency_ready", return_value=True),
                patch(
                    "app.ai.application.service.runtime.encode_text",
                    return_value=np.stack([text_vec]),
                ),
            ):
                result = await AIService(session).fusion(source, "海边", 10)

        self.assertNotIn(source, [item.id for item in result.items])
        self.assertTrue(result.items)
        self.assertTrue(result.scores)

    async def test_count_filter_excludes_wrong_person_count(self) -> None:
        vector = np.zeros(512, dtype="float32")
        vector[0] = 1
        query = vector.copy()

        async with self.factory() as session:
            one = await self._resource(session, "one")
            two = await self._resource(session, "two")
            for resource_id, person_count in ((one, 1), (two, 2)):
                await session.execute(
                    text(
                        "INSERT INTO ai_vectors "
                        "(resource_id, model_id, dim, vector, source_path, updated_at) "
                        "VALUES (:rid, :model, 512, :vector, '', datetime('now'))"
                    ),
                    {"rid": resource_id, "model": MODEL_ID, "vector": vector.tobytes()},
                )
                await session.execute(
                    text(
                        "INSERT INTO ai_attributes "
                        "(resource_id, feature, value_json, value_num, model, updated_at) "
                        "VALUES (:rid, 'person_count', :json, :num, 'yolov8n', datetime('now'))"
                    ),
                    {"rid": resource_id, "json": str(person_count), "num": person_count},
                )
            await session.commit()

            with (
                patch("app.ai.application.service.is_installed", return_value=True),
                patch("app.ai.application.service.runtime.dependency_ready", return_value=True),
                patch("app.ai.application.service.runtime.encode_text", return_value=np.stack([query])),
            ):
                result = await AIService(session).search("两个人", 30)

        self.assertEqual([item.id for item in result.items], [two])
        self.assertEqual(result.matched, 1)
        self.assertEqual(result.returned, 1)
        self.assertEqual(result.filters, ["人数=2"])
        self.assertEqual(result.query_insight.person_count, 2)
        self.assertIn("人数=2", result.explanations[0].reasons)

    async def test_suggestions_include_thumbnail_and_tags(self) -> None:
        async with self.factory() as session:
            resource_id = await self._resource(session, "suggest")
            await session.execute(
                text(
                    "INSERT INTO ai_documents "
                    "(resource_id, caption, short_caption, tags_json, status) "
                    "VALUES (:rid, '猫耳角色', '猫耳', '[\"猫耳\"]', 'ready')"
                ),
                {"rid": resource_id},
            )
            await session.execute(
                text("INSERT INTO tags (name) VALUES ('猫耳')"),
            )
            await session.execute(
                text(
                    "INSERT INTO ai_tags (resource_id, tag, source) "
                    "VALUES (:rid, '猫耳', 'vlm')"
                ),
                {"rid": resource_id},
            )
            # 不在词表里的泛词不应进入建议（闭集）
            await session.execute(
                text(
                    "INSERT INTO ai_tags (resource_id, tag, source) "
                    "VALUES (:rid, '白色', 'vlm')"
                ),
                {"rid": resource_id},
            )
            await session.commit()
            result = await AIService(session).suggestions(10)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["resource_id"], resource_id)
        self.assertEqual(result[0]["thumbnail_path"], f"/library/resources/{resource_id}/content")
        self.assertIn("猫耳", result[0]["tags"])
        self.assertNotIn("白色", result[0]["tags"])

    async def test_suggestions_endpoint_returns_schema_without_internal_error(self) -> None:
        """service 返回 dict；/ai/suggestions 必须转成 AISuggestionItem 再补分类，
        否则 response_model 序列化前访问 item.resource_id 会 AttributeError → internal error。"""
        from app.ai.api import router as ai_api

        async with self.factory() as session:
            rid = await self._resource(session, "suggest-api")
            await session.execute(
                text(
                    "INSERT INTO ai_documents (resource_id, caption, short_caption, tags_json, status) "
                    "VALUES (:rid, '猫耳角色', '猫耳', '[\"猫耳\"]', 'ready')"
                ),
                {"rid": rid},
            )
            await session.execute(text("INSERT INTO tags (name) VALUES ('猫耳')"))
            await session.execute(
                text("INSERT INTO ai_tags (resource_id, tag, source) VALUES (:rid, '猫耳', 'vlm')"),
                {"rid": rid},
            )
            await session.commit()
            with (
                patch.object(
                    ai_api,
                    'suggest_categories',
                    AsyncMock(return_value={rid: [{'id': 7, 'name': '猫耳', 'confidence': 0.9}]}),
                ),
                patch.object(ai_api, 'new_tag_candidates', AsyncMock(return_value={})),
            ):
                result = await ai_api.suggestions(limit=10, offset=0, session=session)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].resource_id, rid)
        self.assertEqual(result[0].categories[0].name, '猫耳')

    async def test_feedback_replaces_and_can_be_removed(self) -> None:
        vector = np.zeros(512, dtype="float32")
        vector[0] = 1
        query = vector.copy()

        async with self.factory() as session:
            resource_id = await self._resource(session, "feedback")
            await session.execute(
                text(
                    "INSERT INTO ai_vectors "
                    "(resource_id, model_id, dim, vector, source_path, updated_at) "
                    "VALUES (:rid, :model, 512, :vector, '', datetime('now'))"
                ),
                {"rid": resource_id, "model": MODEL_ID, "vector": vector.tobytes()},
            )
            await session.commit()
            service = AIService(session)
            await service.add_feedback("cat", resource_id, "relevant")
            await service.add_feedback("cat", resource_id, "irrelevant")

            rows = (
                await session.execute(
                    text(
                        "SELECT action FROM ai_search_feedback "
                        "WHERE query = 'cat' AND resource_id = :rid"
                    ),
                    {"rid": resource_id},
                )
            ).scalars().all()
            self.assertEqual(list(rows), ["irrelevant"])

            with (
                patch("app.ai.application.service.is_installed", return_value=True),
                patch("app.ai.application.service.runtime.dependency_ready", return_value=True),
                patch("app.ai.application.service.runtime.encode_text", return_value=np.stack([query])),
            ):
                result = await service.search("cat", 10)
            self.assertEqual(result.feedback, {resource_id: "irrelevant"})

            await service.remove_feedback("cat", resource_id)
            rows = (
                await session.execute(
                    text(
                        "SELECT action FROM ai_search_feedback "
                        "WHERE query = 'cat' AND resource_id = :rid"
                    ),
                    {"rid": resource_id},
                )
            ).scalars().all()
            self.assertEqual(list(rows), [])
