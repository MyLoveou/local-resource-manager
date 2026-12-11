"""漫画压缩包解页：CBZ/ZIP、CBT/TAR、CB7/7Z、CBR/RAR。"""

from __future__ import annotations

import shutil
import tarfile
import tempfile
import zipfile
from collections.abc import Iterable
from pathlib import Path
from typing import BinaryIO

from app.library.application.ingest.placement import natural_key, skip_entry
from app.library.domain.type_profile import COMIC_ARCHIVE_EXTENSIONS, IMAGE_EXTENSIONS

_MAX_PAGE_BYTES = 64 * 1024 * 1024


def is_comic_archive(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in COMIC_ARCHIVE_EXTENSIONS


def _is_page(name: str) -> bool:
    if name.endswith("/") or name.startswith("__MACOSX/"):
        return False
    base = Path(name).name
    return bool(base) and not skip_entry(base) and Path(base).suffix.lower() in IMAGE_EXTENSIONS


def _page_names(names: Iterable[str]) -> list[str]:
    return sorted((name for name in names if _is_page(name)), key=lambda name: natural_key(Path(name)))


def _write_page(dest: Path, index: int, name: str, data: bytes) -> Path:
    if len(data) > _MAX_PAGE_BYTES:
        raise OSError(f"漫画页过大：{name}")
    target = dest / f"{index + 1:03d}{Path(name).suffix.lower()}"
    target.write_bytes(data)
    return target


def _read_zip(archive: Path, dest: Path) -> list[Path]:
    pages: list[Path] = []
    try:
        with zipfile.ZipFile(archive) as bundle:
            for name in _page_names(bundle.namelist()):
                pages.append(_write_page(dest, len(pages), name, bundle.read(name)))
    except (OSError, zipfile.BadZipFile, RuntimeError, KeyError) as exc:
        raise OSError(f"无法读取漫画压缩包 {archive.name}: {exc}") from exc
    return pages


def _read_tar(archive: Path, dest: Path) -> list[Path]:
    pages: list[Path] = []
    try:
        with tarfile.open(archive, mode="r:*") as bundle:
            for name in _page_names(member.name for member in bundle.getmembers() if member.isfile()):
                member = bundle.getmember(name)
                stream: BinaryIO | None = bundle.extractfile(member)
                if stream is None:
                    continue
                with stream:
                    pages.append(_write_page(dest, len(pages), name, stream.read()))
    except (OSError, tarfile.TarError) as exc:
        raise OSError(f"无法读取漫画压缩包 {archive.name}: {exc}") from exc
    return pages


def _read_7z(archive: Path, dest: Path) -> list[Path]:
    try:
        import py7zr
    except ImportError as exc:
        raise OSError("读取 CB7/7Z 需要安装 py7zr") from exc
    pages: list[Path] = []
    try:
        with tempfile.TemporaryDirectory(prefix="sm-7z-") as tmp:
            with py7zr.SevenZipFile(archive, mode="r") as bundle:
                names = _page_names(bundle.getnames())
                safe = [
                    name
                    for name in names
                    if not Path(name).is_absolute() and ".." not in Path(name).parts
                ]
                bundle.extract(path=tmp, targets=safe)
            for name in safe:
                payload = Path(tmp) / name
                if not payload.is_file():
                    continue
                pages.append(_write_page(dest, len(pages), name, payload.read_bytes()))
    except Exception as exc:  # noqa: BLE001 - 第三方库异常类型不稳定
        raise OSError(f"无法读取漫画压缩包 {archive.name}: {exc}") from exc
    return pages


def _read_rar(archive: Path, dest: Path) -> list[Path]:
    try:
        import rarfile
    except ImportError as exc:
        raise OSError("读取 CBR/RAR 需要安装 rarfile") from exc
    pages: list[Path] = []
    try:
        with rarfile.RarFile(archive) as bundle:
            for name in _page_names(bundle.namelist()):
                with bundle.open(name) as stream:
                    pages.append(_write_page(dest, len(pages), name, stream.read()))
    except Exception as exc:  # noqa: BLE001 - rarfile 依赖外部 unrar
        raise OSError(f"无法读取漫画压缩包 {archive.name}（需要 UnRAR）: {exc}") from exc
    return pages


def extract_comic_archive(archive: Path, dest: Path) -> list[Path]:
    """把压缩包内图片按自然序展开为 page-001.ext，返回页路径。"""
    dest.mkdir(parents=True, exist_ok=True)
    suffix = archive.suffix.lower()
    if suffix in {".cbz", ".zip"}:
        pages = _read_zip(archive, dest)
    elif suffix in {".cbt", ".tar"}:
        pages = _read_tar(archive, dest)
    elif suffix in {".cb7", ".7z"}:
        pages = _read_7z(archive, dest)
    elif suffix in {".cbr", ".rar"}:
        pages = _read_rar(archive, dest)
    else:
        raise OSError(f"不支持的漫画压缩包：{archive.name}")
    if not pages:
        shutil.rmtree(dest, ignore_errors=True)
        raise OSError(f"漫画压缩包内没有图片：{archive.name}")
    return pages
