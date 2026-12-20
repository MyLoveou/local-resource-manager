"""隐私面收口：/content 隐私门、CORS 不放行 null、解锁失败退避。

对应审查 F4（原始报告 M-1/M-2/L-2）：
1) 锁定态按 id 直接取 /content 曾是隐私锁的旁路 → 现在与列表共用 `apply_privacy`；
2) `cors_origins` 里的 "null" 让任意网页可读免鉴权端点 → 改由 file_origin 中间件
   逐请求按 token/签名放行（生产态 file:// 渲染页仍可用）；
3) 解锁无退避 → 连续失败后进程内退避，且错误信息不区分「未设置」与「密码错」。
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.shared.errors import AppError
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application import privacy
from app.library.application.import_service import ImportService
from app.library.application.packages.resource_package import default_library_store
from app.library.application.schemas import ResourcePatch
from app.library.application.use_cases import CategoryService, LibraryQueryService
from app.library.domain.models import ResourceType
from app.library.infrastructure import privacy_gate
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import (
    CategoryRepository,
    ResourceRepository,
    SavedViewRepository,
    TaskSummaryRepository,
)
from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps
from app.shared.media_auth import sign_media_path

TOKEN = "s3cret-token"
PROTECTED = "/library/resources"
VALIDATION_ONLY = "/library/resources/batch"
OVER_LIMIT_IDS = list(range(1, 202))


class _VaultCase(unittest.IsolatedAsyncioTestCase):
    """临时库 + 独立 engine；隐私闸门与 fail 计数每个用例都重置。"""

    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        self.db_path = Path(self._tmp.name).resolve() / "t.db"
        settings.db_path = self.db_path
        db_module._engine = None
        db_module._async_session_factory = None
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = default_library_store(self.db_path)
        self.ops = FileOps()
        privacy_gate.lock()
        privacy_gate.reset_failures()

    async def asyncTearDown(self) -> None:
        privacy_gate.lock()
        privacy_gate.reset_failures()
        await self.engine.dispose()
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        db_module._engine = None
        db_module._async_session_factory = None
        self._tmp.cleanup()

    def _png(self, name: str) -> Path:
        path = Path(self._tmp.name).resolve() / name
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (8, 8), (10, 20, 30)).save(path, format="PNG")
        return path

    async def _import_image(self, session, name: str = "a.png") -> int:
        repo = ResourceRepository(session)
        job = ImportJobState(id=f"j-{name}")
        await ImportService(repo, store_root=self.store, file_ops=self.ops).run(
            job, ResourceType.IMAGE, "file", [str(self._png(name))]
        )
        self.assertEqual(job.imported, 1)
        items = await repo.list(ResourceType.IMAGE, None, 10, 0, "desc")
        assert items[0].id is not None
        return items[0].id


class ContentPrivacyGateTests(_VaultCase):
    async def test_locked_content_is_404_and_unlocked_is_200(self) -> None:
        async with self.factory() as session:
            rid = await self._import_image(session)
            await ResourceRepository(session).set_private([rid], True)
            await session.commit()

        settings.token = TOKEN
        client = TestClient(app)
        url = f"/library/resources/{rid}/content"
        headers = {"Authorization": f"Bearer {TOKEN}"}

        locked = client.get(url, headers=headers)
        self.assertEqual(locked.status_code, 404)
        # 与「文件不存在」同一句话，不泄露资源是否存在
        self.assertEqual(locked.json()["message"], "file not found")

        privacy_gate.unlock()
        unlocked = client.get(url, headers=headers)
        self.assertEqual(unlocked.status_code, 200)
        self.assertTrue(len(unlocked.content) > 0)

        async with self.factory() as session:
            primary = await ResourceRepository(session).get_file_by_role(rid, "primary")
        assert primary is not None
        scoped = client.get(
            f"/library/resources/{rid}/files/{primary.id}/content", headers=headers
        )
        self.assertEqual(scoped.status_code, 200)

    async def test_private_category_hides_content_like_metadata(self) -> None:
        async with self.factory() as session:
            rid = await self._import_image(session)
            categories = CategoryService(
                CategoryRepository(session), SavedViewRepository(session)
            )
            root = await categories.create(ResourceType.IMAGE, None, "私密", 0, private=True)
            query = LibraryQueryService(
                ResourceRepository(session),
                TaskSummaryRepository(session),
                file_ops=self.ops,
                store_root=self.store,
            )
            await query.patch(rid, ResourcePatch(category_ids=[root.id]))
            await session.commit()

            resources = ResourceRepository(session)
            self.assertFalse(await resources.is_visible(rid))
            privacy_gate.unlock()
            self.assertTrue(await resources.is_visible(rid))
            privacy_gate.lock()
            self.assertFalse(await resources.is_visible(rid))

    async def test_unknown_resource_is_not_visible_while_locked(self) -> None:
        async with self.factory() as session:
            resources = ResourceRepository(session)
            self.assertFalse(await resources.is_visible(10_000))


class UnlockBackoffTests(_VaultCase):
    async def test_repeated_failures_back_off(self) -> None:
        async with self.factory() as session:
            await privacy.set_password(session, "right-pass")
            privacy_gate.lock()
            for _ in range(privacy_gate.MAX_FAILURES):
                with self.assertRaises(AppError) as ctx:
                    await privacy.unlock(session, "wrong-pass")
                self.assertEqual(ctx.exception.status_code, 403)
            with self.assertRaises(AppError) as blocked:
                # 退避窗口内即使密码正确也拒绝，避免用 429/403 差异探测密码
                await privacy.unlock(session, "right-pass")
            self.assertEqual(blocked.exception.status_code, 429)
            self.assertIn("retry-after", {k.lower() for k in (blocked.exception.headers or {})})
            self.assertFalse(privacy_gate.is_unlocked())

            privacy_gate.reset_failures()
            await privacy.unlock(session, "right-pass")
            self.assertTrue(privacy_gate.is_unlocked())

    async def test_unconfigured_vault_error_matches_wrong_password(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(AppError) as unconfigured:
                await privacy.unlock(session, "whatever")
            await privacy.set_password(session, "right-pass")
            privacy_gate.lock()
            with self.assertRaises(AppError) as wrong:
                await privacy.unlock(session, "nope-pass")
        self.assertEqual(unconfigured.exception.status_code, wrong.exception.status_code)
        self.assertEqual(unconfigured.exception.detail, wrong.exception.detail)


class FileOriginCorsTests(unittest.TestCase):
    """生产态渲染页是 file://，Origin 为 "null"；只对已带 token 的请求放行。"""

    def setUp(self) -> None:
        self._previous_token = settings.token
        self._previous_db = settings.db_path
        settings.token = TOKEN
        # 这些用例走真实 app 的路由；CI 没有本地 data/library.db，必须自带一个已迁移
        # 的临时库，否则 GET /library/resources 会因 no such table 500（与分片顺序相关）。
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        settings.db_path = Path(self._tmp.name).resolve() / "t.db"
        db_module._engine = None
        db_module._async_session_factory = None
        conn = sqlite3.connect(settings.db_path)
        migrate(conn)
        conn.close()

    def tearDown(self) -> None:
        settings.token = self._previous_token
        settings.db_path = self._previous_db
        db_module._engine = None
        db_module._async_session_factory = None
        self._tmp.cleanup()

    def _client(self) -> TestClient:
        return TestClient(app)

    def test_config_does_not_allow_null_origin(self) -> None:
        self.assertNotIn("null", settings.cors_origins)
        self.assertNotIn("*", settings.cors_origins)

    def test_null_origin_without_token_gets_no_cors_header(self) -> None:
        res = self._client().get(PROTECTED, headers={"Origin": "null"})
        self.assertEqual(res.status_code, 401)
        self.assertIsNone(res.headers.get("access-control-allow-origin"))

    def test_null_origin_with_token_keeps_working(self) -> None:
        # 走「鉴权后才 422」的端点，证明请求确实到达路由（打包版渲染进程可用）
        res = self._client().post(
            VALIDATION_ONLY,
            json={"action": "trash", "ids": OVER_LIMIT_IDS},
            headers={"Origin": "null", "Authorization": f"Bearer {TOKEN}"},
        )
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "null")

    def test_null_origin_preflight_is_answered(self) -> None:
        res = self._client().options(
            PROTECTED,
            headers={
                "Origin": "null",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        self.assertEqual(res.status_code, 204)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "null")

    def test_dev_origin_still_works(self) -> None:
        res = self._client().options(
            PROTECTED,
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.headers.get("access-control-allow-origin"), "http://localhost:5173"
        )

    def test_null_origin_without_token_is_closed(self) -> None:
        """无 token 时 null-Origin 不能自证身份 → 不补 CORS 头（R1）。

        包括伪造 `exp`/`sig` 也不能放行：无 token 时 `verify_media_path` 是
        「全放行」语义，不能拿来判可信。
        """
        settings.token = ""
        client = self._client()
        plain = client.get(PROTECTED, headers={"Origin": "null"})
        self.assertEqual(plain.status_code, 200)  # 鉴权关闭，路由照常可达
        self.assertIsNone(plain.headers.get("access-control-allow-origin"))
        forged = client.get(
            f"{PROTECTED}?exp=9999999999&sig={'0' * 64}", headers={"Origin": "null"}
        )
        self.assertIsNone(forged.headers.get("access-control-allow-origin"))

    def test_null_origin_media_signature_still_works(self) -> None:
        """token 存在时媒体签名链不受影响：签名 URL 仍然补 ACAO。"""
        signed = sign_media_path("/library/resources/1/content")
        assert signed is not None and "sig=" in signed
        res = self._client().get(signed, headers={"Origin": "null"})
        self.assertEqual(res.headers.get("access-control-allow-origin"), "null")

    def test_null_origin_tampered_media_signature_is_closed(self) -> None:
        res = self._client().get(
            f"/library/resources/1/content?exp=9999999999&sig={'0' * 64}",
            headers={"Origin": "null"},
        )
        self.assertIsNone(res.headers.get("access-control-allow-origin"))
