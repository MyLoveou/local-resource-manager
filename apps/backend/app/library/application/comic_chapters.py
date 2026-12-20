"""漫画自动拆章：从原始页相对名识别章节范围（纯函数，无 IO）。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath

MAX_TITLE_LENGTH = 120


@dataclass(frozen=True)
class DetectedChapter:
    title: str
    start_page: int
    end_page: int
    volume: int | None = None


@dataclass(frozen=True)
class _Marker:
    kind: str  # 'chapter' | 'volume'
    family: str  # 'cn' | 'en' | 'num'
    number: int | None
    label: str


@dataclass(frozen=True)
class _Descriptor:
    key: tuple[object, ...]
    title: str
    volume: int | None


_CN_DIGITS = {
    '零': 0,
    '〇': 0,
    '一': 1,
    '二': 2,
    '两': 2,
    '三': 3,
    '四': 4,
    '五': 5,
    '六': 6,
    '七': 7,
    '八': 8,
    '九': 9,
}
_CN_MARKER = re.compile(
    r'第\s*(?P<num>\d+|[零〇一二两三四五六七八九十百]+)\s*(?P<kind>[话話章回卷巻])'
)
_EN_MARKER = re.compile(
    r'(?i)(?<![a-z])(?P<kind>chapter|chap|ch|episode|ep|volume|vol)'
    r'\.?\s*[-_#]?\s*(?P<num>\d+)'
)
_NUMERIC_DIR = re.compile(r'^\d{1,4}$')
_CN_VOLUME_KINDS = frozenset({'卷', '巻'})
_EN_VOLUME_KINDS = frozenset({'volume', 'vol'})


def _parse_number(raw: str) -> int | None:
    if raw.isdigit():
        return int(raw)
    total = 0
    current = 0
    for char in raw:
        if char in _CN_DIGITS:
            current = _CN_DIGITS[char]
        elif char == '十':
            total += (current or 1) * 10
            current = 0
        elif char == '百':
            total += (current or 1) * 100
            current = 0
        else:
            return None
    return total + current or None


def _explicit_marker(segment: str, *, filename: bool = False) -> _Marker | None:
    match = _CN_MARKER.search(segment)
    if match is not None:
        kind = 'volume' if match.group('kind') in _CN_VOLUME_KINDS else 'chapter'
        label = match.group(0).strip() if filename else segment.strip()
        return _Marker(kind, 'cn', _parse_number(match.group('num')), label)
    match = _EN_MARKER.search(segment)
    if match is not None:
        word = match.group('kind').lower()
        kind = 'volume' if word in _EN_VOLUME_KINDS else 'chapter'
        # 文件名里匹配会带上页码分隔，标题只保留标记本身。
        label = (
            f"{match.group('kind')} {match.group('num')}".strip()
            if filename
            else segment.strip()
        )
        return _Marker(kind, 'en', int(match.group('num')), label)
    return None


def _marker_key(marker: _Marker) -> tuple[object, ...]:
    number: object = marker.number if marker.number is not None else marker.label.lower()
    return (marker.family, number)


def _markers_for_page(name: str) -> tuple[_Marker | None, _Marker | None]:
    normalized = name.replace('\\', '/')
    parts = [part for part in normalized.split('/') if part not in ('', '.')]
    if not parts:
        return None, None
    directories, leaf = parts[:-1], parts[-1]
    chapter: _Marker | None = None
    volume: _Marker | None = None
    for segment in directories:
        marker = _explicit_marker(segment)
        if marker is None:
            continue
        if marker.kind == 'chapter':
            chapter = marker
        else:
            volume = marker
    leaf_marker = _explicit_marker(PurePosixPath(leaf).stem, filename=True)
    if leaf_marker is not None:
        if leaf_marker.kind == 'chapter':
            if chapter is None:
                chapter = leaf_marker
        elif volume is None:
            volume = leaf_marker
    if chapter is None:
        for segment in reversed(directories):
            if _NUMERIC_DIR.fullmatch(segment):
                number = int(segment)
                chapter = _Marker('chapter', 'num', number, f'第 {number} 话')
                break
    return chapter, volume


def _clean_title(title: str | None, index: int) -> str:
    text = ' '.join((title or '').split()).strip() or f'第 {index + 1} 话'
    return text[:MAX_TITLE_LENGTH]


def detect_chapters(names: list[str]) -> tuple[list[DetectedChapter], str | None]:
    """按页序解析原始页名。

    返回 ``(chapters, reason)``；成功时 reason 为 None，失败时 chapters 为空。
    reason: 'no_markers'（没有可识别标记）| 'order_conflict'（同章标记非连续复现）。
    """
    raw = [_markers_for_page(name) for name in names]
    volumes_with_chapters: set[tuple[object, ...]] = set()
    for chapter, volume in raw:
        if chapter is not None and volume is not None:
            volumes_with_chapters.add(_marker_key(volume))
    descriptors: list[_Descriptor | None] = []
    for chapter, volume in raw:
        if chapter is not None:
            volume_key = _marker_key(volume) if volume is not None else None
            descriptors.append(
                _Descriptor(
                    key=('chapter', volume_key, _marker_key(chapter)),
                    title=chapter.label,
                    volume=volume.number if volume is not None else None,
                )
            )
        elif volume is not None:
            volume_key = _marker_key(volume)
            # 该卷已有章节标记时，卷内无标记的页（如附录）归入前一章，不再单独成章。
            if volume_key in volumes_with_chapters:
                descriptors.append(None)
            else:
                descriptors.append(
                    _Descriptor(
                        key=('volume', volume_key),
                        title=volume.label,
                        volume=volume.number,
                    )
                )
        else:
            descriptors.append(None)

    starts: list[tuple[int, _Descriptor]] = []
    seen: set[tuple[object, ...]] = set()
    current_key: tuple[object, ...] | None = None
    for index, descriptor in enumerate(descriptors):
        if descriptor is None:
            continue
        if descriptor.key == current_key:
            continue
        if descriptor.key in seen:
            return [], 'order_conflict'
        seen.add(descriptor.key)
        starts.append((index, descriptor))
        current_key = descriptor.key
    if not starts:
        return [], 'no_markers'

    chapters: list[DetectedChapter] = []
    for position, (start, descriptor) in enumerate(starts):
        if position + 1 < len(starts):
            end = starts[position + 1][0] - 1
        else:
            end = len(descriptors) - 1
        chapters.append(
            DetectedChapter(
                title=_clean_title(descriptor.title, start),
                start_page=start,
                end_page=end,
                volume=descriptor.volume,
            )
        )
    return chapters, None


def chunk_chapters(total_pages: int, size: int) -> list[DetectedChapter]:
    """等分兜底：每 size 页一章，范围连续且不重叠。"""
    if total_pages <= 0 or size <= 0:
        return []
    chapters: list[DetectedChapter] = []
    for number, start in enumerate(range(0, total_pages, size), start=1):
        end = min(start + size, total_pages) - 1
        chapters.append(
            DetectedChapter(title=f'第 {number} 话', start_page=start, end_page=end)
        )
    return chapters
