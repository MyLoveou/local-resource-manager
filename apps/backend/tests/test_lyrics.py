"""音频歌词 sidecar 读取与内嵌标签后备。"""

from __future__ import annotations

import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from mutagen.id3 import ID3, USLT
from mutagen.mp4 import MP4Tags
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.lyrics import _embedded_lyrics, _keyed_lyrics, get_lyrics
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate

# 最小 MPEG-1 Layer III 帧（128kbps/44.1kHz），4 帧足以让 mutagen 认出 MP3。
_MPEG_FRAME = b'\xff\xfb\x90\x00' + b'\x00' * 413


def _write_mp3(path: Path, texts: list[str]) -> None:
    """生成带多个 USLT 帧的最小 MP3：标签用 mutagen 写，音频帧为固定字节。"""
    tags = ID3()
    for index, text in enumerate(texts):
        lang = ('eng', 'chi', 'jpn')[index % 3]
        tags.add(USLT(encoding=3, lang=lang, desc='', text=text))
    buffer = io.BytesIO()
    tags.save(buffer, v2_version=3, padding=lambda _info: 0)
    path.write_bytes(buffer.getvalue() + _MPEG_FRAME * 4)


def _write_flac(path: Path, key: str, value: str) -> None:
    """生成只含 STREAMINFO + 一个 VORBIS_COMMENT 的最小 FLAC。"""
    sample_rate = 44100
    packed = (sample_rate << 44) | (1 << 41) | (15 << 36)
    streaminfo = (
        (4096).to_bytes(2, 'big')
        + (4096).to_bytes(2, 'big')
        + b'\x00' * 6
        + packed.to_bytes(8, 'big')
        + b'\x00' * 16
    )
    vendor = b'dsh-tests'
    entry = f'{key}={value}'.encode('utf-8')
    comment = (
        len(vendor).to_bytes(4, 'little')
        + vendor
        + (1).to_bytes(4, 'little')
        + len(entry).to_bytes(4, 'little')
        + entry
    )

    def block(kind: int, payload: bytes, last: bool) -> bytes:
        return bytes([(0x80 if last else 0) | kind]) + len(payload).to_bytes(
            3, 'big'
        ) + payload

    path.write_bytes(
        b'fLaC' + block(0, streaminfo, False) + block(4, comment, True)
    )


class LyricsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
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

    async def _audio(self, name: str = 'song.mp3', data: bytes = b'ID3') -> tuple[int, Path]:
        path = self.root / name
        path.write_bytes(data)
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.AUDIO, title='歌', status=ResourceStatus.ACTIVE)
            )
            await repo.add_file(
                resource.id,
                path=str(path),
                sha256='x',
                size=len(data),
                format_=path.suffix.lstrip('.').lower(),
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
        self.assertEqual(result.source, 'file')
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

    async def test_embedded_id3_uslt_fallback(self) -> None:
        rid, path = await self._audio('song.mp3')
        _write_mp3(path, ['[00:01.00]内嵌第一句\n[00:03.50]内嵌第二句'])
        async with self.factory() as session:
            result = await get_lyrics(rid, session)
        self.assertEqual(result.format, 'lrc')
        self.assertEqual(result.source, 'embedded')
        self.assertIn('内嵌第一句', result.content)
        self.assertIn('内嵌第二句', result.content)

    async def test_embedded_flac_lyrics_fallback(self) -> None:
        rid, path = await self._audio('song.flac')
        _write_flac(path, 'LYRICS', '[00:02.00]flac 内嵌')
        async with self.factory() as session:
            result = await get_lyrics(rid, session)
        self.assertEqual(result.format, 'lrc')
        self.assertEqual(result.source, 'embedded')
        self.assertIn('flac 内嵌', result.content)

    async def test_sidecar_preferred_over_embedded(self) -> None:
        rid, path = await self._audio('song.mp3')
        _write_mp3(path, ['[00:01.00]内嵌'])
        path.with_suffix('.lrc').write_text('[00:01.00]sidecar', encoding='utf-8')
        async with self.factory() as session:
            result = await get_lyrics(rid, session)
        self.assertEqual(result.source, 'file')
        self.assertIn('sidecar', result.content)
        self.assertNotIn('内嵌', result.content)

    def test_embedded_lyrics_skips_empty_uslt_frame(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.mp3'
            _write_mp3(path, ['', '[00:04.00]第二语言'])
            self.assertEqual(_embedded_lyrics(path), '[00:04.00]第二语言')

    def test_embedded_lyrics_flac_unsynced_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'a.flac'
            _write_flac(path, 'UNSYNCEDLYRICS', '[00:05.00]unsynced')
            self.assertEqual(_embedded_lyrics(path), '[00:05.00]unsynced')

    def test_keyed_lyrics_reads_mp4_atom(self) -> None:
        tags = MP4Tags()
        tags['\xa9lyr'] = ['[00:06.00]m4a']
        self.assertEqual(_keyed_lyrics(tags), '[00:06.00]m4a')

    def test_embedded_lyrics_bad_file_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / 'broken.mp3'
            broken.write_bytes(b'not audio')
            self.assertIsNone(_embedded_lyrics(broken))
            self.assertIsNone(_embedded_lyrics(Path(tmp) / 'missing.mp3'))
