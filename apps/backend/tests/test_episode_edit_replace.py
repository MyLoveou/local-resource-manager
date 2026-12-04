"""替换剧集文件：迁移字幕与播放进度、保留封面、校验整库 sha256 唯一。"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text

from app.library.api.episode_edit import NewEpisode, append_episode
from tests.episode_edit_support import EpisodeEditTestBase


class EpisodeReplaceTests(EpisodeEditTestBase):
    async def test_replace_migrates_subtitles_progress_and_keeps_cover(self) -> None:
        rid = await self._series()
        async with self.factory() as session:
            await append_episode(
                rid,
                NewEpisode(path=str(self._video("replace/original.mp4", b"v")), season=1, episode=1),
                session,
            )
        episode = await self._episode(rid, 1, 1)
        old_video = Path(str(episode["video_path"]))
        cover, subtitle = await self._add_episode_assets(rid, episode)
        covered = await self._episode(rid, 1, 1)
        self.assertIsNotNone(covered["cover_file_id"])
        # 另挂一条指向旧视频行的字幕关联，替换后应改指新文件（正常数据字幕挂字幕文件）。
        async with self.factory() as session:
            await session.execute(
                text(
                    "INSERT INTO subtitle_tracks (resource_id, file_id, episode_id, language) "
                    "VALUES (:rid, :fid, :eid, 'zh')"
                ),
                {"rid": rid, "fid": episode["file_id"], "eid": episode["eid"]},
            )
            await session.commit()

        # 新文件与旧文件内容相同，顺带覆盖 files.sha256 唯一约束让位的路径。
        source = self._video("replace/new.mkv", b"v")
        result = await self._apply_replace(rid, int(episode["eid"]), source)
        new_id = int(result["id"])
        new_path = Path(str(result["path"]))
        self.assertNotEqual(new_id, int(episode["file_id"]))
        self.assertEqual(new_path.parent, old_video.parent, "新文件应在旧文件同目录")
        self.assertTrue(new_path.name.startswith("S01E01-"))
        self.assertEqual(new_path.read_bytes(), b"v")
        self.assertFalse(old_video.exists(), "旧库内文件应删除")
        self.assertTrue(source.is_file(), "外部源文件应保留")
        self.assertEqual(
            await self._count(
                "SELECT COUNT(*) FROM files WHERE id=:fid", {"fid": int(episode["file_id"])}
            ),
            0,
        )
        async with self.factory() as session:
            role = await session.scalar(
                text("SELECT role FROM files WHERE id=:fid"), {"fid": new_id}
            )
        self.assertEqual(role, "primary", "新文件行应保留原角色")

        replaced = await self._episode(rid, 1, 1)
        self.assertEqual(replaced["file_id"], new_id)
        self.assertEqual(replaced["cover_file_id"], covered["cover_file_id"], "集封面应保留")
        self.assertTrue(cover.is_file() and subtitle.is_file())
        async with self.factory() as session:
            progress = (
                await session.execute(
                    text("SELECT file_id, position FROM playback_progress WHERE resource_id=:rid"),
                    {"rid": rid},
                )
            ).all()
            tracks = (
                await session.execute(
                    text("SELECT file_id FROM subtitle_tracks WHERE episode_id=:eid"),
                    {"eid": int(episode["eid"])},
                )
            ).all()
        self.assertEqual([(int(row[0]), row[1]) for row in progress], [(new_id, 12.5)])
        track_files = {int(row[0]) for row in tracks}
        self.assertEqual(len(track_files), 2, "集字幕与视频行关联都应在")
        self.assertIn(new_id, track_files)
        self.assertNotIn(int(episode["file_id"]), track_files, "旧视频行的字幕关联应迁移")

    async def test_replace_rejects_duplicate_sha_and_invalid_source(self) -> None:
        rid = await self._series()
        for number, payload in ((1, b"dup-one"), (2, b"dup-two")):
            async with self.factory() as session:
                await append_episode(
                    rid,
                    NewEpisode(
                        path=str(self._video(f"dupfile/e{number}.mp4", payload)),
                        season=1,
                        episode=number,
                    ),
                    session,
                )
        first = await self._episode(rid, 1, 1)
        eid = int(first["eid"])
        old_video = Path(str(first["video_path"]))
        before = (
            await self._count("SELECT COUNT(*) FROM files WHERE resource_id=:rid", {"rid": rid}),
            self._tree(),
        )

        duplicate = self._video("dupfile/other.mp4", b"dup-two")
        await self._expect_status(self._apply_replace(rid, eid, duplicate), 409)  # 与另一集内容相同
        second = await self._episode(rid, 1, 2)
        await self._expect_status(
            self._apply_replace(rid, eid, Path(str(second["video_path"]))), 409
        )

        after = (
            await self._count("SELECT COUNT(*) FROM files WHERE resource_id=:rid", {"rid": rid}),
            self._tree(),
        )
        self.assertEqual(after, before, "失败不应改动文件行与磁盘")
        self.assertEqual(list(self.store.glob(".replace-*")), [], "临时文件应清理")
        self.assertTrue(old_video.is_file() and duplicate.is_file())

        await self._expect_status(
            self._apply_replace(rid, eid, self._video("dupfile/readme.txt", b"x")), 400
        )
        await self._expect_status(self._apply_replace(rid, eid, self.root / "nope.mp4"), 400)
        okay = self._video("dupfile/ok.mp4", b"ok-video")
        await self._expect_status(self._apply_replace(rid, 999999, okay), 404)
        await self._expect_status(self._apply_replace(await self._series(), eid, okay), 404)
