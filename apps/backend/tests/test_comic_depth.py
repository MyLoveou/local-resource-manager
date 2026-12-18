"""漫画阅读深度：自动拆章、页级笔记 PATCH、卷封面与导入页名。"""

from __future__ import annotations

import io
import shutil
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api.comics import (
    ComicBookmarkIn,
    ComicChapterIn,
    create_comic_chapter,
    list_comic_bookmarks,
    read_comic,
    upsert_comic_bookmark,
)
from app.library.api.comics_depth import (
    ComicAutoSplitIn,
    ComicBookmarkPatchIn,
    ComicVolumeCoverIn,
    auto_split_comic_chapters,
    delete_comic_volume_cover,
    patch_comic_bookmark,
    put_comic_volume_cover,
)
from app.library.application.import_service import ImportService
from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.migrations import migrate
from app.shared.fs.file_ops import FileOps
from PIL import Image


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), (255, 0, 0)).save(buffer, "PNG")
    return buffer.getvalue()


class _ComicTestBase(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        db = self.root / "t.db"
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        migrate(conn)
        conn.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{db.as_posix()}")
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        self.store = self.root / "library"

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        self._tmp.cleanup()

    async def _comic(
        self, pages: int = 3, extra: dict | None = None, title: str = "测试漫画"
    ) -> int:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            resource = await repo.create(
                Resource(
                    type=ResourceType.COMIC,
                    title=title,
                    status=ResourceStatus.ACTIVE,
                    extra=extra or {},
                )
            )
            rid = int(resource.id)
            for index in range(pages):
                path = self.root / f"p{rid}_{index}.jpg"
                path.write_bytes(b"jpg")
                await repo.add_file(
                    rid,
                    path=str(path),
                    sha256=None,
                    size=path.stat().st_size,
                    format_="jpg",
                    role="primary" if index == 0 else "page",
                    commit=False,
                )
            await session.commit()
            return rid

    async def _set_sources(self, rid: int, names: list[str]) -> None:
        async with self.factory() as session:
            for index, name in enumerate(names):
                await session.execute(
                    text(
                        "INSERT INTO comic_page_sources (resource_id, page_index, name) "
                        "VALUES (:rid, :index, :name)"
                    ),
                    {"rid": rid, "index": index, "name": name},
                )
            await session.commit()


class ComicAutoSplitApiTests(_ComicTestBase):
    async def test_detects_creates_and_is_idempotent(self) -> None:
        rid = await self._comic(pages=5)
        await self._set_sources(
            rid,
            [
                "第1话/001.jpg",
                "第1话/002.jpg",
                "第2话/001.jpg",
                "第2话/002.jpg",
                "第2话/003.jpg",
            ],
        )
        async with self.factory() as session:
            first = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual(first.mode, "chapters")
            self.assertIsNone(first.reason)
            self.assertEqual((first.detected, first.created, first.skipped), (2, 2, 0))
            self.assertEqual(
                [(c.title, c.start_page, c.end_page, c.volume) for c in first.chapters],
                [("第1话", 0, 1, None), ("第2话", 2, 4, None)],
            )
            second = await auto_split_comic_chapters(rid, ComicAutoSplitIn(), session)
            self.assertEqual(second.mode, "chapters")
            self.assertEqual((second.detected, second.created, second.skipped), (2, 0, 2))
            self.assertEqual(
                [c.id for c in second.chapters], [c.id for c in first.chapters]
            )

    async def test_does_not_overwrite_manual_chapters_and_skips_overlap(self) -> None:
        rid = await self._comic(pages=4)
        await self._set_sources(
            rid,
            [
                "第1卷/第1话/001.jpg",
                "第1卷/第1话/002.jpg",
                "第1卷/第2话/001.jpg",
                "第1卷/第2话/002.jpg",
            ],
        )
        async with self.factory() as session:
            manual = await create_comic_chapter(
                rid,
                ComicChapterIn(title="手动序章", start_page=0, end_page=0, volume=1),
                session,
            )
            result = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual(result.mode, "chapters")
            self.assertEqual((result.detected, result.created, result.skipped), (2, 1, 1))
            manual_after = next(c for c in result.chapters if c.id == manual.id)
            self.assertEqual(
                (manual_after.title, manual_after.start_page, manual_after.end_page),
                ("手动序章", 0, 0),
            )
            auto = [c for c in result.chapters if c.id != manual.id]
            self.assertEqual(
                [(c.title, c.start_page, c.end_page, c.volume) for c in auto],
                [("第2话", 2, 3, 1)],
            )
            ordered = sorted(result.chapters, key=lambda c: c.start_page)
            for left, right in zip(ordered, ordered[1:]):
                self.assertLess(left.end_page, right.start_page)
            self.assertEqual(
                [(c.volume, c.page, c.explicit) for c in result.volume_covers],
                [(1, 0, False)],
            )

    async def test_without_page_names_then_chunk_fallback_is_idempotent(self) -> None:
        rid = await self._comic(pages=5)
        async with self.factory() as session:
            none = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual(none.mode, "none")
            self.assertEqual(none.reason, "no_source_names")
            self.assertEqual((none.detected, none.created, none.skipped), (0, 0, 0))
            self.assertEqual(none.chapters, [])

            fallback = await auto_split_comic_chapters(
                rid, ComicAutoSplitIn(chunk_size=2), session
            )
            self.assertEqual(fallback.mode, "fallback")
            self.assertIsNone(fallback.reason)
            self.assertEqual((fallback.detected, fallback.created, fallback.skipped), (3, 3, 0))
            self.assertEqual(
                [(c.title, c.start_page, c.end_page) for c in fallback.chapters],
                [("第 1 话", 0, 1), ("第 2 话", 2, 3), ("第 3 话", 4, 4)],
            )
            again = await auto_split_comic_chapters(
                rid, ComicAutoSplitIn(chunk_size=2), session
            )
            self.assertEqual((again.created, again.skipped), (0, 3))

    async def test_reports_no_markers_and_order_conflict(self) -> None:
        plain = await self._comic(pages=3, title="无标记")
        await self._set_sources(plain, ["001.jpg", "002.jpg", "003.jpg"])
        conflict = await self._comic(pages=3, title="页序冲突")
        await self._set_sources(
            conflict,
            ["第1话/001.jpg", "第2话/001.jpg", "第1话/002.jpg"],
        )
        async with self.factory() as session:
            no_markers = await auto_split_comic_chapters(plain, None, session)
            self.assertEqual((no_markers.mode, no_markers.reason), ("none", "no_markers"))
            self.assertEqual(no_markers.chapters, [])
            chunked = await auto_split_comic_chapters(
                plain, ComicAutoSplitIn(chunk_size=2), session
            )
            self.assertEqual(chunked.mode, "fallback")
            self.assertEqual(chunked.created, 2)
            conflicted = await auto_split_comic_chapters(conflict, None, session)
            self.assertEqual(
                (conflicted.mode, conflicted.reason), ("none", "order_conflict")
            )
            self.assertEqual(conflicted.created, 0)
            self.assertEqual(conflicted.chapters, [])

    async def test_legacy_directory_sources_are_recovered_and_cached(self) -> None:
        source = self.root / "legacy"
        (source / "第1话").mkdir(parents=True)
        (source / "第2话").mkdir(parents=True)
        (source / "第1话" / "001.jpg").write_bytes(b"jpg")
        (source / "第1话" / "002.jpg").write_bytes(b"jpg")
        (source / "第2话" / "001.jpg").write_bytes(b"jpg")
        rid = await self._comic(pages=3, extra={"importSourcePath": str(source)})
        async with self.factory() as session:
            first = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual(first.mode, "chapters")
            self.assertEqual(
                [(c.title, c.start_page, c.end_page) for c in first.chapters],
                [("第1话", 0, 1), ("第2话", 2, 2)],
            )
            rows = (
                await session.execute(
                    text(
                        "SELECT name FROM comic_page_sources "
                        "WHERE resource_id = :rid ORDER BY page_index"
                    ),
                    {"rid": rid},
                )
            ).all()
            self.assertEqual(
                [row.name for row in rows],
                ["第1话/001.jpg", "第1话/002.jpg", "第2话/001.jpg"],
            )
        shutil.rmtree(source)
        async with self.factory() as session:
            second = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual((second.created, second.skipped), (0, 2))

    async def test_legacy_archive_sources_are_recovered(self) -> None:
        archive = self.root / "legacy.cbz"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("第2话/001.jpg", b"jpg")
            bundle.writestr("第1话/002.jpg", b"jpg")
            bundle.writestr("第1话/001.jpg", b"jpg")
        rid = await self._comic(pages=3, extra={"importSourcePath": str(archive)})
        async with self.factory() as session:
            result = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual(result.mode, "chapters")
            self.assertEqual(
                [(c.title, c.start_page, c.end_page) for c in result.chapters],
                [("第1话", 0, 1), ("第2话", 2, 2)],
            )


class ComicBookmarkNoteApiTests(_ComicTestBase):
    async def test_post_without_note_keeps_existing_note(self) -> None:
        rid = await self._comic(pages=2)
        async with self.factory() as session:
            created = await upsert_comic_bookmark(
                rid, ComicBookmarkIn(page=0, note="  初版  "), session
            )
            self.assertEqual(created.note, "初版")
            kept = await upsert_comic_bookmark(rid, ComicBookmarkIn(page=0), session)
            self.assertEqual(kept.id, created.id)
            self.assertEqual(kept.note, "初版")
            cleared = await upsert_comic_bookmark(
                rid, ComicBookmarkIn(page=0, note=None), session
            )
            self.assertEqual(cleared.id, created.id)
            self.assertIsNone(cleared.note)
            listed = await list_comic_bookmarks(rid, session)
            self.assertEqual(len(listed), 1)

    async def test_patch_updates_and_clears_note_without_duplicates(self) -> None:
        rid = await self._comic(pages=2)
        async with self.factory() as session:
            created = await upsert_comic_bookmark(rid, ComicBookmarkIn(page=1), session)
            patched = await patch_comic_bookmark(
                rid, created.id, ComicBookmarkPatchIn(note="  新笔记  "), session
            )
            self.assertEqual((patched.id, patched.page, patched.note), (created.id, 1, "新笔记"))
            cleared = await patch_comic_bookmark(
                rid, created.id, ComicBookmarkPatchIn(note=None), session
            )
            self.assertIsNone(cleared.note)
            book = await read_comic(rid, session)
            self.assertEqual([(b.id, b.page, b.note) for b in book.bookmarks], [(created.id, 1, None)])
            other = await self._comic(pages=2, title="其它漫画")
            with self.assertRaises(Exception) as missing:
                await patch_comic_bookmark(
                    other, created.id, ComicBookmarkPatchIn(note="x"), session
                )
            self.assertEqual(getattr(missing.exception, "status_code", None), 404)


class ComicVolumeCoverApiTests(_ComicTestBase):
    async def _two_volumes(self) -> int:
        rid = await self._comic(pages=4)
        async with self.factory() as session:
            await create_comic_chapter(
                rid, ComicChapterIn(title="第1话", start_page=0, end_page=1, volume=1), session
            )
            await create_comic_chapter(
                rid, ComicChapterIn(title="第2话", start_page=2, end_page=3, volume=2), session
            )
        return rid

    async def test_default_cover_is_first_page_of_the_first_chapter(self) -> None:
        rid = await self._two_volumes()
        async with self.factory() as session:
            book = await read_comic(rid, session)
            self.assertEqual(
                [(c.volume, c.page, c.explicit) for c in book.volume_covers],
                [(1, 0, False), (2, 2, False)],
            )
            self.assertEqual(
                [c.file_id for c in book.volume_covers],
                [book.pages[0].file_id, book.pages[2].file_id],
            )

    async def test_explicit_cover_only_changes_that_volume_and_can_be_cleared(self) -> None:
        rid = await self._two_volumes()
        async with self.factory() as session:
            before = await read_comic(rid, session)
            resource_before = (
                await session.execute(
                    text("SELECT cover_path FROM resources WHERE id = :rid"), {"rid": rid}
                )
            ).first()
            saved = await put_comic_volume_cover(
                rid, 1, ComicVolumeCoverIn(page=3), session
            )
            self.assertEqual((saved.volume, saved.page, saved.explicit), (1, 3, True))
            self.assertEqual(saved.file_id, before.pages[3].file_id)
            await put_comic_volume_cover(rid, 1, ComicVolumeCoverIn(page=1), session)
            book = await read_comic(rid, session)
            self.assertEqual(
                [(c.volume, c.page, c.explicit) for c in book.volume_covers],
                [(1, 1, True), (2, 2, False)],
            )
            count = (
                await session.execute(
                    text(
                        "SELECT COUNT(*) FROM comic_volume_covers WHERE resource_id = :rid"
                    ),
                    {"rid": rid},
                )
            ).scalar()
            self.assertEqual(count, 1)
            resource_after = (
                await session.execute(
                    text("SELECT cover_path FROM resources WHERE id = :rid"), {"rid": rid}
                )
            ).first()
            self.assertEqual(resource_after.cover_path, resource_before.cover_path)

            await delete_comic_volume_cover(rid, 1, session)
            cleared = await read_comic(rid, session)
            self.assertEqual(
                [(c.volume, c.page, c.explicit) for c in cleared.volume_covers],
                [(1, 0, False), (2, 2, False)],
            )
            await delete_comic_volume_cover(rid, 1, session)

    async def test_rejects_unknown_volume_and_out_of_range_page(self) -> None:
        rid = await self._two_volumes()
        async with self.factory() as session:
            with self.assertRaises(Exception) as unknown:
                await put_comic_volume_cover(rid, 3, ComicVolumeCoverIn(page=0), session)
            self.assertEqual(getattr(unknown.exception, "status_code", None), 422)
            with self.assertRaises(Exception) as out_of_range:
                await put_comic_volume_cover(rid, 1, ComicVolumeCoverIn(page=9), session)
            self.assertEqual(getattr(out_of_range.exception, "status_code", None), 422)
            with self.assertRaises(Exception) as bad_volume:
                await put_comic_volume_cover(rid, 0, ComicVolumeCoverIn(page=0), session)
            self.assertEqual(getattr(bad_volume.exception, "status_code", None), 422)


class ComicImportPageSourcesTests(_ComicTestBase):
    async def _run_import(self, path: Path) -> ImportJobState:
        async with self.factory() as session:
            repo = ResourceRepository(session)
            job = ImportJobState(id="comic-depth")
            await ImportService(repo, store_root=self.store, file_ops=FileOps()).run(
                job, ResourceType.COMIC, "directory", [str(path)]
            )
            return job

    async def _sources(self) -> tuple[int, list[str]]:
        async with self.factory() as session:
            rid = (
                await session.execute(
                    text(
                        "SELECT id FROM resources WHERE type = 'comic' "
                        "ORDER BY id DESC LIMIT 1"
                    )
                )
            ).scalar()
            rows = (
                await session.execute(
                    text(
                        "SELECT name FROM comic_page_sources "
                        "WHERE resource_id = :rid ORDER BY page_index"
                    ),
                    {"rid": rid},
                )
            ).all()
            return int(rid), [row.name for row in rows]

    async def test_directory_import_keeps_chapter_major_order_and_names(self) -> None:
        comic = self.root / "dir-comic"
        for chapter in ("第1话", "第2话"):
            (comic / chapter).mkdir(parents=True)
            (comic / chapter / "001.png").write_bytes(_png())
        (comic / "第1话" / "002.png").write_bytes(_png())
        job = await self._run_import(comic)
        self.assertEqual(job.imported, 1)
        rid, names = await self._sources()
        self.assertEqual(
            names,
            ["第1话/001.png", "第1话/002.png", "第2话/001.png"],
        )
        async with self.factory() as session:
            result = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual(
                [(c.title, c.start_page, c.end_page) for c in result.chapters],
                [("第1话", 0, 1), ("第2话", 2, 2)],
            )

    async def test_archive_import_keeps_original_member_names(self) -> None:
        archive = self.root / "chapters.cbz"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("第2话/001.png", _png())
            bundle.writestr("第1话/002.png", _png())
            bundle.writestr("第1话/001.png", _png())
        job = await self._run_import(archive)
        self.assertEqual(job.imported, 1)
        rid, names = await self._sources()
        self.assertEqual(
            names,
            ["第1话/001.png", "第1话/002.png", "第2话/001.png"],
        )
        async with self.factory() as session:
            result = await auto_split_comic_chapters(rid, None, session)
            self.assertEqual(
                [(c.title, c.start_page, c.end_page) for c in result.chapters],
                [("第1话", 0, 1), ("第2话", 2, 2)],
            )


if __name__ == "__main__":
    unittest.main()
