"""音频封面/艺术家头像：校验、库内相对副本、移除、鉴权签名与提交回滚。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import FastAPI
from PIL import Image
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import audio as audio_api
from app.library.api import audio_assets
from app.library.application.audio_tags import AudioTags
from app.library.domain.audio_scrape import (
    AudioArtistDetailDraft,
    AudioArtistDraft,
    AudioReleaseDraft,
    AudioTrackDraft,
)
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.orm_audio import AudioAlbumRow, AudioArtistRow
from app.library.infrastructure.repositories import ResourceRepository
from app.library.infrastructure.repositories_audio_assets import MAX_AUDIO_IMAGE_BYTES
from app.shared.config import settings
from app.shared.db.db import get_session
from app.shared.db.migrations import migrate
from app.shared.media_auth import sign_media_path
from app.shared.middleware.auth import require_token
from app.shared.runtime_paths import set_library_root, to_stored_library_path


class AudioImageTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        self.store = self.root / "library"
        self.prev_db = settings.db_path
        self.prev_token = settings.token
        settings.db_path = self.db_path
        settings.token = ""
        set_library_root(self.store)
        conn = sqlite3.connect(self.db_path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.api = FastAPI()
        self.api.include_router(audio_api.router, prefix="/library")
        self.api.include_router(audio_assets.router, prefix="/library")
        self.api.middleware("http")(require_token)

        async def override_session():
            async with self.factory() as session:
                yield session

        self.api.dependency_overrides[get_session] = override_session
        self.http = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.api), base_url="http://audio.test"
        )
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.AUDIO, title="Song", author="Artist")
            )
            assert resource.id is not None
            self.album_id = await repo.ingest_local_audio(
                resource.id,
                AudioTags(
                    title="Song",
                    artist="Artist",
                    album_artist="Artist",
                    album="Album",
                    track_number=1,
                    date="2024-05-03",
                ),
                fallback_title="Song",
            )
            await session.commit()
            assert self.album_id is not None
            album = await repo.get_audio_album(self.album_id)
            assert album is not None and album.artists
            self.artist_id = album.artists[0].id

    async def asyncTearDown(self) -> None:
        await self.http.aclose()
        await self.engine.dispose()
        settings.db_path = self.prev_db
        settings.token = self.prev_token
        set_library_root(None)
        self._tmp.cleanup()

    def _image(self, name: str, *, fmt: str = "PNG", color=(40, 90, 200)) -> Path:
        folder = self.root / "sources"
        folder.mkdir(exist_ok=True)
        path = folder / name
        Image.new("RGB", (8, 8), color).save(path, format=fmt)
        return path

    async def test_cover_and_artist_image_copy_replace_remove(self) -> None:
        png = self._image("cover.png")
        response = await self.http.put(
            f"/library/audio/albums/{self.album_id}/cover", json={"path": str(png)}
        )
        self.assertEqual(response.status_code, 200, response.text)
        album = response.json()
        cover_path = album["coverPath"]
        cover_url = album["coverUrl"]
        self.assertTrue(cover_path.startswith(f"audio/albums/{self.album_id}/"))
        self.assertFalse(Path(cover_path).is_absolute())
        self.assertEqual(cover_url, f"/library/audio/albums/{self.album_id}/cover/content")
        managed = self.store / Path(cover_path)
        self.assertTrue(managed.is_file())
        self.assertEqual(managed.read_bytes(), png.read_bytes())
        self.assertEqual(png.read_bytes(), managed.read_bytes())
        self.assertTrue(png.exists())

        image_response = await self.http.get(cover_url)
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response.headers["content-type"], "image/png")
        self.assertEqual(image_response.content, png.read_bytes())
        detail = (await self.http.get(f"/library/audio/albums/{self.album_id}")).json()
        self.assertEqual(detail["coverPath"], cover_path)

        jpg = self._image("cover.jpg", fmt="JPEG", color=(200, 90, 40))
        replaced = await self.http.put(
            f"/library/audio/albums/{self.album_id}/cover", json={"path": str(jpg)}
        )
        self.assertEqual(replaced.status_code, 200)
        new_path = replaced.json()["coverPath"]
        self.assertTrue(new_path.endswith(".jpg"))
        self.assertFalse(managed.exists())
        self.assertTrue((self.store / Path(new_path)).is_file())
        removed = await self.http.delete(f"/library/audio/albums/{self.album_id}/cover")
        self.assertEqual(removed.status_code, 200)
        self.assertIsNone(removed.json()["coverPath"])
        self.assertIsNone(removed.json()["coverUrl"])
        self.assertFalse((self.store / Path(new_path)).exists())
        self.assertTrue(jpg.exists())
        self.assertEqual(
            (await self.http.get(removed.json().get("coverUrl") or cover_url)).status_code, 404
        )

        avatar = self._image("avatar.webp", fmt="WEBP", color=(20, 160, 100))
        put_avatar = await self.http.put(
            f"/library/audio/artists/{self.artist_id}/image", json={"path": str(avatar)}
        )
        self.assertEqual(put_avatar.status_code, 200, put_avatar.text)
        body = put_avatar.json()
        self.assertTrue(body["imagePath"].startswith(f"audio/artists/{self.artist_id}/"))
        self.assertFalse(Path(body["imagePath"]).is_absolute())
        self.assertEqual(body["imageUrl"], f"/library/audio/artists/{self.artist_id}/image/content")
        self.assertTrue((self.store / Path(body["imagePath"])).is_file())
        avatar_response = await self.http.get(body["imageUrl"])
        self.assertEqual(avatar_response.status_code, 200)
        self.assertEqual(avatar_response.headers["content-type"], "image/webp")
        artists = (await self.http.get("/library/audio/artists")).json()
        me = next(item for item in artists["items"] if item["id"] == self.artist_id)
        self.assertEqual(me["imagePath"], body["imagePath"])
        deleted = await self.http.delete(f"/library/audio/artists/{self.artist_id}/image")
        self.assertEqual(deleted.status_code, 200)
        self.assertIsNone(deleted.json()["imagePath"])
        self.assertIsNone(deleted.json()["imageUrl"])
        self.assertTrue(avatar.exists())
        self.assertFalse((self.store / Path(body["imagePath"])).exists())
        self.assertEqual((await self.http.get(body["imageUrl"])).status_code, 404)

    async def test_invalid_images_leave_existing_cover_unchanged(self) -> None:
        original = self._image("original.png")
        ok = await self.http.put(
            f"/library/audio/albums/{self.album_id}/cover", json={"path": str(original)}
        )
        old_path = ok.json()["coverPath"]
        gif = self._image("bad.gif", fmt="GIF")
        broken = self.root / "sources" / "broken.png"
        broken.write_bytes(b"not an image")
        oversized = self.root / "sources" / "huge.png"
        with oversized.open("wb") as handle:
            handle.truncate(MAX_AUDIO_IMAGE_BYTES + 1)
        cases = [
            {"path": str(gif)},
            {"path": str(self.root / "missing.png")},
            {"path": str(broken)},
            {"path": str(oversized)},
            {"path": str(self.root)},
            {"path": ""},
        ]
        for body in cases:
            with self.subTest(body=body):
                response = await self.http.put(
                    f"/library/audio/albums/{self.album_id}/cover", json=body
                )
                self.assertEqual(response.status_code, 422)
        detail = (await self.http.get(f"/library/audio/albums/{self.album_id}")).json()
        self.assertEqual(detail["coverPath"], old_path)
        self.assertTrue((self.store / Path(old_path)).is_file())
        self.assertFalse(any(self.store.rglob("*.part")))
        missing = await self.http.put(
            "/library/audio/albums/999999/cover", json={"path": str(original)}
        )
        self.assertEqual(missing.status_code, 404)
        missing_artist = await self.http.put(
            "/library/audio/artists/999999/image", json={"path": str(original)}
        )
        self.assertEqual(missing_artist.status_code, 404)

    async def test_content_path_requires_bearer_or_signature(self) -> None:
        settings.token = "audio-secret"
        source = self._image("secret.png")
        unauth_put = await self.http.put(
            f"/library/audio/albums/{self.album_id}/cover", json={"path": str(source)}
        )
        self.assertEqual(unauth_put.status_code, 401)
        authed = await self.http.put(
            f"/library/audio/albums/{self.album_id}/cover",
            json={"path": str(source)},
            headers={"Authorization": "Bearer audio-secret"},
        )
        self.assertEqual(authed.status_code, 200, authed.text)
        signed = authed.json()["coverUrl"]
        self.assertIn("sig=", signed)
        self.assertIn("exp=", signed)
        raw = f"/library/audio/albums/{self.album_id}/cover/content"
        self.assertEqual((await self.http.get(raw)).status_code, 401)
        self.assertEqual((await self.http.get(signed)).status_code, 200)
        self.assertEqual(
            (await self.http.get(raw, headers={"Authorization": "Bearer audio-secret"})).status_code,
            200,
        )
        self.assertEqual(
            (await self.http.get(sign_media_path(raw) or raw)).status_code, 200
        )

    async def test_commit_failure_rolls_back_db_and_removes_new_copy(self) -> None:
        first = self._image("first.png")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            detail = await repo.set_audio_album_cover(self.album_id, str(first))
            old = detail.cover_path
        assert old is not None
        second = self._image("second.jpg", fmt="JPEG", color=(1, 2, 3))
        async with self.factory() as session:
            repo = ResourceRepository(session)
            with patch.object(session, "commit", new=AsyncMock(side_effect=RuntimeError("boom"))):
                with self.assertRaises(RuntimeError):
                    await repo.set_audio_album_cover(self.album_id, str(second))
        async with self.factory() as session:
            row = await session.get(AudioAlbumRow, self.album_id)
            assert row is not None
            self.assertEqual(row.cover_path, old)
        directory = self.store / f"audio/albums/{self.album_id}"
        self.assertEqual(len(list(directory.iterdir())), 1)
        self.assertTrue((self.store / Path(old)).is_file())
        self.assertTrue(second.exists())

    async def test_remove_never_deletes_external_path(self) -> None:
        external = self._image("external.png")
        async with self.factory() as session:
            row = await session.get(AudioAlbumRow, self.album_id)
            assert row is not None
            row.cover_path = str(external)
            await session.commit()
            repo = ResourceRepository(session)
            detail = await repo.remove_audio_album_cover(self.album_id)
            self.assertIsNone(detail.cover_path)
        self.assertTrue(external.exists())
        async with self.factory() as session:
            detail = await ResourceRepository(session).set_audio_album_cover(
                self.album_id, str(external)
            )
            stored = detail.cover_path
        assert stored is not None
        self.assertEqual(stored, to_stored_library_path(self.store / stored))
        self.assertFalse(Path(stored).is_absolute())
        self.assertTrue(external.exists())

    async def test_musicbrainz_confirm_keeps_manual_cover_and_image(self) -> None:
        cover = self._image("manual-cover.png")
        avatar = self._image("manual-avatar.jpg", fmt="JPEG")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            with_cover = await repo.set_audio_album_cover(self.album_id, str(cover))
            with_image = await repo.set_audio_artist_image(self.artist_id, str(avatar))
            self.assertIsNotNone(with_cover.cover_path)
            self.assertIsNotNone(with_image.image_path)
            artist_id_draft = AudioArtistDraft(
                mbid="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                name="MB Artist",
                sort_name="Artist, MB",
            )
            await repo.apply_audio_artist_musicbrainz(
                self.artist_id,
                AudioArtistDetailDraft(
                    mbid="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                    name="MB Artist",
                    sort_name="Artist, MB",
                ),
            )
            current = await repo.get_audio_album(self.album_id)
            assert current is not None
            updated = await repo.apply_audio_musicbrainz(
                self.album_id,
                AudioReleaseDraft(
                    mbid="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                    title="MB Album",
                    artists=(artist_id_draft,),
                    tracks=(AudioTrackDraft(title="Song", disc_number=1, track_number=1),),
                ),
                expected_revision=current.revision,
                overwrite=True,
            )
            self.assertEqual(updated.cover_path, with_cover.cover_path)
            artist_after = await repo.get_audio_artist(self.artist_id)
            assert artist_after is not None
            self.assertEqual(artist_after.image_path, with_image.image_path)
        self.assertTrue((self.store / Path(with_cover.cover_path or "")).is_file())
        self.assertTrue((self.store / Path(with_image.image_path or "")).is_file())


if __name__ == "__main__":
    unittest.main()
