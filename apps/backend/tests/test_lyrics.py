"""音频歌词 sidecar 读取。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.lyrics import get_lyrics
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate


class LyricsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        db_path = self.root / 't.db'
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f'sqlite+aiosqlite:///{db_path.as_posix()}')
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _audio(self, name: str = 'song.mp3') -> tuple[int, Path]:
        path = self.root / name
        path.write_bytes(b'ID3')
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.AUDIO, title='歌', status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                resource.id,
                path=str(path),
                sha256='x',
                size=3,
                format_='mp3',
                role='primary',
                commit=True,
            )
        return int(resource.id), path

    async def test_reads_lrc_sidecar(self) -> None:
        rid, path = await self._audio()
        path.with_suffix('.lrc').write_text('[00:01.00]第一句\n[00:03.50]第二句', encoding='utf-8')
        async with self.factory() as session:
            result = await get_lyrics(rid, session)
        self.assertEqual(result.format, 'lrc')
        self.assertIn('第一句', result.content)

    async def test_reads_uppercase_vtt(self) -> None:
        rid, path = await self._audio()
        path.with_suffix('.VTT').write_text('WEBVTT\n\n00:00.000 --> 00:02.000\nhi', encoding='utf-8')
        async with self.factory() as session:
            result = await get_lyrics(rid, session)
        self.assertEqual(result.format, 'vtt')

    async def test_missing_sidecar_and_wrong_type(self) -> None:
        rid, _ = await self._audio()
        async with self.factory() as session:
            with self.assertRaises(HTTPException) as ctx:
                await get_lyrics(rid, session)
            self.assertEqual(ctx.exception.status_code, 404)
            with self.assertRaises(HTTPException):
                await get_lyrics(9999, session)
