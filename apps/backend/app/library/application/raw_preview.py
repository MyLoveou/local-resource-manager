"""Extract the embedded JPEG preview from camera RAW files."""

from __future__ import annotations

from pathlib import Path

from app.shared.log import logger

RAW_EXTENSIONS: frozenset[str] = frozenset(
    {".nef", ".cr2", ".cr3", ".arw", ".dng", ".raf", ".orf", ".rw2", ".pef", ".srw"}
)

_SOI = b"\xff\xd8\xff"
_EOI = b"\xff\xd9"
_MIN_PREVIEW_BYTES = 8 * 1024


def is_raw_extension(suffix: str) -> bool:
    return suffix.lower() in RAW_EXTENSIONS


def extract_embedded_jpeg(source: Path, dest: Path) -> Path | None:
    """Find the largest embedded JPEG and write it to dest.

    Most camera RAW containers embed a full-size JPEG preview. Chromium cannot
    decode the RAW itself, but it can decode that preview.
    """
    try:
        data = source.read_bytes()
    except OSError as exc:
        logger.warning("RAW 读取失败 %s: %s", source, exc)
        return None
    best: bytes | None = None
    cursor = 0
    while True:
        start = data.find(_SOI, cursor)
        if start < 0:
            break
        end = data.find(_EOI, start + len(_SOI))
        if end < 0:
            break
        candidate = data[start : end + len(_EOI)]
        if len(candidate) >= _MIN_PREVIEW_BYTES and (
            best is None or len(candidate) > len(best)
        ):
            best = candidate
        cursor = end + len(_EOI)
    if best is None:
        logger.warning("RAW 中没有可用的 JPEG 预览: %s", source)
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    try:
        tmp.write_bytes(best)
        tmp.replace(dest)
        return dest
    except OSError as exc:
        logger.warning("RAW 预览写入失败 %s: %s", dest, exc)
        tmp.unlink(missing_ok=True)
        return None
