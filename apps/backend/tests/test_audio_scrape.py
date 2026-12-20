"""音频刮削：MockTransport 下搜索/预览/确认、乐观锁、API 合同。"""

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

from app.library.api import audio as audio_api
from app.library.application.audio_schemas import AudioScrapeConfirmRequest
from app.library.application.audio_scrape import AudioScrapeService
from app.library.application.audio_tags import AudioTags
from app.library.domain.audio import AudioRevisionConflictError, AudioTrackPatch
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.orm import FileRow, ResourceRow
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.application.providers.musicbrainz import (
    MusicBrainzProvider,
    MusicBrainzRateLimiter,
)
from app.shared.db.db import get_session
from app.shared.db.migrations import migrate

RELEASE_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OTHER_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
GROUP_ID = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
ARTIST_ID = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
REC_1 = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee1"
REC_2 = "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeee2"
UA = "AudioTests/1.0 (mailto:audio-tests@example.invalid)"


def search_payload() -> dict:
    return {
        "release-list": [
            {
                "id": RELEASE_ID,
                "title": "MB Album",
                "score": "99",
                "date": "2024-09-01",
                "artist-credit": [
                    {
                        "name": "MB Artist",
                        "joinphrase": "",
                        "artist": {
                            "id": ARTIST_ID,
                            "name": "MB Artist",
                            "sort-name": "Artist, MB",
                        },
                    }
                ],
                "release-group": {"id": GROUP_ID},
            }
        ]
    }


def detail_payload(mbid: str = RELEASE_ID, title: str = "MB Album") -> dict:
    credit = {
        "name": "MB Artist",
        "joinphrase": "",
        "artist": {"id": ARTIST_ID, "name": "MB Artist", "sort-name": "Artist, MB"},
    }
    return {
        "id": mbid,
        "title": title,
        "date": "2024-09-01",
        "artist-credit": [credit],
        "release-group": {"id": GROUP_ID},
        "media": [
            {
                "position": 1,
                "tracks": [
                    {
                        "position": 1,
                        "number": "1",
                        "title": "Canonical A",
                        "artist-credit": [credit],
                        "recording": {"id": REC_1, "title": "Canonical A"},
                    },
                    {
                        "position": 2,
                        "number": "2",
                        "title": "Canonical B",
                        "artist-credit": [credit],
                        "recording": {"id": REC_2, "title": "Canonical B"},
                    },
                ],
            }
        ],
    }


class MusicBrainzFixture:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.http = httpx.AsyncClient(transport=httpx.MockTransport(self.handle))
        self.provider = MusicBrainzProvider(
            self.http,
            limiter=MusicBrainzRateLimiter(0),
            user_agent=UA,
        )

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path == "/ws/2/release":
            return httpx.Response(200, json=search_payload())
        if request.url.path == f"/ws/2/release/{RELEASE_ID}":
            return httpx.Response(200, json=detail_payload())
        if request.url.path == f"/ws/2/release/{OTHER_ID}":
            return httpx.Response(200, json=detail_payload(OTHER_ID, "Another Album"))
        return httpx.Response(404, json={"error": "not found"})

    async def close(self) -> None:
        await self.http.aclose()


