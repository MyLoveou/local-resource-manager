"""Embedded JPEG preview extraction for RAW imports."""

from __future__ import annotations

from pathlib import Path

from app.library.application.previews import write_preview
from app.library.application.raw_preview import extract_embedded_jpeg, is_raw_extension


def _jpeg(size: int, marker: bytes = b"x") -> bytes:
    return b"\xff\xd8\xff" + marker * size + b"\xff\xd9"


def test_extract_embedded_jpeg_picks_the_largest_preview(tmp_path: Path) -> None:
    source = tmp_path / "sample.nef"
    small = _jpeg(16 * 1024, b"a")
    large = _jpeg(64 * 1024, b"b")
    source.write_bytes(b"header" + small + b"middle" + large + b"tail")
    dest = tmp_path / "preview.jpg"
    assert extract_embedded_jpeg(source, dest) == dest
    assert dest.read_bytes() == large


def test_extract_embedded_jpeg_returns_none_without_preview(tmp_path: Path) -> None:
    source = tmp_path / "empty.cr2"
    source.write_bytes(b"no image here")
    dest = tmp_path / "preview.jpg"
    assert extract_embedded_jpeg(source, dest) is None
    assert not dest.exists()


def test_write_preview_falls_back_to_embedded_jpeg(tmp_path: Path) -> None:
    source = tmp_path / "sample.dng"
    preview = _jpeg(12 * 1024, b"c")
    source.write_bytes(b"raw" + preview + b"raw")
    dest = tmp_path / "preview.jpg"
    assert write_preview(source, dest) == dest
    assert dest.read_bytes() == preview


def test_raw_extension_guard() -> None:
    assert is_raw_extension(".NEF")
    assert not is_raw_extension(".jpg")
