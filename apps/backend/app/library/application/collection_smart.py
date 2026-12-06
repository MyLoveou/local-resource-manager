"""Smart collection rule normalization and member lookup."""

from __future__ import annotations

from fastapi import HTTPException

from app.library.domain.models import Resource, ResourceStatus, ResourceType
from app.library.infrastructure.repositories_resources import ResourceRepository


def normalize_collection_rule(rule: dict | None) -> dict | None:
    """Validate a saved rule and return only known keys."""
    if not rule:
        return None
    q = str(rule.get("q") or "").strip()
    type_value = rule.get("type")
    tag_ids = [int(value) for value in rule.get("tag_ids") or []][:20]
    category_ids = [int(value) for value in rule.get("category_ids") or []][:20]
    sort = str(rule.get("sort") or "createdAt")
    if sort not in {"createdAt", "title", "updatedAt"}:
        sort = "createdAt"
    if not q and not type_value and not tag_ids and not category_ids:
        raise HTTPException(status_code=422, detail="smart collection needs a filter")
    if type_value and type_value not in {item.value for item in ResourceType}:
        raise HTTPException(status_code=422, detail="invalid resource type")
    return {
        "q": q or None,
        "type": str(type_value) if type_value else None,
        "tag_ids": tag_ids,
        "category_ids": category_ids,
        "sort": sort,
    }


async def smart_collection_members(
    resources: ResourceRepository, rule: dict
) -> list[Resource]:
    """Evaluate a smart collection rule against the active library."""
    type_value = rule.get("type")
    return await resources.list(
        ResourceType(type_value) if type_value else None,
        ResourceStatus.ACTIVE,
        limit=200,
        sort=str(rule.get("sort") or "createdAt"),
        q=rule.get("q") or None,
        tag_ids=rule.get("tag_ids") or None,
        category_ids=rule.get("category_ids") or None,
    )