class AudioDatabaseTestCase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db_path = self.root / "t.db"
        conn = sqlite3.connect(db_path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _local_track(
        self,
        repo: ResourceRepository,
        *,
        title: str,
        album: str,
        artist: str,
        track: int,
        disc: int | None = 1,
        date: str | None = None,
    ) -> tuple[int, int]:
        resource = await repo.create(
            Resource(type=ResourceType.AUDIO, title=title, author=artist)
        )
        assert resource.id is not None
        await repo.add_file(
            resource.id,
            path=str(self.root / f"{resource.id}.flac"),
            sha256=f"scrape-fixture-{resource.id}",
            size=64,
            role="primary",
            format_="flac",
            duration=60.0,
        )
        album_id = await repo.ingest_local_audio(
            resource.id,
            AudioTags(
                title=title,
                artist=artist,
                album_artist=artist,
                album=album,
                track_number=track,
                disc_number=disc,
                date=date,
            ),
            fallback_title=title,
        )
        await repo.session.commit()
        assert album_id is not None
        return resource.id, album_id


class AudioScrapeServiceTests(AudioDatabaseTestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.fixture = MusicBrainzFixture()

    async def asyncTearDown(self) -> None:
        await self.fixture.close()
        await super().asyncTearDown()

    async def test_search_preview_do_not_write_and_confirm_is_explicit(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            first_id, album_id = await self._local_track(
                repo, title="手工 A", album="我的手工专辑", artist="本地歌手", track=1, date="2020-01-01"
            )
            second_id, second_album = await self._local_track(
                repo, title="手工 B", album="我的手工专辑", artist="本地歌手", track=2, date="2020-01-01"
            )
            self.assertEqual(album_id, second_album)
            service = AudioScrapeService(repo, self.fixture.provider)
            before = await repo.get_audio_album(album_id)
            assert before is not None
            before_revision = before.revision

            result = await service.search(album_id)
            self.assertEqual(len(result.items), 1)
            self.assertEqual(result.items[0].mbid, RELEASE_ID)
            self.assertIn('release:"我的手工专辑"', self.fixture.requests[0].url.params["query"])
            unchanged = await repo.get_audio_album(album_id)
            assert unchanged is not None
            self.assertEqual(unchanged.revision, before_revision)
            self.assertEqual(unchanged.title, "我的手工专辑")

            preview = await service.preview(album_id, RELEASE_ID)
            self.assertEqual(preview.expected_revision, before_revision)
            self.assertEqual(
                [(item.matched, item.match_by, item.candidate_index) for item in preview.mappings],
                [(True, "disc_track", 0), (True, "disc_track", 1)],
            )
            self.assertEqual([item.title for item in preview.release.tracks], ["Canonical A", "Canonical B"])
            self.assertEqual([item.name for item in preview.album.artists], ["本地歌手"])
            preview_again = await repo.get_audio_album(album_id)
            assert preview_again is not None
            self.assertEqual(preview_again.revision, before_revision)

            # 预览后发生手工编辑：旧 revision 的确认必须失败且零写入。
            await repo.patch_audio_track(first_id, AudioTrackPatch(disc_number=1))
            request_count = len(self.fixture.requests)
            with self.assertRaises(AudioRevisionConflictError):
                await service.confirm(
                    album_id,
                    AudioScrapeConfirmRequest(
                        mbid=RELEASE_ID,
                        expected_revision=preview.expected_revision,
                        confirmed=True,
                    ),
                )
            self.assertEqual(len(self.fixture.requests), request_count)
            after_conflict = await repo.get_audio_album(album_id)
            assert after_conflict is not None
            self.assertEqual(after_conflict.revision, before_revision + 1)
            self.assertEqual(after_conflict.title, "我的手工专辑")

            # confirmed 必须是布尔 true；false 在请求模型就拒绝。
            with self.assertRaises(ValidationError):
                AudioScrapeConfirmRequest(
                    mbid=RELEASE_ID,
                    expected_revision=after_conflict.revision,
                    confirmed=False,  # type: ignore[arg-type]
                )

            fresh = await service.preview(album_id, RELEASE_ID)
            filled = await service.confirm(
                album_id,
                AudioScrapeConfirmRequest(
                    mbid=RELEASE_ID,
                    expected_revision=fresh.expected_revision,
                    confirmed=True,
                    overwrite=False,
                ),
            )
            # 默认只补缺：手工标题、日期、艺人都不被覆盖。
            self.assertEqual(filled.title, "我的手工专辑")
            self.assertEqual(filled.release_date, "2020-01-01")
            self.assertEqual([artist.name for artist in filled.artists], ["本地歌手"])
            self.assertEqual([track.title for track in filled.tracks], ["手工 A", "手工 B"])
            self.assertEqual([track.recording_mbid for track in filled.tracks], [REC_1, REC_2])
            self.assertEqual(
                [[artist.name for artist in track.artists] for track in filled.tracks],
                [["本地歌手"], ["本地歌手"]],
            )
            self.assertEqual(filled.mbid, RELEASE_ID)
            self.assertEqual(filled.release_group_mbid, GROUP_ID)
            self.assertEqual(filled.source, "musicbrainz")
            self.assertEqual(filled.revision, fresh.expected_revision + 1)

            with self.assertRaises(AudioRevisionConflictError):
                await service.confirm(
                    album_id,
                    AudioScrapeConfirmRequest(
                        mbid=RELEASE_ID,
                        expected_revision=fresh.expected_revision,
                        confirmed=True,
                        overwrite=True,
                    ),
                )

            other_preview = await service.preview(album_id, OTHER_ID)
            with self.assertRaises(AudioRevisionConflictError):
                await service.confirm(
                    album_id,
                    AudioScrapeConfirmRequest(
                        mbid=OTHER_ID,
                        expected_revision=other_preview.expected_revision,
                        confirmed=True,
                        overwrite=False,
                    ),
                )

            overwrite_preview = await service.preview(album_id, RELEASE_ID)
            overwritten = await service.confirm(
                album_id,
                AudioScrapeConfirmRequest(
                    mbid=RELEASE_ID,
                    expected_revision=overwrite_preview.expected_revision,
                    confirmed=True,
                    overwrite=True,
                ),
            )
            self.assertEqual(overwritten.title, "MB Album")
            self.assertEqual(overwritten.release_date, "2024-09-01")
            self.assertEqual([artist.name for artist in overwritten.artists], ["MB Artist"])
            self.assertEqual([track.title for track in overwritten.tracks], ["Canonical A", "Canonical B"])
            self.assertEqual([track.recording_mbid for track in overwritten.tracks], [REC_1, REC_2])
            self.assertEqual(
                [[artist.name for artist in track.artists] for track in overwritten.tracks],
                [["MB Artist"], ["MB Artist"]],
            )
            resources = (
                await session.execute(
                    select(ResourceRow)
                    .where(ResourceRow.id.in_([first_id, second_id]))
                    .order_by(ResourceRow.id)
                )
            ).scalars().all()
            self.assertEqual([row.title for row in resources], ["手工 A", "手工 B"])
            artists = await repo.list_audio_artists()
            self.assertEqual([artist.name for artist in artists.items], ["MB Artist"])
            self.assertEqual(artists.items[0].mbid, ARTIST_ID)


class AudioApiTests(AudioDatabaseTestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        self.fixture = MusicBrainzFixture()
        self.api = FastAPI()
        self.api.include_router(audio_api.router, prefix="/library")

        async def override_session():
            async with self.factory() as session:
                yield session

        self.api.dependency_overrides[get_session] = override_session
        self.api.dependency_overrides[audio_api.create_musicbrainz_provider] = lambda: self.fixture.provider
        self.http = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.api), base_url="http://audio.test"
        )

    async def asyncTearDown(self) -> None:
        await self.http.aclose()
        await self.fixture.close()
        await super().asyncTearDown()

    async def test_audio_routes_contract_and_confirm_conflict(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            track_id, album_id = await self._local_track(
                repo, title="Original", album="Local Album", artist="Local Artist", track=1, date="2024-05-03"
            )
            other_id, other_album_id = await self._local_track(
                repo, title="Other", album="No Date Album", artist="Other Artist", track=1, disc=None
            )

        response = await self.http.get("/library/audio/albums")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total"], 2)
        self.assertEqual(body["items"][0]["title"], "Local Album")
        self.assertEqual(body["items"][0]["trackCount"], 1)
        self.assertEqual(body["items"][1]["releaseDate"], None)

        response = await self.http.get(f"/library/audio/albums/{album_id}")
        self.assertEqual(response.status_code, 200)
        detail = response.json()
        self.assertEqual(detail["tracks"][0]["resourceId"], track_id)
        self.assertEqual(detail["tracks"][0]["artists"][0]["name"], "Local Artist")
        self.assertAlmostEqual(detail["tracks"][0]["duration"], 60.0)
        self.assertEqual((await self.http.get("/library/audio/albums/999999")).status_code, 404)

        artists = (await self.http.get("/library/audio/artists")).json()
        self.assertEqual(artists["total"], 2)
        artist_id = artists["items"][0]["id"]
        response = await self.http.get(f"/library/audio/artists/{artist_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["albums"][0]["trackCount"], 1)

        timeline = (await self.http.get("/library/audio/timeline", params={"limit": 1})).json()
        self.assertEqual([day["date"] for day in timeline["days"]], ["2024-05-03"])
        self.assertTrue(timeline["hasMore"])
        next_page = (
            await self.http.get(
                "/library/audio/timeline", params={"limit": 1, "cursor": timeline["nextCursor"]}
            )
        ).json()
        self.assertEqual(next_page["days"], [])
        self.assertEqual([album["id"] for album in next_page["unknownAlbums"]], [other_album_id])
        self.assertEqual(next_page["unknownCount"], 1)
        bad = await self.http.get("/library/audio/timeline", params={"cursor": "bad"})
        self.assertEqual(bad.status_code, 422)

        search = await self.http.post(f"/library/audio/albums/{album_id}/scrape/search", json={})
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search.json()["items"][0]["mbid"], RELEASE_ID)
        self.assertEqual(search.json()["items"][0]["artistCredit"], "MB Artist")
        preview = await self.http.post(
            f"/library/audio/albums/{album_id}/scrape/preview", json={"mbid": RELEASE_ID}
        )
        self.assertEqual(preview.status_code, 200)
        preview_body = preview.json()
        self.assertEqual(preview_body["mappings"][0]["matchBy"], "disc_track")
        self.assertEqual(preview_body["expectedRevision"], preview_body["album"]["revision"])
        rejected = await self.http.post(
            f"/library/audio/albums/{album_id}/scrape/confirm",
            json={"mbid": RELEASE_ID, "expectedRevision": preview_body["expectedRevision"], "confirmed": False},
        )
        self.assertEqual(rejected.status_code, 422)
        confirmed = await self.http.post(
            f"/library/audio/albums/{album_id}/scrape/confirm",
            json={"mbid": RELEASE_ID, "expectedRevision": preview_body["expectedRevision"], "confirmed": True},
        )
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(confirmed.json()["mbid"], RELEASE_ID)
        stale = await self.http.post(
            f"/library/audio/albums/{album_id}/scrape/confirm",
            json={
                "mbid": RELEASE_ID,
                "expectedRevision": preview_body["expectedRevision"],
                "confirmed": True,
            },
        )
        self.assertEqual(stale.status_code, 409)

        patched = await self.http.patch(
            f"/library/audio/tracks/{track_id}",
            json={"albumId": other_album_id, "discNumber": 1, "trackNumber": 2},
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["albumId"], other_album_id)
        self.assertEqual(patched.json()["trackNumber"], 2)
        invalid_target = await self.http.patch(
            f"/library/audio/tracks/{track_id}", json={"albumId": 999999}
        )
        self.assertEqual(invalid_target.status_code, 404)
        extra_field = await self.http.patch(
            f"/library/audio/tracks/{track_id}", json={"albumTitle": "No Date Album"}
        )
        self.assertEqual(extra_field.status_code, 422)
        moved = (await self.http.get(f"/library/audio/albums/{other_album_id}")).json()
        self.assertEqual([track["resourceId"] for track in moved["tracks"]], [track_id, other_id])
        self.assertEqual([track["trackNumber"] for track in moved["tracks"]], [2, 1])
        after_move = (await self.http.get("/library/audio/timeline")).json()
        self.assertEqual(after_move["days"], [])
        self.assertEqual(after_move["total"], 1)


if __name__ == "__main__":
    unittest.main()
