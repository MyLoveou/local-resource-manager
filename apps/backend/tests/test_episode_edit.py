"""入库后追加 / 移除 / 修改剧集。"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text

from app.library.api.episode_edit import (
    EpisodeUpdate,
    NewEpisode,
    NewExtra,
    RenameFiles,
    append_episode,
    append_extra,
    remove_episode,
    remove_extra,
    rename_episode_files,
)
from app.library.api.episode_extra import ExtraUpdate, update_extra
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from tests.episode_edit_support import EpisodeEditTestBase


class EpisodeEditTests(EpisodeEditTestBase):
    async def test_append_creates_season_file_and_episode(self) -> None:
        rid = await self._series()
        source = self._video("S01E01.mp4", b"episode-one")
        async with self.factory() as session:
            result = await append_episode(rid, NewEpisode(path=str(source), season=1, episode=1), session)
        async with self.factory() as session:
            row = (
                await session.execute(
                    text(
                        """SELECT e.episode_number, f.path, f.role, s.season_number
                        FROM episodes e JOIN files f ON f.id=e.file_id
                        JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid"""
                    ),
                    {"rid": rid},
                )
            ).first()
        assert row is not None
        self.assertEqual(row[0], 1)
        self.assertEqual(row[3], 1)
        self.assertEqual(row[2], "primary")
        self.assertTrue(Path(row[1]).is_file())
        self.assertGreater(result["id"], 0)

    async def test_append_rejects_duplicate_file_and_slot(self) -> None:
        rid = await self._series()
        first = self._video("a.mp4", b"same-bytes")
        async with self.factory() as session:
            await append_episode(rid, NewEpisode(path=str(first), season=1, episode=1), session)
        async with self.factory() as session:
            with self.assertRaises(Exception) as duplicate:
                await append_episode(rid, NewEpisode(path=str(first), season=1, episode=2), session)
        self.assertEqual(getattr(duplicate.exception, "status_code", None), 409)

        second = self._video("b.mp4", b"other-bytes")
        async with self.factory() as session:
            with self.assertRaises(Exception) as slot:
                await append_episode(rid, NewEpisode(path=str(second), season=1, episode=1), session)
        self.assertEqual(getattr(slot.exception, "status_code", None), 409)

    async def test_remove_deletes_rows_and_promotes_next_file(self) -> None:
        rid = await self._series()
        for number, payload in ((1, b"one"), (2, b"two")):
            source = self._video(f"e{number}.mp4", payload)
            async with self.factory() as session:
                await append_episode(rid, NewEpisode(path=str(source), season=1, episode=number), session)
        async with self.factory() as session:
            episode_id = await session.scalar(
                text(
                    """SELECT e.id FROM episodes e JOIN seasons s ON s.id=e.season_id
                    WHERE s.resource_id=:rid AND e.episode_number=1"""
                ),
                {"rid": rid},
            )
        async with self.factory() as session:
            await remove_episode(rid, int(episode_id), session)
        async with self.factory() as session:
            remaining = await session.scalar(
                text("SELECT COUNT(*) FROM episodes e JOIN seasons s ON s.id=e.season_id WHERE s.resource_id=:rid"),
                {"rid": rid},
            )
            primary = await session.scalar(
                text("SELECT COUNT(*) FROM files WHERE resource_id=:rid AND role='primary'"),
                {"rid": rid},
            )
        self.assertEqual(remaining, 1)
        self.assertEqual(primary, 1)

    async def test_append_requires_series_type(self) -> None:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(type=ResourceType.VIDEO, title="单片", status=ResourceStatus.ACTIVE)
            )
            await session.commit()
        source = self._video("movie.mp4", b"movie")
        async with self.factory() as session:
            with self.assertRaises(Exception) as error:
                await append_episode(resource.id, NewEpisode(path=str(source), season=1, episode=1), session)
        self.assertEqual(getattr(error.exception, "status_code", None), 404)

    async def test_append_same_and_cross_directory_sources(self) -> None:
        rid = await self._series()
        first = self._video("batch/e1.mp4", b"batch-one")
        second = self._video("batch/e2.mp4", b"batch-two")
        cross = self._video("elsewhere/S02E01.mkv", b"cross-season")
        for source, season, episode in ((first, 1, 1), (second, 1, 2), (cross, 2, 1)):
            async with self.factory() as session:
                await append_episode(
                    rid, NewEpisode(path=str(source), season=season, episode=episode), session
                )

        async with self.factory() as session:
            rows = (
                await session.execute(
                    text(
                        """SELECT s.season_number, e.episode_number, f.path, f.role
                        FROM episodes e JOIN files f ON f.id=e.file_id
                        JOIN seasons s ON s.id=e.season_id
                        WHERE s.resource_id=:rid ORDER BY s.season_number, e.episode_number"""
                    ),
                    {"rid": rid},
                )
            ).all()
        self.assertEqual([(row[0], row[1]) for row in rows], [(1, 1), (1, 2), (2, 1)])
        package = self.store / "anime" / str(rid)
        ep1_path, ep2_path, season2_path = (Path(row[2]) for row in rows)
        self.assertEqual(ep1_path.parent, package / "seasons" / "01")
        self.assertEqual(ep2_path.parent, package / "seasons" / "01")
        self.assertEqual(season2_path.parent, package / "seasons" / "02")
        self.assertTrue(ep1_path.name.startswith("S01E01-"))
        self.assertTrue(ep2_path.name.startswith("S01E02-"))
        self.assertTrue(season2_path.name.startswith("S02E01-"))
        self.assertEqual([row[3] for row in rows], ["primary", "episode", "episode"])
        for path in (ep1_path, ep2_path, season2_path):
            self.assertTrue(path.is_file())
        for source in (first, second, cross):
            self.assertTrue(source.is_file(), "追加是复制，源文件应保留")
        self.assertEqual(
            await self._count("SELECT COUNT(*) FROM seasons WHERE resource_id=:rid", {"rid": rid}), 2
        )

    async def test_append_copies_video_only_not_subtitle_sidecar(self) -> None:
        """现有实现只复制视频；同目录 sidecar 字幕不自动登记、不复制。"""
        rid = await self._series()
        video = self._video("sidecar/e03.mkv", b"episode-three")
        sidecar = self._video("sidecar/e03.ass", b"subtitle-bytes")
        async with self.factory() as session:
            await append_episode(rid, NewEpisode(path=str(video), season=1, episode=3), session)

        episode = await self._episode(rid, 1, 3)
        self.assertEqual(
            await self._count("SELECT COUNT(*) FROM subtitle_tracks WHERE resource_id=:rid", {"rid": rid}),
            0,
        )
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM files WHERE resource_id=:rid AND role IN ('subtitle','episode_cover')",
                {"rid": rid},
            ),
            0,
        )
        self.assertTrue(sidecar.is_file())
        self.assertFalse(
            (self.store / "anime" / str(rid) / "seasons" / "01" / "subs").exists()
        )
        self.assertTrue(Path(str(episode["video_path"])).is_file())

    async def test_append_duplicate_leaves_no_orphan_files(self) -> None:
        rid = await self._series()
        source = self._video("dup/e1.mp4", b"unique-payload")
        async with self.factory() as session:
            await append_episode(rid, NewEpisode(path=str(source), season=1, episode=1), session)
        before_files = await self._count("SELECT COUNT(*) FROM files WHERE resource_id=:rid", {"rid": rid})
        before_tree = self._tree()

        same_bytes = self._video("dup/copy.mp4", b"unique-payload")
        cases = (
            NewEpisode(path=str(source), season=1, episode=2),
            NewEpisode(path=str(same_bytes), season=1, episode=2),
            NewEpisode(path=str(self._video("dup/other.mp4", b"other-payload")), season=1, episode=1),
        )
        for body in cases:
            async with self.factory() as session:
                with self.assertRaises(Exception) as error:
                    await append_episode(rid, body, session)
            self.assertEqual(getattr(error.exception, "status_code", None), 409)

        self.assertEqual(
            await self._count("SELECT COUNT(*) FROM files WHERE resource_id=:rid", {"rid": rid}),
            before_files,
        )
        self.assertEqual(self._tree(), before_tree)
        self.assertEqual(list(self.store.glob(".append-*")), [])
        self.assertEqual(
            await self._count("SELECT COUNT(*) FROM seasons WHERE resource_id=:rid", {"rid": rid}), 1
        )

    async def test_remove_cleans_episode_assets_and_keeps_other_episodes(self) -> None:
        rid = await self._series()
        sources = {}
        for number, payload in ((1, b"ep-one"), (2, b"ep-two")):
            sources[number] = self._video(f"assets/e{number}.mp4", payload)
            async with self.factory() as session:
                await append_episode(
                    rid, NewEpisode(path=str(sources[number]), season=1, episode=number), session
                )
        first = await self._episode(rid, 1, 1)
        second = await self._episode(rid, 1, 2)
        first_cover, first_subtitle = await self._add_episode_assets(rid, first)
        second_cover, second_subtitle = await self._add_episode_assets(rid, second)

        # 资源级字幕（episode_id 为空）不属于任何一集，删集不应动它
        resource_subtitle = self.store / "anime" / str(rid) / "subtitles" / "work.ass"
        resource_subtitle.parent.mkdir(parents=True, exist_ok=True)
        resource_subtitle.write_bytes(b"work-level")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            sub_row = await repo.add_file(
                rid, path=str(resource_subtitle), sha256=None,
                size=resource_subtitle.stat().st_size, format_="ass",
                role="subtitle", commit=False,
            )
            await session.execute(
                text(
                    "INSERT INTO subtitle_tracks (resource_id, file_id, episode_id) "
                    "VALUES (:rid, :fid, NULL)"
                ),
                {"rid": rid, "fid": sub_row.id},
            )
            await session.commit()

        async with self.factory() as session:
            await remove_episode(rid, int(first["eid"]), session)

        self.assertEqual(
            await self._count("SELECT COUNT(*) FROM episodes WHERE id=:eid", {"eid": int(first["eid"])}),
            0,
        )
        self.assertEqual(
            await self._count("SELECT COUNT(*) FROM episodes WHERE id=:eid", {"eid": int(second["eid"])}),
            1,
        )
        async with self.factory() as session:
            remaining = set(
                (
                    await session.scalars(
                        text("SELECT path FROM files WHERE resource_id=:rid"), {"rid": rid}
                    )
                ).all()
            )
            tracks = set(
                (
                    await session.scalars(
                        text(
                            "SELECT episode_id FROM subtitle_tracks WHERE resource_id=:rid"
                        ),
                        {"rid": rid},
                    )
                ).all()
            )
            progress = set(
                (
                    await session.scalars(
                        text("SELECT file_id FROM playback_progress WHERE resource_id=:rid"),
                        {"rid": rid},
                    )
                ).all()
            )
        first_video = Path(str(first["video_path"]))
        second_video = Path(str(second["video_path"]))
        for gone in (first_video, first_cover, first_subtitle):
            self.assertNotIn(str(gone), remaining)
            self.assertFalse(gone.exists(), f"库内专属文件应删除: {gone}")
        for kept in (second_video, second_cover, second_subtitle, resource_subtitle):
            self.assertIn(str(kept), remaining)
            self.assertTrue(kept.is_file(), f"其他集/资源级文件应保留: {kept}")
        self.assertEqual(tracks, {None, int(second["eid"])})
        self.assertEqual(progress, {int(second["file_id"])})
        for source in sources.values():
            self.assertTrue(source.is_file(), "源文件不在库内，应保留")

    async def test_remove_primary_promotes_next_and_clears_progress(self) -> None:
        rid = await self._series()
        for number, payload in ((1, b"primary-one"), (2, b"episode-two")):
            source = self._video(f"promote/e{number}.mp4", payload)
            async with self.factory() as session:
                await append_episode(rid, NewEpisode(path=str(source), season=1, episode=number), session)
        first = await self._episode(rid, 1, 1)
        second = await self._episode(rid, 1, 2)
        self.assertEqual(first["role"], "primary")
        self.assertEqual(second["role"], "episode")
        async with self.factory() as session:
            for episode in (first, second):
                await session.execute(
                    text(
                        "INSERT INTO playback_progress (file_id, resource_id, position) "
                        "VALUES (:fid, :rid, 33.0)"
                    ),
                    {"fid": episode["file_id"], "rid": rid},
                )
            await session.commit()

        async with self.factory() as session:
            await remove_episode(rid, int(first["eid"]), session)

        async with self.factory() as session:
            primary = list(
                (
                    await session.scalars(
                        text("SELECT id FROM files WHERE resource_id=:rid AND role='primary'"),
                        {"rid": rid},
                    )
                ).all()
            )
            progress = (
                await session.execute(
                    text(
                        """SELECT p.file_id, p.position, f.path FROM playback_progress p
                        JOIN files f ON f.id=p.file_id WHERE p.resource_id=:rid"""
                    ),
                    {"rid": rid},
                )
            ).all()
            orphaned = await session.scalar(
                text(
                    "SELECT COUNT(*) FROM playback_progress p "
                    "LEFT JOIN files f ON f.id=p.file_id WHERE f.id IS NULL"
                )
            )
        self.assertEqual(primary, [int(second["file_id"])])
        self.assertEqual([(int(row[0]), row[1]) for row in progress], [(int(second["file_id"]), 33.0)])
        self.assertEqual(orphaned, 0)
        self.assertFalse(Path(str(first["video_path"])).exists())
        self.assertTrue(Path(str(second["video_path"])).is_file())

    async def test_remove_keeps_subtitle_file_shared_with_other_episode(self) -> None:
        rid = await self._series()
        for number, payload in ((1, b"shared-one"), (2, b"shared-two")):
            source = self._video(f"shared/e{number}.mp4", payload)
            async with self.factory() as session:
                await append_episode(rid, NewEpisode(path=str(source), season=1, episode=number), session)
        first = await self._episode(rid, 1, 1)
        second = await self._episode(rid, 1, 2)
        shared = Path(str(first["video_path"])).parent / "subs" / "shared.ass"
        shared.parent.mkdir(parents=True, exist_ok=True)
        shared.write_bytes(b"shared-subtitle")
        async with self.factory() as session:
            repo = ResourceRepository(session)
            shared_row = await repo.add_file(
                rid, path=str(shared), sha256=None, size=shared.stat().st_size,
                format_="ass", role="subtitle", commit=False,
            )
            for episode in (first, second):
                await session.execute(
                    text(
                        "INSERT INTO subtitle_tracks (resource_id, file_id, episode_id) "
                        "VALUES (:rid, :fid, :eid)"
                    ),
                    {"rid": rid, "fid": shared_row.id, "eid": episode["eid"]},
                )
            await session.commit()

        async with self.factory() as session:
            await remove_episode(rid, int(first["eid"]), session)

        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM subtitle_tracks WHERE episode_id=:eid",
                {"eid": int(first["eid"])},
            ),
            0,
        )
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM subtitle_tracks WHERE episode_id=:eid",
                {"eid": int(second["eid"])},
            ),
            1,
        )
        self.assertEqual(
            await self._count("SELECT COUNT(*) FROM files WHERE path=:path", {"path": str(shared)}), 1
        )
        self.assertTrue(shared.is_file(), "仍被其他集引用的字幕文件应保留")

    async def test_remove_requires_existing_series_episode(self) -> None:
        missing = self._video("missing.mp4", b"missing")
        async with self.factory() as session:
            with self.assertRaises(Exception) as append_missing:
                await append_episode(999999, NewEpisode(path=str(missing), season=1, episode=1), session)
        self.assertEqual(getattr(append_missing.exception, "status_code", None), 404)

        async with self.factory() as session:
            with self.assertRaises(Exception) as remove_missing:
                await remove_episode(999999, 1, session)
        self.assertEqual(getattr(remove_missing.exception, "status_code", None), 404)

        async with self.factory() as session:
            repo = ResourceRepository(session)
            movie = await repo.create(
                Resource(type=ResourceType.VIDEO, title="单片", status=ResourceStatus.ACTIVE)
            )
            await session.commit()
        async with self.factory() as session:
            with self.assertRaises(Exception) as remove_movie:
                await remove_episode(int(movie.id), 1, session)
        self.assertEqual(getattr(remove_movie.exception, "status_code", None), 404)

        owner_rid = await self._series()
        intruder_rid = await self._series()
        source = self._video("foreign/e1.mp4", b"foreign")
        async with self.factory() as session:
            await append_episode(owner_rid, NewEpisode(path=str(source), season=1, episode=1), session)
        foreign = await self._episode(owner_rid, 1, 1)
        async with self.factory() as session:
            with self.assertRaises(Exception) as wrong_resource:
                await remove_episode(intruder_rid, int(foreign["eid"]), session)
        self.assertEqual(getattr(wrong_resource.exception, "status_code", None), 404)
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM episodes e JOIN seasons s ON s.id=e.season_id "
                "WHERE s.resource_id=:rid",
                {"rid": owner_rid},
            ),
            1,
        )
        self.assertTrue(Path(str(foreign["video_path"])).is_file())

    async def test_update_episode_moves_season_episode_and_creates_season(self) -> None:
        rid = await self._series()
        for number, payload in ((1, b"move-one"), (2, b"move-two")):
            source = self._video(f"move/e{number}.mp4", payload)
            async with self.factory() as session:
                await append_episode(
                    rid, NewEpisode(path=str(source), season=1, episode=number), session
                )
        first = await self._episode(rid, 1, 1)

        # 只给 season：目标季不存在时建季，集号沿用
        result = await self._apply_update(rid, int(first["eid"]), season=2)
        self.assertEqual((result["season"], result["episode"]), (2, 1))
        self.assertEqual((await self._episode(rid, 2, 1))["file_id"], first["file_id"], "改集号不应换文件")
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM seasons WHERE resource_id=:rid AND season_number=2 AND sort_index=2",
                {"rid": rid},
            ),
            1,
            "新季应写入 sort_index",
        )

        # 只给 episode：同季内改集号并同步 sort_index
        await self._apply_update(rid, int(first["eid"]), episode=5)
        self.assertEqual((await self._episode(rid, 2, 5))["file_id"], first["file_id"])
        self.assertEqual(
            await self._count(
                "SELECT sort_index FROM episodes WHERE id=:eid", {"eid": int(first["eid"])}
            ),
            5,
        )

    async def test_update_episode_rejects_conflict_and_foreign_episode(self) -> None:
        rid = await self._series()
        for season, episode in ((1, 1), (1, 2), (2, 2)):
            source = self._video(f"conflict/s{season}e{episode}.mp4", f"{season}{episode}".encode())
            async with self.factory() as session:
                await append_episode(
                    rid, NewEpisode(path=str(source), season=season, episode=episode), session
                )
        first = await self._episode(rid, 1, 1)
        eid = int(first["eid"])

        await self._expect_status(self._apply_update(rid, eid, episode=2), 409)  # 同季冲突
        await self._expect_status(self._apply_update(rid, eid, season=2, episode=2), 409)  # 跨季冲突
        self.assertEqual((await self._episode(rid, 1, 1))["file_id"], first["file_id"], "冲突后应保持原集")
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM episodes e JOIN seasons s ON s.id=e.season_id "
                "WHERE s.resource_id=:rid",
                {"rid": rid},
            ),
            3,
        )
        await self._expect_status(self._apply_update(rid, eid), 400)  # 两个字段都没给
        await self._expect_status(self._apply_update(await self._series(), eid, season=3), 404)
        await self._expect_status(self._apply_update(rid, 999999, season=3), 404)

    async def test_update_subtitle_group(self) -> None:
        rid = await self._series()
        async with self.factory() as session:
            created = await append_episode(
                rid, NewEpisode(path=str(self._video("g.mp4", b"group")), season=1, episode=1), session
            )
        eid = created["id"]
        result = await self._apply_update(rid, eid, subtitle_group="LoliHouse")
        self.assertEqual(result["subtitleGroup"], "LoliHouse")
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM episodes WHERE id=:eid AND subtitle_group=:grp",
                {"eid": eid, "grp": "LoliHouse"},
            ),
            1,
        )
        cleared = await self._apply_update(rid, eid, subtitle_group="")
        self.assertEqual(cleared["subtitleGroup"], "")
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM episodes WHERE id=:eid AND subtitle_group=''",
                {"eid": eid},
            ),
            1,
        )

    async def test_rename_files_previews_and_renames(self) -> None:
        rid = await self._series()
        async with self.factory() as session:
            first = await append_episode(
                rid, NewEpisode(path=str(self._video("old1.mp4", b"rename-one")), season=1, episode=1), session
            )
            second = await append_episode(
                rid, NewEpisode(path=str(self._video("old2.mp4", b"rename-two")), season=1, episode=2), session
            )
        async with self.factory() as session:
            preview = await rename_episode_files(rid, RenameFiles(season=1, dry_run=True), session)
        self.assertEqual(preview["renamed"], 0)
        self.assertTrue(all(item["changed"] for item in preview["items"]))
        self.assertTrue(all("作品 S01E01" in item["to"] or "作品 S01E02" in item["to"] for item in preview["items"]))
        self.assertTrue(Path(preview["items"][0]["from"]).is_file())

        async with self.factory() as session:
            result = await rename_episode_files(rid, RenameFiles(season=1), session)
        self.assertEqual(result["renamed"], 2)
        names = sorted(Path(item["to"]).name for item in result["items"])
        self.assertEqual(names, ["作品 S01E01.mp4", "作品 S01E02.mp4"])
        for item in result["items"]:
            self.assertFalse(Path(item["from"]).exists())
            self.assertTrue(Path(item["to"]).is_file())
        self.assertTrue(first["id"] < second["id"])

    async def test_append_and_remove_extra(self) -> None:
        rid = await self._series()
        async with self.factory() as session:
            await append_episode(
                rid, NewEpisode(path=str(self._video("ep.mp4", b"episode")), season=1, episode=1), session
            )
        source = self._video("extra.mkv", b"extra-bytes")
        async with self.factory() as session:
            created = await append_extra(rid, NewExtra(path=str(source), title="特典 1"), session)
        self.assertGreater(created["id"], 0)
        async with self.factory() as session:
            row = (
                await session.execute(
                    text(
                        """SELECT e.title, e.sort_index, f.role, f.path FROM extras e
                        JOIN files f ON f.id=e.file_id WHERE e.id=:eid"""
                    ),
                    {"eid": created["id"]},
                )
            ).first()
        self.assertEqual(row[0], "特典 1")
        self.assertEqual(row[2], "extra")
        self.assertTrue(Path(row[3]).is_file())
        async with self.factory() as session:
            await remove_extra(rid, created["id"], session)
        async with self.factory() as session:
            remaining = await session.scalar(text("SELECT COUNT(*) FROM extras WHERE resource_id=:rid"), {"rid": rid})
        self.assertEqual(remaining, 0)
        self.assertFalse(Path(row[3]).exists())

    async def test_update_extra_title_and_sort(self) -> None:
        rid = await self._series()
        source = self._video("extra-edit.mkv", b"extra-edit")
        async with self.factory() as session:
            created = await append_extra(rid, NewExtra(path=str(source), title="旧标题"), session)
        async with self.factory() as session:
            updated = await update_extra(
                rid, created["id"], ExtraUpdate(title="新标题", sort_index=7), session
            )
        self.assertEqual(updated["title"], "新标题")
        self.assertEqual(updated["sortIndex"], 7)
        async with self.factory() as session:
            file_id = await session.scalar(
                text("SELECT file_id FROM extras WHERE id=:id"), {"id": created["id"]}
            )
            covered = await update_extra(
                rid, created["id"], ExtraUpdate(cover_file_id=file_id), session
            )
        self.assertEqual(covered["coverFileId"], file_id)
        async with self.factory() as session:
            with self.assertRaises(Exception) as missing:
                await update_extra(rid, 999999, ExtraUpdate(title="x"), session)
        self.assertEqual(getattr(missing.exception, "status_code", None), 404)

