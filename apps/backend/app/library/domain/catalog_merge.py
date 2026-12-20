"""站点档案合并：多站点刮削时保留已有字段，只用新数据补齐/覆盖。"""

from __future__ import annotations

from typing import Any

from app.library.domain.models import WorkCatalog


def _text(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text or None


def _merge_infobox(
    existing: list[dict[str, Any]], incoming: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    index: dict[str, int] = {}
    for row in existing:
        key = str(row.get("key") or "").strip()
        if not key:
            continue
        item = dict(row)
        index[key] = len(merged)
        merged.append(item)
    for row in incoming:
        key = str(row.get("key") or "").strip()
        if not key:
            continue
        item = dict(row)
        position = index.get(key)
        if position is None:
            index[key] = len(merged)
            merged.append(item)
            continue
        current = merged[position]
        value = item.get("value")
        if value is not None and str(value).strip():
            current["value"] = value
    return merged


def _union_text(existing: list[str], incoming: list[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for raw in [*existing, *incoming]:
        value = _text(str(raw))
        if value is None or value in seen:
            continue
        seen.add(value)
        merged.append(value)
    return merged


def merge_work_catalog(
    existing: WorkCatalog | None, incoming: WorkCatalog | None
) -> WorkCatalog | None:
    """把 incoming 合并到 existing 上。

    规则：新值的非空标量覆盖旧值；空串/None 不覆盖；infobox 按 key 合并；
    aliases/image_urls 去重并保持顺序；source/source_id 用 incoming。
    输入对象不会被修改。
    """
    if existing is None:
        return incoming.model_copy(deep=True) if incoming is not None else None
    if incoming is None:
        return existing.model_copy(deep=True)

    merged = existing.model_copy(deep=True)
    for field in ("original_title", "name_cn", "date", "platform"):
        value = _text(getattr(incoming, field))
        if value is not None:
            setattr(merged, field, value)
    for field in ("eps", "total_episodes", "site_score"):
        value = getattr(incoming, field)
        if value is not None:
            setattr(merged, field, value)
    merged.infobox = _merge_infobox(existing.infobox, incoming.infobox)
    merged.aliases = _union_text(existing.aliases, incoming.aliases)
    merged.image_urls = _union_text(existing.image_urls, incoming.image_urls)
    if _text(incoming.source) is not None:
        merged.source = incoming.source
    if _text(incoming.source_id) is not None:
        merged.source_id = incoming.source_id
    return merged
