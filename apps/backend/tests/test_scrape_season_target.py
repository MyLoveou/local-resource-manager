"""季刮削目标：任务记录、路由透传、预览旧值、作品级同步第 1 季。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
    WorkCatalog,
)
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.api import router as scrape_router
from app.scrape.application.apply import apply_scrape_detail
from app.scrape.application.jobs import (
    ScrapeError,
    create_or_reuse_job,
    preview_candidate,
    run_search,
)
from app.scrape.application.providers.base import MetadataProvider, ScrapeDetail, SearchHit
from app.scrape.application.schemas import ScrapeSelect
from app.scrape.infrastructure.repo import ScrapeRepository
from app.shared.db.migrations import migrate


class FakeProvider(MetadataProvider):
    def __init__(self) -> None:
        self.hits = [SearchHit(title="第二季", key="fake:2", source="fake", relevance=1.0)]
        self.payload = ScrapeDetail(
            title="作品 第二季",
            synopsis="第二季简介",
            tags=[],
            poster_url=None,
            catalog=WorkCatalog(original_title="Season Two", source="fake", source_id="2"),
            source_ref="fake:2",
        )

    async def search(self, query: str) -> list[SearchHit]:
        return list(self.hits)

    async def detail(self, key: str) -> ScrapeDetail:
        return self.payload


class SeasonTargetTests(unittest.IsolatedAsyncioTestCase):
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
        self.fake = FakeProvider()
        self.patches = [
            patch("app.scrape.application.jobs.providers_for", return_value=[self.fake]),
            patch("app.scrape.application.jobs.provider_for_key", return_value=self.fake),
        ]
        for item in self.patches:
            item.start()

    async def asyncTearDown(self) -> None:
        for item in self.patches:
            item.stop()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _anime(self, session, title: str = "作品") -> Resource:
        repo = ResourceRepository(session)
        created = await repo.create(
            Resource(type=ResourceType.ANIME, title=title, status=ResourceStatus.ACTIVE)
        )
        await repo.add_season(created.id, 1, sort_index=1)
        await repo.add_season(created.id, 2, title="作品 II", sort_index=2)
        return created

    async def _search(self, session, resource_id: int, *, season: int) -> tuple[int, int]:
        job = await create_or_reuse_job(session, resource_id, query="作品 II", season=season)
        await run_search(session, job.id)
        cands = await ScrapeRepository(session).list_candidates(job.id)
        return job.id, cands[0].id

    async def test_job_records_season_and_reuse_is_per_target(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            season_job = await create_or_reuse_job(session, created.id, season=2)
            self.assertEqual(season_job.season, 2)
            work_job = await create_or_reuse_job(session, created.id)
            self.assertIsNone(work_job.season)
            self.assertNotEqual(season_job.id, work_job.id)

    async def test_missing_season_rejected_on_create(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            with self.assertRaises(ScrapeError) as ctx:
                await create_or_reuse_job(session, created.id, season=9)
            self.assertEqual(ctx.exception.status_code, 422)

    async def test_route_select_writes_only_target_season(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            job_id, candidate_id = await self._search(session, created.id, season=2)
            await scrape_router.select_job_candidate(
                job_id,
                ScrapeSelect(candidateId=candidate_id, season=2),
                session=session,
            )
            repo = ResourceRepository(session)
            fresh = await repo.get(created.id)
            self.assertEqual(fresh.title, "作品")
            first = await repo.get_season(created.id, 1)
            second = await repo.get_season(created.id, 2)
            self.assertIsNone(first.catalog_json)
            self.assertIn("Season Two", second.catalog_json or "")
            self.assertEqual(second.title, "作品 第二季")
            self.assertEqual(second.scraped_source, "fake:2")
            self.assertIsNotNone(second.last_scraped_at)

    async def test_preview_current_reads_season(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            job_id, candidate_id = await self._search(session, created.id, season=2)
            preview = await preview_candidate(session, job_id, candidate_id)
            self.assertEqual(preview.current.title, "作品 II")
            self.assertIsNone(preview.current.author)
            self.assertEqual(preview.current.tags, [])
            self.assertEqual(preview.title, "作品 第二季")

    async def test_work_level_apply_syncs_first_season(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            resources = ResourceRepository(session)
            await apply_scrape_detail(
                resources,
                created,
                self.fake.payload,
                apply_cover=False,
                apply_tags=False,
            )
            fresh = await resources.get(created.id)
            self.assertEqual(fresh.title, "作品 第二季")
            first = await resources.get_season(created.id, 1)
            self.assertIn("Season Two", first.catalog_json or "")
            self.assertEqual(first.synopsis, "第二季简介")
            self.assertEqual(first.scraped_source, "fake:2")

    async def test_work_level_apply_keeps_existing_season_catalog(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            resources = ResourceRepository(session)
            first = await resources.get_season(created.id, 1)
            own = WorkCatalog(original_title="Own Season One", source="manual", source_id="1")
            await session.execute(
                text("UPDATE seasons SET catalog_json = :c WHERE id = :id"),
                {"c": own.model_dump_json(), "id": first.id},
            )
            await session.commit()
            session.expire_all()
            await apply_scrape_detail(
                resources,
                created,
                self.fake.payload,
                apply_cover=False,
                apply_tags=False,
            )
            first = await resources.get_season(created.id, 1)
            self.assertIn("Own Season One", first.catalog_json or "")

    async def test_season_apply_merges_existing_catalog(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            resources = ResourceRepository(session)
            second = await resources.get_season(created.id, 2)
            own = WorkCatalog(name_cn="保留的中文名", infobox=[{"key": "话数", "value": "24"}])
            await session.execute(
                text("UPDATE seasons SET catalog_json = :c WHERE id = :id"),
                {"c": own.model_dump_json(), "id": second.id},
            )
            await session.commit()
            session.expire_all()
            await apply_scrape_detail(
                resources,
                created,
                self.fake.payload,
                apply_cover=False,
                apply_tags=False,
                season=2,
            )
            session.expire_all()
            merged = await resources.get_season(created.id, 2)
            self.assertIn("Season Two", merged.catalog_json or "")
            self.assertIn("保留的中文名", merged.catalog_json or "")
            self.assertIn("话数", merged.catalog_json or "")

    async def test_resource_payload_exposes_season_catalog(self) -> None:
        async with self.factory() as session:
            created = await self._anime(session)
            resources = ResourceRepository(session)
            await apply_scrape_detail(
                resources,
                created,
                self.fake.payload,
                apply_cover=False,
                apply_tags=False,
            )
            fresh = await resources.get(created.id)
            dumped = fresh.model_dump(by_alias=True)
            first = next(s for s in dumped["seasons"] if s["seasonNumber"] == 1)
            self.assertEqual(first["catalog"]["originalTitle"], "Season Two")
            self.assertEqual(first["scrapedSource"], "fake:2")
            self.assertIsNotNone(first["lastScrapedAt"])

    def test_season_catalog_is_in_api_model(self) -> None:
        from app.library.domain.models import SeriesSeason

        payload = SeriesSeason(
            id=1,
            season_number=2,
            title="t",
            catalog=WorkCatalog(name_cn="中文名"),
            synopsis="简介",
            cover_url="/u",
            has_cover=True,
            scraped_source="bangumi:1",
            last_scraped_at="2026-11-22 12:00:00",
        ).model_dump(by_alias=True)
        self.assertEqual(payload["catalog"]["nameCn"], "中文名")
        self.assertEqual(payload["coverUrl"], "/u")
        self.assertTrue(payload["hasCover"])
        self.assertEqual(payload["scrapedSource"], "bangumi:1")


if __name__ == "__main__":
    unittest.main()
