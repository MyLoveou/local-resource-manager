"""媒资筛选：分辨率/时长/音轨字段贯通到 SQL。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.domain.media_filters import MediaFilters
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class MediaFilterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db = self.root / 't.db'
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{db.as_posix()}')
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _video(self, title: str, **fields: object) -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.VIDEO, title=title, status=ResourceStatus.ACTIVE)
            )
            rid = int(resource.id)
            path = self.root / f'{rid}.mp4'
            path.write_bytes(b'mp4')
            await repo.add_file(
                rid,
                path=str(path),
                sha256=None,
                size=path.stat().st_size,
                format_='mp4',
                role='primary',
                **fields,  # type: ignore[arg-type]
                commit=False,
            )
            await session.commit()
            return rid

    async def test_filters_by_resolution_duration_audio(self) -> None:
        hd = await self._video(
            'hd',
            width=1920,
            height=1080,
            duration=120,
            codec='h264',
            audio_codec='aac',
            bitrate=4_000_000,
            fps=30,
        )
        await self._video(
            'sd',
            width=640,
            height=480,
            duration=30,
            codec='hevc',
            audio_codec='opus',
            bitrate=800_000,
            fps=24,
        )
        async with self.factory() as session:
            repo = ResourceRepository(session)
            rows = await repo.list(
                type_=ResourceType.VIDEO,
                media=MediaFilters(min_width=1200, min_duration=60, audio_codec='AAC'),
            )
        self.assertEqual([row.id for row in rows], [hd])

    async def test_audio_language_and_codec_case_insensitive(self) -> None:
        rid = await self._video('lang', audio_codec='EAC3', audio_language='JPN')
        async with self.factory() as session:
            repo = ResourceRepository(session)
            rows = await repo.list(
                type_=ResourceType.VIDEO,
                media=MediaFilters(audio_codec='eac3', audio_language='jpn'),
            )
        self.assertEqual([row.id for row in rows], [rid])

    def test_validate_rejects_reversed_ranges(self) -> None:
        with self.assertRaisesRegex(ValueError, 'minimum'):
            MediaFilters(min_width=1920, max_width=1280).validate()
        with self.assertRaisesRegex(ValueError, 'minimum'):
            MediaFilters(min_duration=100, max_duration=10).validate()

    def test_inactive_when_empty(self) -> None:
        self.assertFalse(MediaFilters().active)
        self.assertTrue(MediaFilters(codec='h264').active)
