"""艺术家/录音 MusicBrainz：MockTransport、只读预览、默认不覆盖、冲突零写入、creator credits。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

import httpx
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import audio_metadata
from app.library.application.audio_schemas import (
    AudioArtistScrapeConfirmRequest,
    AudioRecordingScrapeConfirmRequest,
)
from app.library.application.audio_scrape import AudioScrapeService
from app.library.application.audio_tags import AudioTags
from app.library.domain.audio import AudioRevisionConflictError
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.orm import CreatorRow, ResourceCreditRow, ResourceRow
from app.library.infrastructure.orm_audio import AudioAlbumRow, AudioArtistRow, AudioTrackRow
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.application.providers.musicbrainz import (
    MusicBrainzProvider,
    MusicBrainzRateLimiter,
)
from app.shared.db.db import get_session
from app.shared.db.migrations import migrate

ARTIST_ID = "11111111-1111-4111-8111-111111111111"
ALT_ARTIST_ID = "99999999-9999-4999-8999-999999999999"
RECORDING_ID = "22222222-2222-4222-8222-222222222222"
ALT_RECORDING_ID = "88888888-8888-4888-8888-888888888888"
RELEASE_ID = "33333333-3333-4333-8333-333333333333"
UA = "AudioTests/1.0 (mailto:audio-tests@example.invalid)"


def _credit(artist_id: str, name: str) -> dict:
    return {
        "name": name,
        "joinphrase": "",
        "artist": {"id": artist_id, "name": name, "sort-name": f"{name}, sorted"},
    }


ARTIST_SEARCH = {
    "artist-list": [
        {
            "id": ARTIST_ID,
            "name": "Canonical Artist",
            "type": "Group",
            "country": "GB",
            "disambiguation": "UK group",
            "score": "98",
        }
    ]
}
ARTIST_DETAIL = {
    "id": ARTIST_ID,
    "name": "Canonical Artist",
    "sort-name": "Artist, Canonical",
    "type": "Group",
    "country": "GB",
    "disambiguation": "UK group",
    "aliases": [{"name": "Canonical Alias"}],
}
ALT_ARTIST_DETAIL = {
    "id": ALT_ARTIST_ID,
    "name": "Different Artist",
    "sort-name": "Artist, Different",
}
RECORDING_SEARCH = {
    "recording-list": [
        {
            "id": RECORDING_ID,
            "title": "Canonical Song",
            "score": "91",
            "artist-credit": [_credit(ARTIST_ID, "Canonical Artist")],
            "release-list": [{"id": RELEASE_ID, "title": "Album", "date": "2024-09-01"}],
        }
    ]
}
RECORDING_DETAIL = {
    "id": RECORDING_ID,
    "title": "Canonical Song",
    "artist-credit": [_credit(ARTIST_ID, "Canonical Artist")],
    "releases": [
        {
            "id": RELEASE_ID,
            "title": "Album",
            "date": "2024-09-01",
            "media": [
                {
                    "position": 2,
                    "tracks": [
                        {
                            "position": 4,
                            "title": "Canonical Song",
                            "recording": {"id": RECORDING_ID, "title": "Canonical Song"},
                        }
                    ],
                }
            ],
        }
    ],
}
ALT_RECORDING_DETAIL = {
    **RECORDING_DETAIL,
    "id": ALT_RECORDING_ID,
    "title": "Alternative Song",
    "releases": [],
}


class MetadataFixture:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(self.handle))
        self.provider = MusicBrainzProvider(
            self.http, limiter=MusicBrainzRateLimiter(0), user_agent=UA
        )

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path == "/ws/2/artist":
            return httpx.Response(200, json=ARTIST_SEARCH)
        if path == f"/ws/2/artist/{ARTIST_ID}":
            return httpx.Response(200, json=ARTIST_DETAIL)
        if path == f"/ws/2/artist/{ALT_ARTIST_ID}":
            return httpx.Response(200, json=ALT_ARTIST_DETAIL)
        if path == "/ws/2/recording":
            return httpx.Response(200, json=RECORDING_SEARCH)
        if path == f"/ws/2/recording/{RECORDING_ID}":
            return httpx.Response(200, json=RECORDING_DETAIL)
        if path == f"/ws/2/recording/{ALT_RECORDING_ID}":
            return httpx.Response(200, json=ALT_RECORDING_DETAIL)
        return httpx.Response(404, json={"error": "not found"})

    async def close(self) -> None:
        await self.http.aclose()


class AudioMetadataTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        path = root / "t.db"
        conn = sqlite3.connect(path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.fixture = MetadataFixture()
        async with self.factory() as session:
            repo = ResourceRepository(session)
            self.resource = await repo.create(
                Resource(type=ResourceType.AUDIO, title="Resource Title", author="Local Artist")
            )
            assert self.resource.id is not None
            self.resource_id = self.resource.id
            self.album_id = await repo.ingest_local_audio(
                self.resource_id,
                AudioTags(
                    title="Local Song",
                    artist="Local Artist",
                    album_artist="Local Artist",
                    album="Album",
                ),
                fallback_title="Local Song",
            )
            await session.commit()
            assert self.album_id is not None
            detail = await repo.get_audio_album(self.album_id)
            assert detail is not None
            self.artist_id = detail.artists[0].id

    async def asyncTearDown(self) -> None:
        await self.fixture.close()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _snapshot(self) -> tuple:
        async with self.factory() as session:
            artist = await session.get(AudioArtistRow, self.artist_id)
            track = await session.get(AudioTrackRow, self.resource_id)
            album = await session.get(AudioAlbumRow, self.album_id)
            assert artist is not None and track is not None and album is not None
            return (
                artist.name,
                artist.sort_name,
                artist.mbid,
                artist.creator_id,
                track.title,
                track.recording_mbid,
                track.disc_number,
                track.track_number,
                album.revision,
            )

    async def test_artist_search_preview_confirm_conflict_overwrite_and_creator(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            service = AudioScrapeService(repo, self.fixture.provider)
            before = await self._snapshot()
            search = await service.search_artists(self.artist_id)
            self.assertEqual(len(search.items), 1)
            item = search.items[0]
            self.assertEqual(
                (item.mbid, item.name, item.type, item.country, item.disambiguation, item.score),
                (ARTIST_ID, "Canonical Artist", "Group", "GB", "UK group", 98.0),
            )
            self.assertEqual(self.fixture.requests[-1].url.params["query"], 'artist:"Local Artist"')
            preview = await service.preview_artist(self.artist_id, ARTIST_ID)
            self.assertEqual(preview.artist.name, "Local Artist")
            self.assertIsNone(preview.artist.mbid)
            self.assertEqual(preview.candidate.name, "Canonical Artist")
            self.assertEqual(preview.candidate.aliases, ["Canonical Alias"])
            self.assertEqual(await self._snapshot(), before)

            with self.assertRaises(ValidationError):
                AudioArtistScrapeConfirmRequest(
                    mbid=ARTIST_ID, confirmed=False  # type: ignore[arg-type]
                )
            confirmed = await service.confirm_artist(
                self.artist_id,
                AudioArtistScrapeConfirmRequest(mbid=ARTIST_ID, confirmed=True),
            )
            # 默认保留手工非空名称，只补 mbid/sort_name。
            self.assertEqual(confirmed.name, "Local Artist")
            self.assertEqual(confirmed.sort_name, "Artist, Canonical")
            self.assertEqual(confirmed.mbid, ARTIST_ID)
            async with self.factory() as session:
                artist = await session.get(AudioArtistRow, self.artist_id)
                assert artist is not None and artist.creator_id is not None
                creator = await session.get(CreatorRow, artist.creator_id)
                assert creator is not None
                self.assertEqual(creator.mbid, ARTIST_ID)
                self.assertEqual(creator.name, "Local Artist")
                credits = (
                    await session.execute(
                        select(ResourceCreditRow).where(
                            ResourceCreditRow.resource_id == self.resource_id,
                            ResourceCreditRow.creator_id == creator.id,
                        )
                    )
                ).scalars().all()
                self.assertEqual({credit.role for credit in credits}, {"artist", "album_artist"})

            conflict_before = await self._snapshot()
            count = len(self.fixture.requests)
            with self.assertRaises(AudioRevisionConflictError):
                await service.confirm_artist(
                    self.artist_id,
                    AudioArtistScrapeConfirmRequest(mbid=ALT_ARTIST_ID, confirmed=True),
                )
            self.assertEqual(len(self.fixture.requests), count)
            self.assertEqual(await self._snapshot(), conflict_before)

            overwritten = await service.confirm_artist(
                self.artist_id,
                AudioArtistScrapeConfirmRequest(
                    mbid=ARTIST_ID, confirmed=True, overwrite=True
                ),
            )
            self.assertEqual(overwritten.name, "Canonical Artist")
            self.assertEqual(overwritten.sort_name, "Artist, Canonical")
            async with self.factory() as session:
                artist = await session.get(AudioArtistRow, self.artist_id)
                assert artist is not None and artist.creator_id is not None
                creator = await session.get(CreatorRow, artist.creator_id)
                assert creator is not None
                self.assertEqual(creator.name, "Canonical Artist")
                credit_rows = (
                    await session.execute(
                        select(ResourceCreditRow).where(
                            ResourceCreditRow.resource_id == self.resource_id,
                            ResourceCreditRow.creator_id == creator.id,
                        )
                    )
                ).scalars().all()
                self.assertTrue(credit_rows)
                self.assertTrue(all(row.credit == "Canonical Artist" for row in credit_rows))

    async def test_recording_search_preview_confirm_conflict_overwrite_and_credits(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            service = AudioScrapeService(repo, self.fixture.provider)
            before = await self._snapshot()
            search = await service.search_recordings(self.resource_id)
            self.assertEqual(len(search.items), 1)
            item = search.items[0]
            self.assertEqual(
                (item.mbid, item.title, item.artist_credit, item.release_title, item.release_date, item.score),
                (RECORDING_ID, "Canonical Song", "Canonical Artist", "Album", "2024-09-01", 91.0),
            )
            query = self.fixture.requests[-1].url.params["query"]
            self.assertIn('recording:"Local Song"', query)
            self.assertIn('artist:"Local Artist"', query)
            preview = await service.preview_recording(self.resource_id, RECORDING_ID)
            self.assertEqual(preview.track.title, "Local Song")
            self.assertEqual(preview.candidate.title, "Canonical Song")
            self.assertEqual((preview.candidate.disc_number, preview.candidate.track_number), (2, 4))
            self.assertEqual(await self._snapshot(), before)
            with self.assertRaises(ValidationError):
                AudioRecordingScrapeConfirmRequest(
                    mbid=RECORDING_ID, confirmed=False  # type: ignore[arg-type]
                )

            confirmed = await service.confirm_recording(
                self.resource_id,
                AudioRecordingScrapeConfirmRequest(mbid=RECORDING_ID, confirmed=True),
            )
            # 默认只补空：保留非空手工标题与已有艺人，补 recording_mbid 与空白曲位。
            self.assertEqual(confirmed.title, "Local Song")
            self.assertEqual(confirmed.resource_title, "Resource Title")
            self.assertEqual(confirmed.recording_mbid, RECORDING_ID)
            self.assertEqual((confirmed.disc_number, confirmed.track_number), (2, 4))
            self.assertEqual([artist.name for artist in confirmed.artists], ["Local Artist"])
            async with self.factory() as session:
                album = await session.get(AudioAlbumRow, self.album_id)
                assert album is not None
                self.assertEqual(album.revision, before[-1] + 1)

            conflict_before = await self._snapshot()
            count = len(self.fixture.requests)
            with self.assertRaises(AudioRevisionConflictError):
                await service.confirm_recording(
                    self.resource_id,
                    AudioRecordingScrapeConfirmRequest(
                        mbid=ALT_RECORDING_ID, confirmed=True
                    ),
                )
            self.assertEqual(len(self.fixture.requests), count)
            self.assertEqual(await self._snapshot(), conflict_before)

            overwritten = await service.confirm_recording(
                self.resource_id,
                AudioRecordingScrapeConfirmRequest(
                    mbid=RECORDING_ID, confirmed=True, overwrite=True
                ),
            )
            self.assertEqual(overwritten.title, "Canonical Song")
            self.assertEqual(overwritten.recording_mbid, RECORDING_ID)
            self.assertEqual([artist.name for artist in overwritten.artists], ["Canonical Artist"])
            self.assertEqual(overwritten.artists[0].credit, "Canonical Artist")
            async with self.factory() as session:
                resource_row = await session.get(ResourceRow, self.resource_id)
                assert resource_row is not None
                self.assertEqual(resource_row.title, "Resource Title")
                creator = (
                    await session.execute(select(CreatorRow).where(CreatorRow.mbid == ARTIST_ID))
                ).scalars().first()
                assert creator is not None
                credits = (
                    await session.execute(
                        select(ResourceCreditRow).where(
                            ResourceCreditRow.resource_id == self.resource_id,
                            ResourceCreditRow.creator_id == creator.id,
                            ResourceCreditRow.role == "artist",
                        )
                    )
                ).scalars().all()
                self.assertEqual(len(credits), 1)
                self.assertEqual(credits[0].credit, "Canonical Artist")


class AudioMetadataApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        path = root / "t.db"
        conn = sqlite3.connect(path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.fixture = MetadataFixture()
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.AUDIO, title="Resource Title", author="Local Artist")
            )
            assert resource.id is not None
            self.resource_id = resource.id
            self.album_id = await repo.ingest_local_audio(
                self.resource_id,
                AudioTags(
                    title="Local Song",
                    artist="Local Artist",
                    album_artist="Local Artist",
                    album="Album",
                ),
                fallback_title="Local Song",
            )
            await session.commit()
            assert self.album_id is not None
            detail = await repo.get_audio_album(self.album_id)
            assert detail is not None
            self.artist_id = detail.artists[0].id
        self.api = FastAPI()
        self.api.include_router(audio_metadata.router, prefix="/library")

        async def override_session():
            async with self.factory() as session:
                yield session

        self.api.dependency_overrides[get_session] = override_session
        self.api.dependency_overrides[audio_metadata.create_musicbrainz_provider] = (
            lambda: self.fixture.provider
        )
        self.http = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.api), base_url="http://audio.test"
        )

    async def asyncTearDown(self) -> None:
        await self.http.aclose()
        await self.fixture.close()
        await self.engine.dispose()
        self._tmp.cleanup()

    async def test_artist_and_recording_routes(self) -> None:
        search_artist = await self.http.post(
            f"/library/audio/artists/{self.artist_id}/scrape/search", json={}
        )
        self.assertEqual(search_artist.status_code, 200, search_artist.text)
        candidate = search_artist.json()["items"][0]
        self.assertEqual(candidate["type"], "Group")
        self.assertEqual(candidate["disambiguation"], "UK group")
        artist_preview = await self.http.post(
            f"/library/audio/artists/{self.artist_id}/scrape/preview",
            json={"mbid": ARTIST_ID},
        )
        self.assertEqual(artist_preview.status_code, 200)
        self.assertEqual(artist_preview.json()["candidate"]["sortName"], "Artist, Canonical")
        self.assertEqual(artist_preview.json()["artist"]["name"], "Local Artist")
        bad_actor = await self.http.post(
            f"/library/audio/artists/{self.artist_id}/scrape/confirm",
            json={"mbid": ARTIST_ID, "confirmed": False},
        )
        self.assertEqual(bad_actor.status_code, 422)
        artist_confirm = await self.http.post(
            f"/library/audio/artists/{self.artist_id}/scrape/confirm",
            json={"mbid": ARTIST_ID, "confirmed": True},
        )
        self.assertEqual(artist_confirm.status_code, 200, artist_confirm.text)
        self.assertEqual(artist_confirm.json()["mbid"], ARTIST_ID)
        conflict = await self.http.post(
            f"/library/audio/artists/{self.artist_id}/scrape/confirm",
            json={"mbid": ALT_ARTIST_ID, "confirmed": True},
        )
        self.assertEqual(conflict.status_code, 409)

        search_track = await self.http.post(
            f"/library/audio/tracks/{self.resource_id}/scrape/search", json={}
        )
        self.assertEqual(search_track.status_code, 200, search_track.text)
        self.assertEqual(search_track.json()["items"][0]["artistCredit"], "Canonical Artist")
        track_preview = await self.http.post(
            f"/library/audio/tracks/{self.resource_id}/scrape/preview",
            json={"mbid": RECORDING_ID},
        )
        self.assertEqual(track_preview.status_code, 200)
        self.assertEqual(track_preview.json()["candidate"]["mbid"], RECORDING_ID)
        self.assertEqual(track_preview.json()["track"]["title"], "Local Song")
        bad_track = await self.http.post(
            f"/library/audio/tracks/{self.resource_id}/scrape/confirm",
            json={"mbid": RECORDING_ID, "confirmed": False},
        )
        self.assertEqual(bad_track.status_code, 422)
        track_confirm = await self.http.post(
            f"/library/audio/tracks/{self.resource_id}/scrape/confirm",
            json={"mbid": RECORDING_ID, "confirmed": True},
        )
        self.assertEqual(track_confirm.status_code, 200, track_confirm.text)
        self.assertEqual(track_confirm.json()["recordingMbid"], RECORDING_ID)
        self.assertEqual(track_confirm.json()["title"], "Local Song")
        conflict_track = await self.http.post(
            f"/library/audio/tracks/{self.resource_id}/scrape/confirm",
            json={"mbid": ALT_RECORDING_ID, "confirmed": True},
        )
        self.assertEqual(conflict_track.status_code, 409)


if __name__ == "__main__":
    unittest.main()
