"""通用 creators / resource_credits / 角色注册表 / 旧数据回填。"""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.infrastructure.creator_backfill import backfill_creator_credits
from app.library.application.audio_tags import AudioTags
from app.library.domain.credits import roles_in_group
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.orm import (
    CreatorRow,
    PersonRow,
    ResourceCreditRow,
    ResourceRow,
)
from app.library.infrastructure.orm_audio import AudioArtistRow
from app.library.infrastructure.repositories import (
    PersonRepository,
    ResourceRepository,
)
from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import MIGRATIONS_DIR, migrate


class CreatorApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "creators.db"
        settings.token = ""
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        db_module._engine = None
        db_module._async_session_factory = None
        self._tmpdir.cleanup()

    def _sql(self, sql: str, params: tuple = ()) -> int:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                return int(conn.execute(sql, params).lastrowid)
        finally:
            conn.close()

    def _resource(self, title: str, type_: str = "image", author: str | None = None) -> int:
        return self._sql(
            "INSERT INTO resources (type,title,author,status) VALUES (?,?,?,'active')",
            (type_, title, author),
        )

    def _creator(self, name: str, **extra) -> dict:
        payload = {"name": name, **extra}
        response = self.client.post("/library/creators", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["data"]

    def _put_credits(self, resource_id: int, credits: list[dict]):
        return self.client.put(
            f"/library/resources/{resource_id}/credits", json={"credits": credits}
        )

    def test_capabilities_expose_role_groups_per_type(self) -> None:
        response = self.client.get("/library/creators/capabilities")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()["data"]
        self.assertEqual(
            [group["key"] for group in body["groups"]],
            ["authorship", "music", "performing"],
        )
        types = {item["type"]: item for item in body["types"]}
        self.assertEqual(types["audio"]["defaultCreditRole"], "album_artist")
        self.assertEqual(set(types["audio"]["creditGroups"]), {"music", "performing"})
        self.assertNotIn("author", types["audio"]["roles"])
        self.assertIn("authorship", types["image"]["creditGroups"])
        self.assertEqual(types["work_directory"]["defaultCreditRole"], None)

    def test_creator_list_detail_filters_and_no_auto_name_merge(self) -> None:
        image = self._resource("Book")
        novel = self._resource("Novel", "novel")
        audio = self._resource("Song", "audio")
        alice1 = self._creator("Alice")
        alice2 = self._creator("Alice")
        bob = self._creator("Bob")
        self.assertNotEqual(alice1["id"], alice2["id"])
        for rid, cid, role in (
            (image, alice1["id"], "author"),
            (novel, alice2["id"], "author"),
            (audio, bob["id"], "artist"),
        ):
            put = self._put_credits(rid, [{"creatorId": cid, "role": role}])
            self.assertEqual(put.status_code, 200, put.text)
        listing = self.client.get("/library/creators").json()["data"]
        names = [item["name"] for item in listing["items"]]
        self.assertEqual(names.count("Alice"), 2)
        self.assertEqual(listing["total"], 3)
        authorship = self.client.get(
            "/library/creators", params={"group": "authorship"}
        ).json()["data"]
        self.assertEqual({item["id"] for item in authorship["items"]}, {alice1["id"], alice2["id"]})
        image_only = self.client.get(
            "/library/creators", params={"role": "author", "type": "image"}
        ).json()["data"]
        self.assertEqual([item["id"] for item in image_only["items"]], [alice1["id"]])
        audio_only = self.client.get(
            "/library/creators", params={"type": "audio"}
        ).json()["data"]
        self.assertEqual([item["id"] for item in audio_only["items"]], [bob["id"]])
        self.assertEqual(self.client.get("/library/creators", params={"group": "nope"}).status_code, 422)

        detail = self.client.get(f"/library/creators/{alice1['id']}").json()["data"]
        self.assertEqual(detail["resourceCount"], 1)
        self.assertEqual(detail["roles"], ["author"])
        self.assertEqual(detail["roleGroups"], ["authorship"])
        self.assertEqual(detail["groups"][0]["type"], "image")
        self.assertEqual(detail["groups"][0]["items"][0]["title"], "Book")
        self.assertEqual(detail["resources"][0]["role"], "author")

        # 改名成另一个 creator 的同名：不合并，仍是两个 id。
        patch = self.client.patch(
            f"/library/creators/{alice2['id']}", json={"name": "Alice"}
        )
        self.assertEqual(patch.status_code, 200, patch.text)
        self.assertEqual(self.client.get("/library/creators").json()["data"]["total"], 3)
        self.assertEqual(
            self.client.get(f"/library/creators/{alice1['id']}").json()["data"]["name"], "Alice"
        )
        # 删除一个同名 creator 不影响另一个，也不把作品并到另一个身上。
        deleted = self.client.delete(f"/library/creators/{alice2['id']}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"/library/creators/{alice2['id']}").status_code, 404)
        self.assertEqual(
            self.client.get(f"/library/creators/{alice1['id']}").json()["data"]["resourceCount"],
            1,
        )
        self.assertEqual(
            self.client.get(f"/library/resources/{novel}/credits").json()["data"]["credits"], []
        )

    def test_mbid_identity_and_explicit_merge(self) -> None:
        first = self._creator("Name A", mbid="ABCD-1")
        duplicate = self.client.post(
            "/library/creators", json={"name": "Name B", "mbid": "abcd-1"}
        )
        self.assertEqual(duplicate.status_code, 409)
        second = self._creator("Name B")
        image = self._resource("Pic")
        self._put_credits(image, [{"creatorId": first["id"], "role": "author"}])
        merged = self.client.post(
            f"/library/creators/{second['id']}/merge", json={"sourceId": first["id"]}
        )
        self.assertEqual(merged.status_code, 200, merged.text)
        body = merged.json()["data"]
        self.assertEqual(body["id"], second["id"])
        self.assertEqual(body["resourceCount"], 1)
        self.assertEqual(self.client.get(f"/library/creators/{first['id']}").status_code, 404)

    def test_resource_credits_put_validates_type_capability_and_mirrors_author(self) -> None:
        image = self._resource("Pic")
        author = self._creator("Writer")
        translator = self._creator("Translator")
        bad = self._put_credits(image, [{"creatorId": author["id"], "role": "composer"}])
        self.assertEqual(bad.status_code, 422)
        bad_type = self._put_credits(image, [{"creatorId": author["id"], "role": "artist"}])
        self.assertEqual(bad_type.status_code, 422)
        ok = self._put_credits(
            image,
            [
                {"creatorId": author["id"], "role": "author", "credit": "Writer Display"},
                {"creatorId": translator["id"], "role": "translator", "position": 1},
            ],
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        credits = ok.json()["data"]["credits"]
        self.assertEqual({item["role"] for item in credits}, {"author", "translator"})
        self.assertEqual(ok.json()["data"]["author"], "Writer Display")
        detail = self.client.get(f"/library/creators/{author['id']}").json()["data"]
        self.assertEqual(detail["resourceCount"], 1)
        # 作者页 adapter 也来自 credits。
        author_detail = self.client.get("/library/authors/Writer").json()["data"]
        self.assertEqual(author_detail["creatorId"], author["id"])
        self.assertEqual(author_detail["groups"][0]["items"][0]["title"], "Pic")
        # 作者资料写 creator，并保留旧表镜像。
        saved = self.client.put(
            "/library/authors/Writer/profile",
            json={"bio": "简介", "avatar_url": "", "links": ["https://example.com"]},
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(
            self.client.get(f"/library/creators/{author['id']}").json()["data"]["bio"], "简介"
        )


class CreatorWritePathTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.db_path = self.root / "t.db"
        conn = sqlite3.connect(self.db_path)
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self.db_path.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _credits(self, session, resource_id: int):
        return (
            await session.execute(
                select(ResourceCreditRow.role, CreatorRow.name, CreatorRow.id)
                .join(CreatorRow, CreatorRow.id == ResourceCreditRow.creator_id)
                .where(ResourceCreditRow.resource_id == resource_id)
                .order_by(ResourceCreditRow.role, CreatorRow.name)
            )
        ).all()

    async def test_resource_author_credit_lifecycle_and_audio_split(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            first = await repo.create(Resource(type=ResourceType.IMAGE, title="a", author="作者甲"))
            second = await repo.create(Resource(type=ResourceType.IMAGE, title="b", author="作者甲"))
            rows = await self._credits(session, first.id)
            self.assertEqual([(r[0], r[1]) for r in rows], [("author", "作者甲")])
            rows2 = await self._credits(session, second.id)
            self.assertEqual(rows2[0][2], rows[0][2])  # 同一作者字段复用 author creator
            changed = Resource(type=ResourceType.IMAGE, title="a", author="作者乙", status=first.status)
            await repo.update(first.id, changed)
            self.assertEqual(
                [(r[0], r[1]) for r in await self._credits(session, first.id)],
                [("author", "作者乙")],
            )
            self.assertIsNotNone(await session.get(CreatorRow, rows[0][2]))  # 旧实体不自动删/合并
            cleared = Resource(type=ResourceType.IMAGE, title="a", author=None, status=first.status)
            await repo.update(first.id, cleared)
            self.assertEqual(await self._credits(session, first.id), [])
            # audio 的旧 author 字段按类型默认角色 album_artist 写，并按分号拆成多个艺人。
            audio = await repo.create(
                Resource(type=ResourceType.AUDIO, title="song", author="甲;乙")
            )
            credits = await self._credits(session, audio.id)
            self.assertEqual(
                sorted((r[0], r[1]) for r in credits),
                [("album_artist", "乙"), ("album_artist", "甲")],
            )
            artists = (
                await session.execute(
                    select(AudioArtistRow.name).order_by(AudioArtistRow.name)
                )
            ).scalars().all()
            self.assertEqual(sorted(artists), ["乙", "甲"])

    async def test_person_write_paths_merge_delete_and_display_credits(self) -> None:
        async with self.factory() as session:
            resources = ResourceRepository(session)
            image = await resources.create(Resource(type=ResourceType.IMAGE, title="cast"))
            persons = PersonRepository(session)
            first = await persons.create("演员 A", "简介", None, ["别名"])
            second = await persons.create("演员 B", None, None, [])
            row = await session.get(PersonRow, first.id)
            assert row is not None and row.creator_id is not None
            creator_id = row.creator_id
            await persons.add_resources([image.id], [first.id])
            self.assertEqual(
                [(r[0], r[1]) for r in await self._credits(session, image.id)],
                [("performer", "演员 A")],
            )
            renamed = await persons.update(first.id, name="演员 A2")
            assert renamed is not None
            self.assertEqual(renamed.name, "演员 A2")
            creator = await session.get(CreatorRow, creator_id)
            assert creator is not None
            self.assertEqual(creator.name, "演员 A2")
            merged = await persons.merge(first.id, second.id)
            assert merged is not None
            self.assertEqual(len(await self._credits(session, image.id)), 1)
            await persons.add_resources([image.id], [second.id])
            # 再建一个同名不同人，删除/合并都不影响它。
            other = await persons.create("演员 A2", None, None, [])
            await persons.delete(first.id)
            self.assertIsNone(await session.get(CreatorRow, creator_id))
            self.assertIsNotNone(await session.get(PersonRow, other.id))
            remaining = await persons.get(other.id)
            assert remaining is not None
            self.assertIsNotNone(remaining.id)

    async def test_audio_ingest_splits_names_and_artist_list_is_credit_driven(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            audio = await repo.create(
                Resource(type=ResourceType.AUDIO, title="song", author="Band;Duo")
            )
            await repo.add_file(
                audio.id,
                path=str(self.root / "song.mp3"),
                sha256="a" * 64,
                size=3,
                format_="mp3",
                role="primary",
            )
            await repo.ingest_local_audio(
                audio.id,
                AudioTags(
                    title="song",
                    artist="Singer;Partner",
                    album_artist="Band;Duo",
                    album="Album",
                    track_number=1,
                ),
            )
            await session.commit()
            rows = await self._credits(session, audio.id)
            self.assertEqual(
                sorted((r[0], r[1]) for r in rows),
                [
                    ("album_artist", "Band"),
                    ("album_artist", "Duo"),
                    ("artist", "Partner"),
                    ("artist", "Singer"),
                ],
            )
            artist_names = (
                await session.execute(select(AudioArtistRow.name))
            ).scalars().all()
            self.assertNotIn("Band;Duo", artist_names)
            self.assertNotIn("Singer;Partner", artist_names)
            artists = await repo.list_audio_artists()
            self.assertEqual({item.name for item in artists.items}, {"Band", "Duo", "Singer", "Partner"})
            # 艺术家页由 credits 驱动：把 credit 删掉后即使 audio 关系还在也不出现。
            await session.execute(
                delete(ResourceCreditRow).where(ResourceCreditRow.role == "artist")
            )
            await session.commit()
            artists = await repo.list_audio_artists()
            self.assertEqual({item.name for item in artists.items}, {"Band", "Duo"})


class LegacyBackfillTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "legacy.db"
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys=ON")
        migrate(conn)
        conn.close()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_backfill_isolates_sources_splits_artists_and_is_idempotent(self) -> None:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                image = conn.execute(
                    "INSERT INTO resources(type,title,author,status) VALUES('image','Pic','Band','active')"
                ).lastrowid
                novel = conn.execute(
                    "INSERT INTO resources(type,title,author,status) VALUES('novel','Book','作者甲','active')"
                ).lastrowid
                song1 = conn.execute(
                    "INSERT INTO resources(type,title,author,status) VALUES('audio','S1','Band','active')"
                ).lastrowid
                song2 = conn.execute(
                    "INSERT INTO resources(type,title,author,status) VALUES('audio','S2','Band','active')"
                ).lastrowid
                band = conn.execute(
                    "INSERT INTO audio_artists(name) VALUES('Band')"
                ).lastrowid
                merged = conn.execute(
                    "INSERT INTO audio_artists(name) VALUES('Singer;Partner')"
                ).lastrowid
                album = conn.execute(
                    "INSERT INTO audio_albums(title) VALUES('Album')"
                ).lastrowid
                conn.execute(
                    "INSERT INTO audio_album_artists(album_id,artist_id,position,credit) VALUES(?,?,0,'Band')",
                    (album, band),
                )
                for song in (song1, song2):
                    conn.execute(
                        "INSERT INTO audio_tracks(resource_id,album_id,title) VALUES(?,?, 'song')",
                        (song, album),
                    )
                    conn.execute(
                        "INSERT INTO audio_track_artists(resource_id,artist_id,position,credit) "
                        "VALUES(?,?,0,'Singer;Partner')",
                        (song, merged),
                    )
                person = conn.execute("INSERT INTO persons(name,description) VALUES('演员P','简介')").lastrowid
                conn.execute(
                    "INSERT INTO resource_persons(resource_id,person_id,role,character) "
                    "VALUES(?,?,'角色','名')",
                    (image, person),
                )
                conn.execute(
                    "INSERT INTO person_profiles(person_id,bio,avatar_url,links,updated_at) "
                    "VALUES(?, '人物简介', 'https://a/p.png', '[\"https://p\"]', '2026-01-01T00:00:00')",
                    (person,),
                )
                conn.execute(
                    "INSERT INTO author_profiles(name,bio,avatar_url,links,updated_at) "
                    "VALUES('作者甲', '作者简介', 'https://a/a.png', '[\"https://a\"]', '2026-01-01T00:00:00')"
                )

            added = backfill_creator_credits(conn)
            self.assertGreater(added, 0)
            creators = conn.execute(
                "SELECT id,name,source,bio,links FROM creators ORDER BY id"
            ).fetchall()
            by_key = {(row["name"], row["source"]): row for row in creators}
            self.assertIn(("Band", "author"), by_key)
            self.assertIn(("Band", "audio"), by_key)
            self.assertNotEqual(
                by_key[("Band", "author")]["id"], by_key[("Band", "audio")]["id"]
            )  # 同名作者与音乐人不自动合并
            self.assertEqual(by_key[("作者甲", "author")]["bio"], "作者简介")
            self.assertEqual(by_key[("演员P", "person")]["bio"], "人物简介")
            self.assertEqual(by_key[("演员P", "person")]["links"], '["https://p"]')

            # 分号合并的音频艺人被拆成两个 creator，权重关系也拆开。
            audio_artists = conn.execute(
                "SELECT name FROM audio_artists ORDER BY name"
            ).fetchall()
            names = [row[0] for row in audio_artists]
            self.assertNotIn("Singer;Partner", names)
            self.assertEqual(sorted(names), ["Band", "Partner", "Singer"])
            self.assertEqual(
                conn.execute("SELECT count(*) FROM audio_track_artists").fetchone()[0], 4
            )
            audio_credits = conn.execute(
                "SELECT rc.resource_id, rc.role, c.name FROM resource_credits rc "
                "JOIN creators c ON c.id=rc.creator_id "
                "WHERE rc.resource_id IN (?,?) ORDER BY rc.resource_id, rc.role, c.name",
                (song1, song2),
            ).fetchall()
            expected = [
                (song, "album_artist", "Band") for song in (song1, song2)
            ] + [(song, "artist", "Partner") for song in (song1, song2)] + [
                (song, "artist", "Singer") for song in (song1, song2)
            ]
            self.assertEqual(
                sorted((int(r[0]), r[1], r[2]) for r in audio_credits),
                sorted(expected),
            )
            # 旧资源 author 回填：图片作者 Band 与音频 Band 是不同 creator。
            image_credit = conn.execute(
                "SELECT rc.role, c.id, c.source FROM resource_credits rc "
                "JOIN creators c ON c.id=rc.creator_id WHERE rc.resource_id=?",
                (image,),
            ).fetchall()
            self.assertEqual(
                sorted((r[0], r[2]) for r in image_credit),
                [("author", "author"), ("performer", "person")],
            )
            person_row = conn.execute(
                "SELECT creator_id FROM persons WHERE id=?", (person,)
            ).fetchone()
            self.assertIsNotNone(person_row[0])
            self.assertEqual(
                conn.execute(
                    "SELECT count(*) FROM resource_credits WHERE creator_id=? AND role='performer'",
                    (person_row[0],),
                ).fetchone()[0],
                1,
            )
            self.assertIsNotNone(
                conn.execute(
                    "SELECT 1 FROM resource_credits WHERE resource_id=? AND role='author'",
                    (novel,),
                ).fetchone()
            )
            counts_before = conn.execute("SELECT count(*) FROM resource_credits").fetchone()[0]
            self.assertEqual(backfill_creator_credits(conn), 0)
            self.assertEqual(
                conn.execute("SELECT count(*) FROM resource_credits").fetchone()[0],
                counts_before,
            )
            # 删除 creator/credit 后，再回填不会把旧数据复活。
            conn.execute("DELETE FROM creators WHERE id=?", (by_key[("Band", "author")]["id"],))
            conn.commit()
            self.assertEqual(backfill_creator_credits(conn), 0)
            self.assertIsNone(
                conn.execute(
                    "SELECT 1 FROM resource_credits WHERE resource_id=? AND role='author'",
                    (image,),
                ).fetchone()
            )
            self.assertIsNotNone(
                conn.execute(
                    "SELECT 1 FROM creators WHERE name='Band' AND source='audio'"
                ).fetchone()
            )
        finally:
            conn.close()

    def test_migration_0086_hook_runs_backfill_on_upgrade(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            legacy_dir = Path(tmp) / "migrations"
            legacy_dir.mkdir()
            for path in MIGRATIONS_DIR.glob("*.sql"):
                version = int(path.name.split("_", 1)[0])
                if version < 86:
                    shutil.copy2(path, legacy_dir / path.name)
            db_path = Path(tmp) / "upgrade.db"
            conn = sqlite3.connect(db_path)
            try:
                with patch("app.shared.db.migrations.MIGRATIONS_DIR", legacy_dir):
                    conn.execute("PRAGMA foreign_keys=ON")
                    migrate(conn)
                    conn.execute(
                        "INSERT INTO resources(type,title,author,status) VALUES('image','Old','Old Author','active')"
                    )
                    conn.commit()
                with patch("app.shared.db.migrations.MIGRATIONS_DIR", MIGRATIONS_DIR):
                    expected = sum(
                        1
                        for path in MIGRATIONS_DIR.glob("*.sql")
                        if int(path.name.split("_", 1)[0]) >= 86
                    )
                    self.assertEqual(migrate(conn), expected)
                    latest = max(
                        int(path.name.split("_", 1)[0])
                        for path in MIGRATIONS_DIR.glob("*.sql")
                    )
                self.assertEqual(
                    conn.execute("SELECT max(version) FROM schema_version").fetchone()[0], latest
                )
                self.assertIsNotNone(
                    conn.execute(
                        "SELECT 1 FROM resource_credits WHERE role='author' AND credit='Old Author'"
                    ).fetchone()
                )
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
