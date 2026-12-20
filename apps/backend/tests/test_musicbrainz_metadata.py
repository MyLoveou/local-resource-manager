"""MusicBrainz artist / recording 解析与 URL 契约（MockTransport，无真联网）。"""

from __future__ import annotations

import unittest

import httpx

from app.scrape.application.providers.musicbrainz import (
    MusicBrainzProvider,
    MusicBrainzRateLimiter,
)

ARTIST_ID = "11111111-1111-4111-8111-111111111111"
RECORDING_ID = "22222222-2222-4222-8222-222222222222"
RELEASE_ID = "33333333-3333-4333-8333-333333333333"
UA = "AudioTests/1.0 (mailto:audio-tests@example.invalid)"


def _credit(name: str, mbid: str, join: str = "") -> dict:
    return {
        "name": name,
        "joinphrase": join,
        "artist": {"id": mbid, "name": name, "sort-name": f"{name}, sorted"},
    }


ARTIST_SEARCH = {
    "artist-list": [
        {
            "id": ARTIST_ID,
            "name": "Artist",
            "sort-name": "Artist, The",
            "type": "Group",
            "country": "GB",
            "disambiguation": "UK band",
            "score": "97",
        },
        {"id": "not-an-mbid", "name": "Bad"},
    ]
}

ARTIST_DETAIL = {
    "id": ARTIST_ID,
    "name": "Canonical Artist",
    "sort-name": "Artist, Canonical",
    "type": "Group",
    "country": "GB",
    "disambiguation": "notes",
    "aliases": [{"name": "Alias One"}, {"name": "canonical artist"}, {"alias": "Alias Two"}],
}

RECORDING_SEARCH = {
    "recording-list": [
        {
            "id": RECORDING_ID,
            "title": "The Song",
            "score": "88",
            "artist-credit": [
                _credit("Canonical Artist", ARTIST_ID, " feat. "),
                _credit("Guest", "44444444-4444-4444-8444-444444444444"),
            ],
            "release-list": [
                {
                    "id": RELEASE_ID,
                    "title": "First Album",
                    "date": "2020-05-01",
                }
            ],
        },
        {"id": "broken", "title": "Ignored"},
    ]
}

RECORDING_DETAIL = {
    "id": RECORDING_ID,
    "title": "The Song",
    "artist-credit": [
        _credit("Canonical Artist", ARTIST_ID, " feat. "),
        _credit("Guest", "44444444-4444-4444-8444-444444444444"),
    ],
    "releases": [
        {
            "id": RELEASE_ID,
            "title": "First Album",
            "date": "2020-05-01",
            "media": [
                {
                    "position": 2,
                    "tracks": [
                        {
                            "position": 4,
                            "number": "4",
                            "title": "The Song",
                            "recording": {"id": RECORDING_ID, "title": "The Song"},
                        }
                    ],
                }
            ],
        }
    ],
}


class MusicBrainzMetadataProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            path = request.url.path
            if path == "/ws/2/artist":
                return httpx.Response(200, json=ARTIST_SEARCH)
            if path == f"/ws/2/artist/{ARTIST_ID}":
                return httpx.Response(200, json=ARTIST_DETAIL)
            if path == "/ws/2/recording":
                return httpx.Response(200, json=RECORDING_SEARCH)
            if path == f"/ws/2/recording/{RECORDING_ID}":
                return httpx.Response(200, json=RECORDING_DETAIL)
            return httpx.Response(404, json={"error": "not found"})

        self.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        self.provider = MusicBrainzProvider(
            self.http, limiter=MusicBrainzRateLimiter(0), user_agent=UA
        )

    async def asyncTearDown(self) -> None:
        await self.http.aclose()

    async def test_artist_search_and_detail(self) -> None:
        candidates = await self.provider.search_artists("Artist")
        self.assertEqual(len(candidates), 1)
        item = candidates[0]
        self.assertEqual(item.mbid, ARTIST_ID)
        self.assertEqual(item.name, "Artist")
        self.assertEqual(item.type, "Group")
        self.assertEqual(item.country, "GB")
        self.assertEqual(item.disambiguation, "UK band")
        self.assertEqual(item.score, 97.0)
        request = self.requests[-1]
        self.assertEqual(request.url.params["query"], "Artist")
        self.assertEqual(request.url.params["fmt"], "json")
        self.assertEqual(request.headers["user-agent"], UA)

        detail = await self.provider.detail_artist(f"musicbrainz:{ARTIST_ID}")
        self.assertEqual(detail.mbid, ARTIST_ID)
        self.assertEqual(detail.name, "Canonical Artist")
        self.assertEqual(detail.sort_name, "Artist, Canonical")
        self.assertEqual(detail.type, "Group")
        self.assertEqual(detail.country, "GB")
        self.assertEqual(detail.disambiguation, "notes")
        self.assertEqual(detail.aliases, ("Alias One", "Alias Two"))
        request = self.requests[-1]
        self.assertEqual(request.url.path, f"/ws/2/artist/{ARTIST_ID}")
        self.assertEqual(request.url.params["inc"], "aliases")

    async def test_recording_search_and_detail(self) -> None:
        candidates = await self.provider.search_recordings("The Song")
        self.assertEqual(len(candidates), 1)
        item = candidates[0]
        self.assertEqual(item.mbid, RECORDING_ID)
        self.assertEqual(item.title, "The Song")
        self.assertEqual(item.artist_credit, "Canonical Artist feat. Guest")
        self.assertEqual(item.release_title, "First Album")
        self.assertEqual(item.release_date, "2020-05-01")
        self.assertEqual(item.score, 88.0)
        self.assertEqual(self.requests[-1].url.path, "/ws/2/recording")

        detail = await self.provider.detail_recording(RECORDING_ID)
        self.assertEqual(detail.mbid, RECORDING_ID)
        self.assertEqual(detail.title, "The Song")
        self.assertEqual(detail.artist_credit, "Canonical Artist feat. Guest")
        self.assertEqual([artist.name for artist in detail.artists], ["Canonical Artist", "Guest"])
        self.assertEqual(detail.releases[0].mbid, RELEASE_ID)
        self.assertEqual(detail.releases[0].title, "First Album")
        self.assertEqual(detail.releases[0].release_date, "2020-05-01")
        self.assertEqual((detail.disc_number, detail.track_number), (2, 4))
        request = self.requests[-1]
        self.assertEqual(request.url.path, f"/ws/2/recording/{RECORDING_ID}")
        self.assertEqual(request.url.params["inc"], "artist-credits+releases")
        self.assertEqual(request.url.params["fmt"], "json")

    async def test_invalid_mbid_rejected_before_http(self) -> None:
        count = len(self.requests)
        with self.assertRaises(ValueError):
            await self.provider.detail_artist("../release/1")
        with self.assertRaises(ValueError):
            await self.provider.detail_recording("not-mbid")
        self.assertEqual(len(self.requests), count)


if __name__ == "__main__":
    unittest.main()
