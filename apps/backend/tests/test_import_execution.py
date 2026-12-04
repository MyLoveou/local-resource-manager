import asyncio
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.library.api import imports
from app.library.application.schemas import ImportCreate
from app.library.application.import_service import ImportService
from app.library.application.packages import layout_for
from app.library.domain.models import ResourceType
from app.library.infrastructure.import_job_store import ImportJobStore
from app.shared.maintenance import finish_relocation, reserve_relocation


class ImportExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def test_relocation_waits_for_the_submitted_import_worker(self) -> None:
        release_worker = asyncio.Event()
        store = ImportJobStore()
        body = ImportCreate.model_validate({"type": "image", "sourceKind": "file", "paths": [__file__]})

        async def execute(job, *_args):
            await release_worker.wait()
            await store.finish(job)

        with patch.object(imports, "job_store", store), patch.object(imports, "_execute", execute):
            await imports.create_import(body)
            try:
                reserved = reserve_relocation()
                if reserved:
                    finish_relocation()
                self.assertFalse(reserved)
            finally:
                release_worker.set()
                await asyncio.gather(*imports._import_tasks)
        self.assertTrue(reserve_relocation())
        finish_relocation()

    async def test_cancellation_finishes_started_item_without_claiming_the_next(self) -> None:
        @asynccontextmanager
        async def session_factory():
            yield object()

        store = ImportJobStore()
        job = await store.create_if_idle()
        assert job is not None
        service = ImportService(session_factory=session_factory, workers=1)
        imported = []

        async def ingest(_repository, progress, _type, _layout, source, **_kwargs):
            imported.append(source.name)
            progress.cancel_requested = True

        with patch.object(service, "_ingest_one", side_effect=ingest):
            await service._run_pooled(
                job, ResourceType.IMAGE, layout_for(ResourceType.IMAGE),
                [Path("first.png"), Path("second.png")],
            )
        self.assertEqual(imported, ["first.png"])
        self.assertEqual(job.done, 1)

    async def test_task_start_failure_unlocks_import_even_if_failure_write_fails(self) -> None:
        @asynccontextmanager
        async def session_factory():
            yield object()

        store = ImportJobStore()
        job = await store.create_if_idle()
        assert job is not None
        body = ImportCreate.model_validate({"type": "image", "sourceKind": "file", "paths": ["fixture.png"]})
        with (
            patch.object(imports, "job_store", store),
            patch.object(imports, "get_session_factory", return_value=session_factory),
            patch.object(imports.tasks, "create", AsyncMock(return_value="fixture-task")),
            patch.object(imports.tasks, "start", AsyncMock(side_effect=RuntimeError("database locked"))),
            patch.object(imports.tasks, "fail", AsyncMock(side_effect=RuntimeError("database still locked"))),
        ):
            await imports._execute(job, body)
        self.assertEqual((job.status, job.phase, job.error), ("failed", "failed", "database locked"))
        self.assertIsNotNone(await store.create_if_idle())
