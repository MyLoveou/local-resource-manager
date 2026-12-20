"""F3：导入失败清理与短写事务。

覆盖三件事：
1. 单条未处理异常中止整批，失败条目不留下半成品（暂存目录/资源行）；
2. 失败后写入口计数归零、导入槽位释放，可以立刻重试；
3. 复制/ffprobe 期间不持有 SQLite 写事务（另一个连接能立即取得写锁）。
"""

from __future__ import annotations

import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import imports as imports_api
from app.library.application.import_service import ImportBatchFailed, ImportService
from app.library.application.media_probe import ProbeFields
from app.library.application.packages import layout_for
from app.library.application.schemas import ImportCreate
from app.library.domain.models import ResourceType
from app.library.infrastructure.import_job_store import ImportJobState, ImportJobStore
from app.library.infrastructure.repositories import ResourceRepository
from app.shared import maintenance
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps

_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a4944415478da63000100000500010d0a2db40000000049454e44ae426082"
)


class _Fixture(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = self.root / "library"
        self.ops = FileOps()
        self.inbox = self.root / "inbox"
        self.inbox.mkdir()

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    def _png(self, name: str, *, padded: bool = False) -> Path:
        path = self.inbox / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_PNG + (b"\x00" * 512 if padded else b""))
        return path

    def _staging_dirs(self) -> list[Path]:
        return list(self.store.rglob(".staging-*")) if self.store.exists() else []

    def _package_dirs(self) -> list[Path]:
        base = self.store / "image"
        return [p for p in base.iterdir() if p.is_dir()] if base.exists() else []


class ImportBatchFailureTests(_Fixture):
    async def test_one_failed_file_aborts_batch_and_leaves_no_leftovers(self) -> None:
        good = self._png("good.png")
        bad = self._png("bad.png", padded=True)
        service = ImportService(
            session_factory=self.factory, store_root=self.store, file_ops=self.ops, workers=1
        )

        def probe(type_, path: Path) -> ProbeFields:
            # 探针拿到的是落盘路径（staging 里的 primary.png），用体积区分坏文件。
            if path.stat().st_size != len(_PNG):
                raise RuntimeError("ffprobe 探针炸了")
            return ProbeFields()

        service._probe = probe  # type: ignore[assignment]
        job = ImportJobState(id="f3-1")
        with self.assertRaises(ImportBatchFailed) as ctx:
            await service._run_pooled(
                job, ResourceType.IMAGE, layout_for(ResourceType.IMAGE), [good, bad]
            )
        self.assertIn("bad.png", str(ctx.exception))
        self.assertIn("RuntimeError", str(ctx.exception))
        # 失败条目没有提交任何行，也没有留下暂存/包目录。
        self.assertEqual(self._staging_dirs(), [])
        self.assertEqual(len(self._package_dirs()), 1)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            self.assertEqual(await repo.count(), 1)  # 只有先成功的那条

    async def test_failed_import_releases_lock_and_can_retry(self) -> None:
        bad = self._png("bad.png", padded=True)
        store = ImportJobStore()
        service = ImportService(
            session_factory=self.factory, store_root=self.store, file_ops=self.ops, workers=1
        )

        def broken_probe(type_, path: Path) -> ProbeFields:
            raise RuntimeError("ffprobe 探针炸了")

        service._probe = broken_probe  # type: ignore[assignment]
        body = ImportCreate.model_validate(
            {"type": "image", "sourceKind": "file", "paths": [str(bad)]}
        )
        patched = (
            mock.patch.object(imports_api, "job_store", store),
            mock.patch.object(imports_api, "ImportService", lambda **_kwargs: service),
            mock.patch.object(imports_api, "get_session_factory", lambda: self.factory),
        )
        try:
            for patch in patched:
                patch.start()
            created = await imports_api.submit_import(body)
            await asyncio.gather(*imports_api._import_tasks)
            job = store.get(created.job_id)
            assert job is not None
            self.assertEqual(job.status, "failed")
            self.assertIn("ffprobe", job.error or "")
            # 写入口计数归零：迁移/备份可以立刻开始。
            self.assertTrue(maintenance.reserve_relocation())
            maintenance.finish_relocation()
            # 导入槽位释放：可以再次抢占（抢占后立即归还，模拟下一批导入开始）。
            claim = await store.create_if_idle()
            assert claim is not None
            await store.finish(claim)

            # 修好探针后重试成功，说明失败没有污染库。
            service._probe = lambda type_, path: ProbeFields()  # type: ignore[assignment]
            retry = await imports_api.submit_import(body)
            await asyncio.gather(*imports_api._import_tasks)
            retry_job = store.get(retry.job_id)
            assert retry_job is not None
            self.assertEqual(retry_job.status, "done")
            self.assertEqual(retry_job.imported, 1)
            self.assertEqual(self._staging_dirs(), [])
            self.assertTrue(maintenance.reserve_relocation())
            maintenance.finish_relocation()
        finally:
            for patch in reversed(patched):
                patch.stop()
            if maintenance.relocation_in_progress():
                maintenance.finish_relocation()


