"""列表查询：共用搜排键、LIKE 转义、sort 白名单。"""

from __future__ import annotations

from app.library.domain.type_profile import profile_for
from app.library.domain.models import ResourceType

SHARED_SORT: frozenset[str] = frozenset({"createdAt", "updatedAt", "title", "rating", "size"})
CLARITY_PX: frozenset[int] = frozenset({480, 720, 1080, 1440, 2160, 4320})
NULL_CURSOR = "__null__"
# 全库混排游标：next_key = "<ts>|<kind>"，资源 id 与合集 id 各自自增，必须带 kind 才唯一
MIXED_CURSOR_SEP = "|"
MIXED_KINDS: frozenset[str] = frozenset({"resource", "collection"})
MAX_Q = 200


def escape_like(raw: str) -> str:
    return raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def normalize_q(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    return text[:MAX_Q]


def like_pattern(q: str) -> str:
    return f"%{escape_like(q.lower())}%"


def allowed_sorts(type_: ResourceType | None) -> frozenset[str]:
    if type_ is None:
        return SHARED_SORT
    profile = profile_for(type_)
    extra = profile.sort_keys if profile is not None else frozenset()
    return SHARED_SORT | extra


def serialize_sort_value(value: object) -> str:
    if value is None:
        return NULL_CURSOR
    return str(value)


def parse_sort_value(raw: str) -> object:
    if raw == NULL_CURSOR:
        return None
    return raw


def format_mixed_cursor(cursor: tuple[str, str, int]) -> str:
    """混排页末条 ``(ts, kind, rid)`` → ``next_key``（id 单独走 ``next_id``）。"""
    return f"{cursor[0]}{MIXED_CURSOR_SEP}{cursor[1]}"


def parse_mixed_cursor(raw: str | None) -> tuple[str, str] | None:
    """``next_key`` → ``(ts, kind)``；形状不符返回 None。

    普通 keyset 的 after_key 是裸排序值，不能误当混排游标用。
    """
    if not raw:
        return None
    ts, sep, kind = raw.rpartition(MIXED_CURSOR_SEP)
    if not sep or not ts or kind not in MIXED_KINDS:
        return None
    return ts, kind
