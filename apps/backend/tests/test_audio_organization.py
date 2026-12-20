"""音频组织：迁移后导入、本地实体、查询、时间线、手工归属与曲序。"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.audio import organize_existing_audio
from app.library.application.audio_tags import AudioTags, extract_audio_tags
from app.library.application.import_service import ImportService
from app.library.application.media_probe import ProbeFields, probe_media
from app.library.domain.audio import (
    AudioAlbumNotFoundError,
    AudioTrackPatch,
)
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.orm import FileRow, ResourceRow
from app.library.infrastructure.orm_audio import AudioAlbumRow, AudioTrackRow
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps


class AudioDatabaseTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = self.root / "library"

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _local_track(
        self,
        repo: ResourceRepository,
        *,
        title: str,
        album: str | None,
        artist: str | None,
        album_artist: str | None = None,
        track: int | None = None,
        disc: int | None = None,
        date: str | None = None,
        duration: float | None = None,
    ) -> tuple[int, int | None]:
        resource = await repo.create(
            Resource(type=ResourceType.AUDIO, title=title, author=album_artist or artist)
        )
        assert resource.id is not None
        if duration is not None:
            await repo.add_file(
                resource.id,
                path=str(self.root / f"{resource.id}.mp3"),
                sha256=f"organization-fixture-{resource.id}",
                size=64,
                role="primary",
                format_="mp3",
                duration=duration,
            )
        album_id = await repo.ingest_local_audio(
            resource.id,
            AudioTags(
                title=title,
                artist=artist,
                album_artist=album_artist,
                album=album,
                track_number=track,
                disc_number=disc,
                date=date,
            ),
            fallback_title=title,
        )
        await repo.session.commit()
        return resource.id, album_id


class AudioProbeTagTests(unittest.IsolatedAsyncioTestCase):
    async def test_ffprobe_audio_tags_are_normalized_and_video_unchanged(self) -> None:
        payload = {
            "streams": [
                {
                    "codec_type": "audio",
                    "codec_name": "flac",
                    "channels": 2,
                    "tags": {"language": "jpn"},
                }
            ],
            "format": {
                "duration": "123.5",
                "bit_rate": "900000",
                "tags": {
                    "TITLE": "Song",
                    "artist": "Track Artist",
                    "album_artist": "Album Artist",
                    "ALBUM": "Record",
                    "track": "03/12",
                    "disc": "2/2",
                    "date": "2024-05-03",
                },
            },
        }

        def fake_run(command, **_kwargs):
            return type("R", (), {"returncode": 0, "stdout": json.dumps(payload).encode(), "stderr": b""})()

        with (
            patch("app.library.application.media_probe.shutil.which", return_value="ffprobe"),
            patch("app.library.application.media_probe.subprocess.run", side_effect=fake_run),
        ):
            audio = probe_media(ResourceType.AUDIO, Path("song.flac"))
            video = probe_media(ResourceType.VIDEO, Path("clip.mp4"))
        self.assertEqual(audio.duration, 123.5)
        self.assertEqual(audio.codec, "flac")
        self.assertEqual(
            audio.audio_tags,
            AudioTags(
                title="Song",
                artist="Track Artist",
                album_artist="Album Artist",
                album="Record",
                track_number=3,
                disc_number=2,
                date="2024-05-03",
            ),
        )
        self.assertIsNone(video.audio_tags)
        self.assertEqual(video.audio_codec, "flac")
        self.assertEqual(extract_audio_tags({"year": "2024-05"}).date, "2024-05")
        self.assertEqual(extract_audio_tags({"date": "2024-05-??"}).date, "2024-05")
        self.assertIsNone(extract_audio_tags({"track": "0/12"}).track_number)
        self.assertIsNone(extract_audio_tags({"date": "2024-13-01"}).date)


class AudioImportOrganizationTests(AudioDatabaseTestCase):
    async def test_import_creates_local_album_artists_tracks_and_leaves_single(self) -> None:
        source_dir = self.root / "sources"
        source_dir.mkdir()
        names = ["01-opening.mp3", "02-second.mp3", "03-loose.mp3"]
        paths = []
        for name in names:
            path = source_dir / name
            path.write_bytes(b"not-real-audio-" + name.encode())
            paths.append(str(path))
        probes = iter(
            [
                ProbeFields(
                    duration=120.5,
                    codec="mp3",
                    audio_codec="mp3",
                    audio_tags=AudioTags(
                        title="Opening",
                        artist="Singer",
                        album_artist="Band",
                        album="Record One",
                        track_number=1,
                        disc_number=1,
                        date="2024-05-03",
                    ),
                ),
                ProbeFields(
                    duration=100.0,
                    codec="mp3",
                    audio_codec="mp3",
                    audio_tags=AudioTags(
                        title="Second",
                        artist="Singer",
                        album_artist="Band",
                        album="Record One",
                        track_number=2,
                        disc_number=1,
                        date="2024-05-03",
                    ),
                ),
                ProbeFields(
                    duration=60.0,
                    codec="mp3",
                    audio_codec="mp3",
                    audio_tags=AudioTags(title="Loose Song", artist="Solo"),
                ),
            ]
        )
        async with self.factory() as session:
            repo = ResourceRepository(session)
            service = ImportService(
                repo,
                store_root=self.store,
                file_ops=FileOps(),
                probe=lambda _type, _path: next(probes),
            )
            job = ImportJobState(id="audio-import")
            await service.run(
                job, ResourceType.AUDIO, "file", paths, auto_scrape=False
            )
            self.assertEqual(job.imported, 3)
            resources = (
                await session.execute(
                    select(ResourceRow)
                    .where(ResourceRow.type == "audio")
                    .order_by(ResourceRow.id)
                )
            ).scalars().all()
            self.assertEqual([row.title for row in resources], ["Opening", "Second", "Loose Song"])
            self.assertEqual([row.author for row in resources], ["Band", "Band", "Solo"])

            albums = await repo.list_audio_albums()
            self.assertEqual(albums.total, 1)
            album = albums.items[0]
            self.assertEqual(album.title, "Record One")
            self.assertEqual(album.release_date, "2024-05-03")
            self.assertEqual(album.track_count, 2)
            self.assertAlmostEqual(album.total_duration, 220.5)
            self.assertEqual([artist.name for artist in album.artists], ["Band"])
            detail = await repo.get_audio_album(album.id)
            assert detail is not None
            self.assertEqual([track.title for track in detail.tracks], ["Opening", "Second"])
            self.assertEqual([track.track_number for track in detail.tracks], [1, 2])
            self.assertEqual(
                [[artist.name for artist in track.artists] for track in detail.tracks],
                [["Singer"], ["Singer"]],
            )

            loose = await session.get(AudioTrackRow, resources[2].id)
            assert loose is not None
            self.assertIsNone(loose.album_id)
            self.assertEqual(loose.title, "Loose Song")
            artists = await repo.list_audio_artists()
            by_name = {item.name: item for item in artists.items}
            self.assertEqual(set(by_name), {"Band", "Singer", "Solo"})
            self.assertEqual(by_name["Band"].album_count, 1)
            self.assertEqual(by_name["Band"].track_count, 0)
            self.assertEqual(by_name["Singer"].track_count, 2)
            self.assertEqual(by_name["Solo"].track_count, 1)
            singer = await repo.get_audio_artist(by_name["Singer"].id)
            assert singer is not None
            self.assertEqual([item.title for item in singer.albums], ["Record One"])
            search = await repo.list_audio_albums(q="Band")
            self.assertEqual(search.total, 1)
            file_rows = (await session.execute(select(FileRow))).scalars().all()
            self.assertEqual(len(file_rows), 3)

    async def test_local_album_reuse_is_scoped_by_album_artist(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            _, first = await self._local_track(
                repo, title="A", album="Same Title", artist="One", track=1, date="2020"
            )
            _, second = await self._local_track(
                repo, title="B", album="Same Title", artist="Two", track=1, date="2020"
            )
            self.assertNotEqual(first, second)
            _, third = await self._local_track(
                repo, title="C", album="Same Title", artist="One", track=2, date="2020"
            )
            self.assertEqual(first, third)
            page = await repo.list_audio_albums()
            self.assertEqual(page.total, 2)


class AudioTimelineTests(AudioDatabaseTestCase):
    async def test_partial_dates_desc_grouping_unknown_and_keyset(self) -> None:
        expected_titles = ["B", "A", "C", "D", "E"]
        expected_dates = ["2024-05-03", "2024-05-03", "2024-05", "2023", None]
        async with self.factory() as session:
            repo = ResourceRepository(session)
            for index, (album, date) in enumerate(
                zip("ABCDE", ["2024-05-03", "2024-05-03", "2024-05", "2023", None])
            ):
                await self._local_track(
                    repo,
                    title=f"Track {album}",
                    album=f"Album {album}",
                    artist=f"Artist {index}",
                    track=1,
                    date=date,
                )

            seen: list[str] = []
            seen_dates: list[str | None] = []
            cursor: str | None = None
            pages = 0
            while True:
                page = await repo.audio_timeline(limit=2, cursor=cursor)
                pages += 1
                self.assertEqual(page.total, 5)
                for day in page.days:
                    for item in day.albums:
                        seen.append(item.title[-1])
                        seen_dates.append(item.release_date)
                        self.assertEqual(item.release_date, day.date)
                for item in page.unknown_albums:
                    seen.append(item.title[-1])
                    seen_dates.append(None)
                if not page.has_more:
                    self.assertIsNone(page.next_cursor)
                    break
                self.assertIsNotNone(page.next_cursor)
                cursor = page.next_cursor
            self.assertEqual(pages, 3)
            self.assertEqual(seen, expected_titles)
            self.assertEqual(seen_dates, expected_dates)

            page = await repo.audio_timeline(limit=2)
            self.assertEqual([day.date for day in page.days], ["2024-05-03"])
            self.assertEqual([album.title[-1] for album in page.days[0].albums], ["B", "A"])
            self.assertEqual(page.unknown_count, 0)
            unknown_page = await repo.audio_timeline(limit=2, cursor=page.next_cursor)
            self.assertEqual([day.date for day in unknown_page.days], ["2024-05", "2023"])
            final_page = await repo.audio_timeline(limit=2, cursor=unknown_page.next_cursor)
            self.assertEqual(final_page.days, [])
            self.assertEqual([album.title[-1] for album in final_page.unknown_albums], ["E"])
            self.assertEqual(final_page.unknown_count, 1)
            self.assertFalse(final_page.has_more)

            year_page = await repo.audio_timeline(limit=10, year=2024)
            self.assertEqual(year_page.total, 3)
            self.assertEqual(
                [album.title[-1] for day in year_page.days for album in day.albums],
                ["B", "A", "C"],
            )
            month_page = await repo.audio_timeline(limit=10, year=2024, month=5)
            self.assertEqual(month_page.total, 3)
            with self.assertRaises(ValueError):
                await repo.audio_timeline(limit=10, cursor="not-base64")


class AudioTrackPatchTests(AudioDatabaseTestCase):
    async def test_patch_uses_album_id_and_touches_revisions(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            track_id, source_id = await self._local_track(
                repo, title="Move Me", album="Source Album", artist="RA", track=1, date="2020"
            )
            stay_id, target_id = await self._local_track(
                repo, title="Stay", album="Target Album", artist="RB", track=1, date="2021"
            )
            assert source_id is not None and target_id is not None
            source_before = await session.get(AudioAlbumRow, source_id)
            target_before = await session.get(AudioAlbumRow, target_id)
            assert source_before is not None and target_before is not None
            source_rev, target_rev = source_before.revision, target_before.revision

            result = await repo.patch_audio_track(
                track_id, AudioTrackPatch(album_id=target_id, disc_number=2, track_number=1)
            )
            self.assertEqual((result.album_id, result.disc_number, result.track_number), (target_id, 2, 1))
            await session.refresh(source_before)
            await session.refresh(target_before)
            self.assertEqual(source_before.revision, source_rev + 1)
            self.assertEqual(target_before.revision, target_rev + 1)
            self.assertIsNone(await repo.get_audio_album(source_id))
            target = await repo.get_audio_album(target_id)
            assert target is not None
            self.assertEqual([track.title for track in target.tracks], ["Move Me", "Stay"])
            self.assertEqual([track.disc_number for track in target.tracks], [2, None])
            detail_album = await repo.get_audio_album(target_id)
            assert detail_album is not None
            self.assertEqual(
                [track.resource_id for track in detail_album.tracks], [track_id, stay_id]
            )

            current_target_rev = target_before.revision
            with self.assertRaises(AudioAlbumNotFoundError):
                await repo.patch_audio_track(track_id, AudioTrackPatch(album_id=999999))
            await session.refresh(target_before)
            self.assertEqual(target_before.revision, current_target_rev)
            with self.assertRaises(ValidationError):
                AudioTrackPatch.model_validate({"albumTitle": "Target Album"})

            detached = await repo.patch_audio_track(track_id, AudioTrackPatch(album_id=None))
            self.assertIsNone(detached.album_id)
            self.assertIsNone(detached.disc_number)
            self.assertIsNone(detached.track_number)
            await session.refresh(target_before)
            self.assertEqual(target_before.revision, current_target_rev + 1)
            target_after_detach = await repo.get_audio_album(target_id)
            assert target_after_detach is not None
            self.assertEqual([track.title for track in target_after_detach.tracks], ["Stay"])


if __name__ == "__main__":
    unittest.main()


class AudioOrganizeExistingTests(AudioDatabaseTestCase):
    async def test_organize_endpoint_backfills_legacy_audio_resources(self) -> None:
        import app.library.api.audio as audio_api

        source = self.root / "legacy.mp3"
        source.write_bytes(b"legacy-audio")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(Resource(type=ResourceType.AUDIO, title="旧音频"))
            assert resource.id is not None
            await repo.add_file(
                resource.id,
                path=str(source),
                sha256="legacy-audio-fixture",
                size=12,
                role="primary",
                format_="mp3",
            )
            await repo.session.commit()
            fields = ProbeFields(
                audio_tags=AudioTags(
                    title="旧歌曲", artist="旧歌手", album="旧专辑", track_number=1, date="2020"
                )
            )
            with patch.object(audio_api, "probe_media", return_value=fields):
                result = await organize_existing_audio(repo)
            self.assertEqual(result.scanned, 1)
            self.assertEqual(result.organized, 1)
            self.assertEqual(result.skipped, 0)
            page = await repo.list_audio_albums()
            self.assertEqual(page.total, 1)
            self.assertEqual(page.items[0].title, "旧专辑")
        # second call: already organized, nothing scanned
        async with self.factory() as session:
            repo = ResourceRepository(session)
            again = await organize_existing_audio(repo)
            self.assertEqual((again.scanned, again.organized, again.skipped), (0, 0, 0))
