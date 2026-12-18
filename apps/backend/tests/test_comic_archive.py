"""漫画压缩包解页：CBZ/ZIP、CBT/TAR、CB7/7Z。"""

from __future__ import annotations

import io
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from app.library.application.ingest.comic_archive import (
    extract_comic_archive,
    is_comic_archive,
    read_page_manifest,
)


def _png(color: tuple[int, int, int]) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color).save(buffer, "PNG")
    return buffer.getvalue()


class ComicArchiveTest(unittest.TestCase):
    def _assert_pages(self, pages: list[Path], count: int) -> None:
        self.assertEqual(len(pages), count)
        self.assertEqual([page.name for page in pages], [f"{index:03d}.png" for index in range(1, count + 1)])
        for page in pages:
            with Image.open(page) as image:
                self.assertEqual(image.size, (2, 2))

    def test_zip_and_cbz(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "book.cbz"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("folder/page-10.png", _png((255, 0, 0)))
                bundle.writestr("folder/page-2.png", _png((0, 255, 0)))
                bundle.writestr("__MACOSX/._junk.png", _png((0, 0, 255)))
                bundle.writestr("notes.txt", "ignore")
            pages = extract_comic_archive(archive, root / "out")
            self._assert_pages(pages, 2)
            self.assertEqual(
                read_page_manifest(root / "out"),
                ["folder/page-2.png", "folder/page-10.png"],
            )
            self.assertIs(is_comic_archive(archive), True)
            self.assertIs(is_comic_archive(root / "notes.txt"), False)

    def test_tar_and_cbt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "book.cbt"
            payloads = [("002.png", _png((0, 255, 0))), ("001.png", _png((255, 0, 0)))]
            with tarfile.open(archive, "w") as bundle:
                for name, data in payloads:
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    bundle.addfile(info, io.BytesIO(data))
            pages = extract_comic_archive(archive, root / "out")
            self._assert_pages(pages, 2)

    def test_7z_when_available(self) -> None:
        try:
            import py7zr
        except ImportError:
            self.skipTest("py7zr 未安装")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "book.cb7"
            with py7zr.SevenZipFile(archive, "w") as bundle:
                bundle.writestr(_png((255, 0, 0)), "001.png")
                bundle.writestr(_png((0, 255, 0)), "002.png")
            pages = extract_comic_archive(archive, root / "out")
            self._assert_pages(pages, 2)

    def test_empty_archive_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "empty.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("readme.txt", "nothing")
            with self.assertRaises(OSError):
                extract_comic_archive(archive, root / "out")