class ImportShortTransactionTests(_Fixture):
    async def test_copy_and_probe_do_not_hold_write_transaction(self) -> None:
        src = self._png("a.png")
        db_path = self.db_path
        held: dict[str, object] = {}

        def probe(type_, path: Path) -> ProbeFields:
            # 导入会话若已 flush/开写事务，这里的 BEGIN IMMEDIATE 会拿不到锁。
            conn = sqlite3.connect(db_path, timeout=0.2, isolation_level=None)
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("COMMIT")
                held["locked"] = False
            except sqlite3.OperationalError as exc:  # pragma: no cover - 回归时才触发
                held["locked"] = True
                held["error"] = str(exc)
            finally:
                conn.close()
            return ProbeFields()

        service = ImportService(
            session_factory=self.factory, store_root=self.store, file_ops=self.ops, workers=1
        )
        service._probe = probe  # type: ignore[assignment]
        job = ImportJobState(id="tx-1")
        await service.run(job, ResourceType.IMAGE, "file", [str(src)])
        self.assertEqual(job.imported, 1)
        self.assertEqual(held.get("locked"), False, held.get("error"))

    async def test_success_path_keeps_layout_and_commit(self) -> None:
        src = self._png("a.png")
        service = ImportService(
            session_factory=self.factory, store_root=self.store, file_ops=self.ops, workers=1
        )
        service._probe = lambda type_, path: ProbeFields()  # type: ignore[assignment]
        job = ImportJobState(id="ok-1")
        await service.run(job, ResourceType.IMAGE, "file", [str(src)])
        self.assertEqual((job.imported, job.skipped_error), (1, 0))
        self.assertEqual(len(list(self.store.joinpath("image").rglob("primary.png"))), 1)
        self.assertEqual(self._staging_dirs(), [])
        async with self.factory() as session:
            repo = ResourceRepository(session)
            self.assertEqual(await repo.count(), 1)

    async def test_retry_exhaustion_removes_uncommitted_package(self) -> None:
        """M3：写库重试耗尽后，已落盘的未提交包目录必须清掉。"""
        src = self._png("a.png")
        service = ImportService(
            session_factory=self.factory, store_root=self.store, file_ops=self.ops, workers=1
        )
        service._probe = lambda type_, path: ProbeFields()  # type: ignore[assignment]
        job = ImportJobState(id="m3-1")
        locked = OperationalError("UPDATE resources", {}, Exception("database is locked"))
        with mock.patch.object(
            ResourceRepository, "commit", new=mock.AsyncMock(side_effect=locked)
        ) as commit:
            await service.run(job, ResourceType.IMAGE, "file", [str(src)])
        self.assertEqual(commit.await_count, 4)
        self.assertEqual((job.imported, job.skipped_error), (0, 1))
        self.assertEqual(self._package_dirs(), [])
        self.assertEqual(self._staging_dirs(), [])
        async with self.factory() as session:
            self.assertEqual(await ResourceRepository(session).count(), 0)


if __name__ == "__main__":
    unittest.main()
