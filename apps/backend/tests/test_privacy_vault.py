"""隐私库：密码设置、解锁闸门与私有资源隔离。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.application import privacy
from app.library.application.import_service import ImportService
from app.library.application.schemas import ResourceSortField
from app.library.application.use_cases import LibraryQueryService
from app.library.domain.models import ResourceType
from app.library.infrastructure import privacy_gate
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository
from app.settings.infrastructure.settings_repo import SettingsRepository
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps

_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a4944415478da63000100000500010d0a2db40000000049454e44ae426082"
)


class PrivacyVaultTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")

        @event.listens_for(self.engine.sync_engine, "connect")
        def _on_connect(dbapi_conn, _record) -> None:
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = self.root / "library"
        self.ops = FileOps()
        privacy_gate.lock()

    async def asyncTearDown(self) -> None:
        privacy_gate.lock()
        await self.engine.dispose()
        self._tmp.cleanup()

    def _png(self, name: str) -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        # 追加几个字节区分 sha256，否则同目录的第二个文件会被导入去重跳过。
        path.write_bytes(_PNG + f"\n{name}".encode("utf-8"))
        return path

    def _svc(self, session) -> LibraryQueryService:
        return LibraryQueryService(
            ResourceRepository(session),
            TaskSummaryRepository(session),
            file_ops=self.ops,
            store_root=self.store,
        )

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

    async def _total(self, svc: LibraryQueryService, private: bool = False) -> int:
        page = await svc.list_page(
            ResourceType.IMAGE, None, 10, 0, ResourceSortField.CREATED_AT, "desc", private=private
        )
        return page.total

    async def test_state_starts_unconfigured(self) -> None:
        async with self.factory() as session:
            state = await privacy.state(session)
        self.assertFalse(state.configured)
        self.assertFalse(state.unlocked)

    async def test_set_password_marks_configured_and_unlocks(self) -> None:
        async with self.factory() as session:
            state = await privacy.set_password(session, "s3cret-pass")
            payload = await SettingsRepository(session).get_json(privacy.KEY)
        self.assertTrue(state.configured)
        self.assertTrue(state.unlocked)
        self.assertTrue(payload.get("hash"))
        self.assertNotIn("s3cret-pass", str(payload))

    async def test_short_password_rejected_422(self) -> None:
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await privacy.set_password(session, "12345")
        self.assertEqual(ctx.exception.status_code, 422)

    async def test_unlock_rejects_wrong_password(self) -> None:
        async with self.factory() as session:
            await privacy.set_password(session, "right-pass")
            privacy.lock()
            with self.assertRaises(HTTPException) as ctx:
                await privacy.unlock(session, "wrong-pass")
            self.assertEqual(ctx.exception.status_code, 403)
            self.assertFalse(privacy_gate.is_unlocked())
            await privacy.unlock(session, "right-pass")
            self.assertTrue(privacy_gate.is_unlocked())

    async def test_unlock_on_unconfigured_vault_is_indistinguishable(self) -> None:
        # 未设置密码与密码错误必须同一条 403：不泄露隐私库是否存在
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await privacy.unlock(session, "whatever")
            await privacy.set_password(session, "right-pass")
            privacy.lock()
            with self.assertRaises(HTTPException) as ctx2:
                await privacy.unlock(session, "wrong-pass")
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(ctx.exception.status_code, ctx2.exception.status_code)
        self.assertEqual(ctx.exception.detail, ctx2.exception.detail)

    async def test_change_password_requires_current(self) -> None:
        async with self.factory() as session:
            await privacy.set_password(session, "first-pass")
            with self.assertRaises(HTTPException) as ctx:
                await privacy.set_password(session, "second-pass")
            self.assertEqual(ctx.exception.status_code, 403)
            with self.assertRaises(HTTPException) as ctx2:
                await privacy.set_password(session, "second-pass", "bad-current")
            self.assertEqual(ctx2.exception.status_code, 403)
            await privacy.set_password(session, "second-pass", "first-pass")
            privacy.lock()
            await privacy.unlock(session, "second-pass")

    async def test_hide_requires_configured_password(self) -> None:
        async with self.factory() as session:
            rid = await self._import_image(session)
            with self.assertRaises(HTTPException) as ctx:
                await self._svc(session).batch("hide", [rid])
        self.assertEqual(ctx.exception.status_code, 409)

    async def test_locked_list_hides_private_resources(self) -> None:
        async with self.factory() as session:
            await privacy.set_password(session, "vault-pass")
            hidden = await self._import_image(session, "hidden.png")
            await self._import_image(session, "visible.png")
            svc = self._svc(session)
            result = await svc.batch("hide", [hidden])
            self.assertEqual(len(result.ok), 1)
            self.assertEqual(result.failed, [])
            privacy.lock()
            self.assertEqual(await self._total(svc), 1)
            await privacy.unlock(session, "vault-pass")
            self.assertEqual(await self._total(svc), 2)
            self.assertEqual(await self._total(svc, private=True), 1)

    async def test_private_list_requires_unlock(self) -> None:
        async with self.factory() as session:
            rid = await self._import_image(session)
            svc = self._svc(session)
            with self.assertRaises(HTTPException) as ctx:
                await privacy.require_unlocked(session)
            self.assertEqual(ctx.exception.status_code, 409)
            await privacy.set_password(session, "vault-pass")
            await svc.batch("hide", [rid])
            privacy.lock()
            with self.assertRaises(HTTPException) as ctx2:
                await privacy.require_unlocked(session)
            self.assertEqual(ctx2.exception.status_code, 403)
            # 普通列表在锁定态看不到它；private 列表是解锁后入口，闸门在 API 层。
            self.assertEqual(await self._total(svc), 0)
            await privacy.unlock(session, "vault-pass")
            self.assertEqual(await self._total(svc, private=True), 1)
            self.assertEqual(await self._total(svc), 1)

    async def test_unhide_restores_visibility(self) -> None:
        async with self.factory() as session:
            await privacy.set_password(session, "vault-pass")
            rid = await self._import_image(session, "back.png")
            svc = self._svc(session)
            await svc.batch("hide", [rid])
            privacy.lock()
            self.assertEqual(await self._total(svc), 0)
            await privacy.unlock(session, "vault-pass")
            result = await svc.batch("unhide", [rid])
            self.assertEqual(len(result.ok), 1)
            self.assertEqual(await self._total(svc, private=True), 0)
            self.assertEqual(await self._total(svc), 1)

    async def test_unhide_unknown_id_reports_failure(self) -> None:
        async with self.factory() as session:
            await privacy.set_password(session, "vault-pass")
            result = await self._svc(session).batch("unhide", [99999])
        self.assertEqual(result.ok, [])
        self.assertEqual([item.id for item in result.failed], [99999])
