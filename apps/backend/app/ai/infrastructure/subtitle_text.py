"""Extract timed text from library-owned SRT, WebVTT and ASS subtitles."""

import html
import re
from pathlib import Path

FORMATS = {".srt", ".vtt", ".ass", ".ssa"}
MAX_BYTES = 8 * 1024 * 1024
_TIMING = re.compile(r"^([\d:]+[.,]\d+)\s*-->\s*([\d:]+[.,]\d+)")
_MARKUP = re.compile(r"<[^>]*>|\{[^}]*\}")


def _milliseconds(value: str) -> int:
    seconds, fraction = value.strip().replace(",", ".").split(".", 1)
    elapsed = 0
    for field in seconds.split(":"):
        elapsed = elapsed * 60 + int(field)
    return elapsed * 1000 + int((fraction + "000")[:3])


def _normalize(value: str) -> str:
    value = re.sub(r"\\[Nnh]", " ", value)
    return " ".join(html.unescape(_MARKUP.sub("", value)).split())[:600]


def _ass_lines(value: str):
    order = ["layer", "start", "end", "style", "name", "marginl", "marginr", "marginv", "effect", "text"]
    in_events = False
    for raw in value.splitlines():
        line = raw.strip()
        if line.startswith("["):
            in_events = line.casefold() == "[events]"
        if not in_events:
            continue
        name, _, fields = line.partition(":")
        if name.casefold() == "format":
            order = [part.strip().casefold() for part in fields.split(",")]
        if name.casefold() == "dialogue" and order and order[-1] == "text":
            item = dict(zip(order, fields.split(",", len(order) - 1)))
            yield item.get("start", ""), item.get("end", ""), item.get("text", "")


def _timed_lines(value: str):
    for block in re.split(r"\r?\n[ \t]*\r?\n", value):
        lines = block.strip().splitlines()
        if not lines or lines[0].startswith(("NOTE", "STYLE", "REGION")):
            continue
        for index, line in enumerate(lines):
            if match := _TIMING.match(line.strip()):
                yield match[1], match[2], " ".join(lines[index + 1:])
                break


def read_subtitle(path: Path) -> list[tuple[int, int, str]]:
    with path.open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("字幕文件超过索引大小限制")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        content = raw.decode("utf-16")
    else:
        try:
            content = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            content = raw.decode("gb18030")
    entries = _ass_lines(content) if path.suffix.lower() in {".ass", ".ssa"} else _timed_lines(content)
    result = []
    for raw_start, raw_end, value in entries:
        try:
            start, end = _milliseconds(raw_start), _milliseconds(raw_end)
        except ValueError:
            continue
        body = _normalize(value)
        if body and 0 <= start < end:
            result.append((start, end, body))
    return result
