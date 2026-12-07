"""AV 番号与文件名解析：本地兜底，不依赖外部站点。

识别常见番号（ABC-123、FC2-PPV-1234567、HEYZO-1234、123456-789），
并从文件名提取发行日期与片商。抓不到时保留原文件名，绝不丢弃资源。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.library.domain.models import WorkCatalog

# 常见片商前缀；未知前缀仍会识别番号，只是不写片商。
_STUDIOS: dict[str, str] = {
    "SSIS": "S1",
    "SSNI": "S1",
    "S1": "S1",
    "IPX": "IdeaPocket",
    "IPZZ": "IdeaPocket",
    "MIDV": "MOODYZ",
    "MIDE": "MOODYZ",
    "MIAA": "MOODYZ",
    "STARS": "SOD",
    "START": "SOD",
    "SDNM": "SOD",
    "PRED": "PREMIUM",
    "PRST": "PREMIUM",
    "JUL": "Madonna",
    "JUQ": "Madonna",
    "JUC": "Madonna",
    "ABP": "Prestige",
    "ABW": "Prestige",
    "CHN": "Prestige",
    "MUKD": "Muku",
    "MUDR": "Muku",
    "HND": "Hon Naka",
    "HONB": "Hon Naka",
    "DASD": "Das",
    "DVAJ": "Alice Japan",
    "SNIS": "S1",
    "SONE": "S1",
    "MIRD": "MOODYZ",
    "VR": "VR",
    "FC2": "FC2",
    "HEYZO": "HEYZO",
}

_CODECS = {"H264", "H265", "HEVC", "X264", "X265", "AVC", "AAC", "AC3", "DTS"}

_FC2_PPV = re.compile(r"(?<![A-Za-z0-9])FC2[-_ ]?PPV[-_ ]?(\d{5,8})(?![0-9])", re.IGNORECASE)
_FC2 = re.compile(r"(?<![A-Za-z0-9])FC2[-_ ]?(\d{5,8})(?![0-9])", re.IGNORECASE)
_HEYZO = re.compile(r"(?<![A-Za-z0-9])HEYZO[-_ ]?(\d{3,5})(?![0-9])", re.IGNORECASE)
_SIX_DIGIT = re.compile(r"(?<![0-9])(\d{6})[-_](\d{3})(?![0-9])")
_STANDARD = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z]{2,6})[-_ ](\d{2,5})(?:[-_ ](\d{1,3}))?(?![A-Za-z0-9])"
)
_DATE_DASH = re.compile(r"(?<!\d)((?:19|20)\d{2})[-_.](\d{2})[-_.](\d{2})(?!\d)")
_DATE_COMPACT = re.compile(r"(?<!\d)((?:19|20)\d{2})(\d{2})(\d{2})(?!\d)")
_TECH_BRACKET = re.compile(r"[\[\(（【]([^\]\)）】]{0,48})[\]\)）】]")
_TECH_WORDS = re.compile(
    r"(?:\d{3,4}[pP]|[xXhH]\.?26[45]|HEVC|AVC|AAC|AC3|DTS|10bit|8bit|"
    r"WEB[-_ ]?DL|BluRay|BDRip|HDRip|HDTV|MP4|MKV|无码|破解|中文字幕|字幕)",
    re.IGNORECASE,
)
_JUNK = re.compile(r"[^0-9A-Za-z\u3040-\u30ff\u4e00-\u9fff]+")


@dataclass(frozen=True)
class AvMetadata:
    code: str
    title: str
    release_date: str | None = None
    studio: str | None = None


def _normalize_code(prefix: str, number: str, part: str | None = None) -> str:
    code = f"{prefix.upper()}-{number}"
    return f"{code}-{part}" if part else code


def extract_code(value: str) -> str | None:
    """从任意文件名/标题中提取规范化番号。"""
    text = str(value or "")
    match = _FC2_PPV.search(text)
    if match:
        return f"FC2-PPV-{match.group(1)}"
    match = _HEYZO.search(text)
    if match:
        return f"HEYZO-{match.group(1)}"
    match = _SIX_DIGIT.search(text)
    if match:
        return f"{match.group(1)}-{match.group(2)}"
    for match in _STANDARD.finditer(text):
        prefix = match.group(1).upper()
        if prefix in _CODECS:
            continue
        return _normalize_code(prefix, match.group(2), match.group(3))
    match = _FC2.search(text)
    if match:
        return f"FC2-{match.group(1)}"
    return None


def extract_release_date(value: str) -> str | None:
    text = str(value or "")
    for pattern in (_DATE_DASH, _DATE_COMPACT):
        match = pattern.search(text)
        if not match:
            continue
        year, month, day = (int(part) for part in match.groups())
        if 1 <= month <= 12 and 1 <= day <= 31:
            return f"{year:04d}-{month:02d}-{day:02d}"
    return None


def _clean_title(text: str, code: str | None, release_date: str | None) -> str:
    stem = Path(text).stem
    if code:
        stem = re.sub(re.escape(code), " ", stem, flags=re.IGNORECASE)
        bare = code.replace("-", "[-_ ]?")
        stem = re.sub(bare, " ", stem, flags=re.IGNORECASE)
    if release_date:
        stem = stem.replace(release_date, " ")
        stem = stem.replace(release_date.replace("-", ""), " ")
        stem = stem.replace(release_date.replace("-", "."), " ")
    # 只去掉技术标签括号，剧情标题里的括号保留。
    def _strip_bracket(match: re.Match[str]) -> str:
        return " " if _TECH_WORDS.search(match.group(1)) else match.group(0)

    stem = _TECH_BRACKET.sub(_strip_bracket, stem)
    stem = _JUNK.sub(" ", stem)
    title = re.sub(r"\s+", " ", stem).strip(" -_.")
    if len(title) < 2:
        return code or Path(text).stem
    return title[:160]


def parse_av_name(value: str) -> AvMetadata:
    """解析文件名或目录名；无番号也返回可读标题。"""
    raw = str(value or "").strip()
    code = extract_code(raw)
    release_date = extract_release_date(raw)
    studio = _STUDIOS.get(code.split("-", 1)[0]) if code else None
    return AvMetadata(
        code=code or "",
        title=_clean_title(raw, code, release_date),
        release_date=release_date,
        studio=studio,
    )


def merge_catalog(existing: WorkCatalog | None, metadata: AvMetadata) -> WorkCatalog:
    """把本地识别结果并入 catalog，保留已有站点字段。"""
    catalog = existing.model_copy(deep=True) if existing is not None else WorkCatalog()
    if metadata.title and not catalog.original_title:
        catalog.original_title = metadata.title
    if metadata.release_date and not catalog.date:
        catalog.date = metadata.release_date
    if metadata.studio and not catalog.platform:
        catalog.platform = metadata.studio
    if metadata.code and not catalog.source_id:
        catalog.source_id = metadata.code
    if not catalog.source:
        catalog.source = "local-av"

    wanted = {
        "AV号": metadata.code,
        "番号": metadata.code,
        "番剧名称": metadata.title,
        "发行日期": metadata.release_date,
        "片商": metadata.studio,
    }
    existing_keys = {str(item.get("key", "")) for item in catalog.infobox if isinstance(item, dict)}
    for key, value in wanted.items():
        if value and key not in existing_keys:
            catalog.infobox.append({"key": key, "value": value})
    return catalog


def apply_av_metadata(resource_title: str, source_name: str | None) -> tuple[str, WorkCatalog | None]:
    """返回（建议标题, catalog）。没有番号时原样返回，避免误改用户标题。"""
    metadata = parse_av_name(source_name or resource_title)
    if not metadata.code:
        return resource_title, None
    return metadata.title or resource_title, merge_catalog(None, metadata)
