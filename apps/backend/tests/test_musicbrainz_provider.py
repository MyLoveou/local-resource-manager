"""MusicBrainz provider：MockTransport 解析、UA、限速，不发真实网络。"""

from __future__ import annotations

import unittest
from unittest.mock import AsyncMock, patch

import httpx

from app.library.domain.models import ResourceType
from app.scrape.application.providers import (
    enqueue_after_import,
    manifest_for,
    providers_for,
)
from app.scrape.application.providers.musicbrainz import (
    MusicBrainzProvider,
    MusicBrainzRateLimiter,
)

RELEASE_ID = "11111111-1111-4111-8111-111111111111"
GROUP_ID = "22222222-2222-4222-8222-222222222222"
ARTIST_ID = "33333333-3333-4333-8333-333333333333"
GUEST_ID = "55555555-5555-4555-8555-555555555555"
RECORDING_1 = "44444444-4444-4444-8444-444444444441"
RECORDING_2 = "44444444-4444-4444-8444-444444444442"
UA = "AudioTests/1.0 (mailto:audio-tests@example.invalid)"


def _credit(name: str, mbid: str, sort_name: str, join: str = "") -> dict:
    return {
        "name": name,
        "joinphrase": join,
        "artist": {"id": mbid, "name": name, "sort-name": sort_name},
    }


SEARCH_PAYLOAD = {
    "release-list": [
        {
            "id": RELEASE_ID,
            "title": "Official Album",
            "score": 98,
            "date": "2024-09-01",
            "artist-credit": [_credit("MB Artist", ARTIST_ID, "Artist, MB")],
            "release-group": {"id": GROUP_ID, "title": "Official Album"},
        }
    ]
}

DETAIL_PAYLOAD = {
    "id": RELEASE_ID,
    "title": "Official Album",
    "date": "2024-09-01",
    "artist-credit": [
        _credit("MB Artist", ARTIST_ID, "Artist, MB", " feat. "),
        _credit("Guest", GUEST_ID, "Guest"),
    ],
    "release-group": {"id": GROUP_ID, "title": "Official Album"},
    "media": [
        {
            "position": 1,
            "tracks": [
                {
                    "position": 1,
                    "number": "1",
                    "title": "Track One",
                    "artist-credit": [_credit("MB Artist", ARTIST_ID, "Artist, MB")],
                    "recording": {"id": RECORDING_1, "title": "Track One"},
                },
                {
                    "position": 2,
                    "number": "2",
                    "title": "Track Two",
                    "recording": {"id": RECORDING_2, "title": "Track Two"},
                },
            ],
        },
        {
            "position": 2,
            "tracks": [
                {
                    "position": 1,
                    "number": "1",
                    "title": "Bonus",
                    "recording": {"id": None, "title": "Bonus"},
                }
            ],
        },
    ],
}


class MusicBrainzProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            if request.url.path == "/ws/2/release":
                return httpx.Response(200, json=SEARCH_PAYLOAD)
            if request.url.path == f"/ws/2/release/{RELEASE_ID}":
                return httpx.Response(200, json=DETAIL_PAYLOAD)
            return httpx.Response(404, json={"error": "not found"})

        self.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.provider = MusicBrainzProvider(
            self.http,
            limiter=MusicBrainzRateLimiter(0),
            user_agent=UA,
        )

    async def asyncTearDown(self) -> None:
        await self.http.aclose()

    async def test_search_returns_candidates_and_sends_ua(self) -> None:
        candidates = await self.provider.search_releases("Official Album")
        self.assertEqual(len(candidates), 1)
        item = candidates[0]
        self.assertEqual(item.mbid, RELEASE_ID)
        self.assertEqual(item.title, "Official Album")
        self.assertEqual(item.artist_credit, "MB Artist")
        self.assertEqual(item.release_date, "2024-09-01")
        self.assertEqual(item.release_group_mbid, GROUP_ID)
        self.assertEqual(item.score, 98.0)
        request = self.requests[0]
        self.assertEqual(request.url.params["fmt"], "json")
        self.assertEqual(request.url.params["query"], "Official Album")
        self.assertEqual(request.headers["user-agent"], UA)

        hits = await self.provider.search("Official Album")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].key, f"musicbrainz:{RELEASE_ID}")
        self.assertEqual(hits[0].source, "musicbrainz")
        self.assertIn("2024-09-01", hits[0].title)

    async def test_detail_parses_release_recordings_artists_and_discs(self) -> None:
        release = await self.provider.detail_release(f"musicbrainz:{RELEASE_ID}")
        self.assertEqual(release.mbid, RELEASE_ID)
        self.assertEqual(release.title, "Official Album")
        self.assertEqual(release.release_date, "2024-09-01")
        self.assertEqual(release.release_group_mbid, GROUP_ID)
        self.assertEqual(
            [artist.name for artist in release.artists], ["MB Artist", "Guest"]
        )
        self.assertEqual(release.artists[0].sort_name, "Artist, MB")
        self.assertEqual(release.artist_credit, "MB Artist feat. Guest")
        self.assertEqual(len(release.tracks), 3)
        self.assertEqual(
            (
                release.tracks[0].disc_number,
                release.tracks[0].track_number,
                release.tracks[0].recording_mbid,
            ),
            (1, 1, RECORDING_1),
        )
        self.assertEqual(
            [artist.name for artist in release.tracks[0].artists], ["MB Artist"]
        )
        # 没有曲级 credit 时回退到 recording，再回退到 release。
        self.assertEqual(
            [artist.name for artist in release.tracks[1].artists],
            ["MB Artist", "Guest"],
        )
        self.assertEqual(
            (release.tracks[2].disc_number, release.tracks[2].track_number), (2, 1)
        )
        request = self.requests[-1]
        self.assertEqual(
            request.url.params["inc"], "recordings+artist-credits+release-groups"
        )
        self.assertEqual(request.url.params["fmt"], "json")

        generic = await self.provider.detail(f"musicbrainz:{RELEASE_ID}")
        self.assertEqual(generic.source_ref, f"musicbrainz:{RELEASE_ID}")
        self.assertEqual(generic.catalog.source_id, RELEASE_ID)
        self.assertEqual(generic.poster_url, None)

    async def test_invalid_mbid_rejected_before_request(self) -> None:
        before = len(self.requests)
        with self.assertRaises(ValueError):
            await self.provider.detail_release("musicbrainz:../../artist/x")
        self.assertEqual(len(self.requests), before)
        with self.assertRaises(ValueError):
            MusicBrainzProvider(self.http, request_interval=0.5)

    async def test_registry_route_exists_but_never_auto_scrapes(self) -> None:
        self.assertEqual(manifest_for("musicbrainz").resource_types, (ResourceType.AUDIO,))
        self.assertIsInstance(providers_for(ResourceType.AUDIO)[0], MusicBrainzProvider)
        self.assertFalse(enqueue_after_import(ResourceType.AUDIO))


class MusicBrainzRateLimiterTests(unittest.IsolatedAsyncioTestCase):
    async def test_reserves_at_least_one_second_between_requests(self) -> None:
        limiter = MusicBrainzRateLimiter(1.0)
        with (
            patch(
                "app.scrape.application.providers.musicbrainz.time.monotonic",
                side_effect=[100.0, 100.2],
            ),
            patch(
                "app.scrape.application.providers.musicbrainz.asyncio.sleep",
                new=AsyncMock(),
            ) as sleep,
        ):
            await limiter.wait()
            await limiter.wait()
        sleep.assert_awaited_once()
        self.assertAlmostEqual(sleep.await_args.args[0], 0.8)


if __name__ == "__main__":
    unittest.main()
