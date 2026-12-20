"""通用 creator 查询的聚合/过滤表达式（creators API 与 adapter 共用）。"""

from __future__ import annotations

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.creator_schemas import CreatorRoleCount, CreatorSummary
from app.library.domain.credits import CREDIT_ROLES, ROLE_GROUPS, group_of_role
from app.library.infrastructure.creator_store import parse_links
from app.library.infrastructure.orm import CreatorRow, ResourceCreditRow, ResourceRow
from app.library.infrastructure.resource_query import apply_privacy

ALL_ROLES = tuple(role.key for role in CREDIT_ROLES)
ROLE_ORDER = {role.key: index for index, role in enumerate(CREDIT_ROLES)}
GROUP_ORDER = {group.key: index for index, group in enumerate(ROLE_GROUPS)}


def visible_credit_exists(creator_col, roles: tuple[str, ...], type_value: str | None):
    sub = (
        select(ResourceCreditRow.resource_id)
        .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
        .where(
            ResourceCreditRow.creator_id == creator_col,
            ResourceCreditRow.role.in_(roles),
            ResourceRow.status == "active",
            *([ResourceRow.type == type_value] if type_value else []),
        )
    )
    return exists(apply_privacy(sub))


def any_credit_exists(creator_col):
    return exists(
        select(ResourceCreditRow.resource_id).where(
            ResourceCreditRow.creator_id == creator_col
        )
    )


def summary_fields(creator: CreatorRow) -> dict:
    return {
        "id": creator.id,
        "kind": creator.kind,
        "name": creator.name,
        "sort_name": creator.sort_name,
        "mbid": creator.mbid,
        "bio": creator.bio or "",
        "avatar_url": creator.avatar_url or "",
        "links": parse_links(creator.links),
        "source": creator.source,
        "created_at": creator.created_at,
        "updated_at": creator.updated_at,
    }


async def aggregate_credit_stats(
    session: AsyncSession,
    ids: list[int],
    roles: tuple[str, ...],
    type_value: str | None,
) -> tuple[dict[int, tuple[int, int]], dict[int, list[CreatorRoleCount]]]:
    if not ids or not roles:
        return {}, {}
    base_filters = [
        ResourceCreditRow.creator_id.in_(ids),
        ResourceCreditRow.role.in_(roles),
        ResourceRow.status == "active",
        *([ResourceRow.type == type_value] if type_value else []),
    ]
    counts_stmt = (
        select(
            ResourceCreditRow.creator_id,
            func.count(func.distinct(ResourceRow.id)),
            func.count(func.distinct(ResourceRow.type)),
        )
        .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
        .where(*base_filters)
        .group_by(ResourceCreditRow.creator_id)
    )
    counts = {
        int(cid): (int(count), int(type_count))
        for cid, count, type_count in (await session.execute(apply_privacy(counts_stmt))).all()
    }
    role_stmt = (
        select(
            ResourceCreditRow.creator_id,
            ResourceCreditRow.role,
            func.count(func.distinct(ResourceCreditRow.resource_id)),
        )
        .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
        .where(*base_filters)
        .group_by(ResourceCreditRow.creator_id, ResourceCreditRow.role)
    )
    role_map: dict[int, list[CreatorRoleCount]] = {}
    for cid, role, count in (await session.execute(apply_privacy(role_stmt))).all():
        role_map.setdefault(int(cid), []).append(
            CreatorRoleCount(role=role, group=group_of_role(role), count=int(count))
        )
    for items in role_map.values():
        items.sort(key=lambda item: ROLE_ORDER.get(item.role, 999))
    return counts, role_map


def summary_from_stats(
    creator: CreatorRow,
    counts: dict[int, tuple[int, int]],
    role_map: dict[int, list[CreatorRoleCount]],
) -> CreatorSummary:
    role_counts = role_map.get(int(creator.id), [])
    roles = [item.role for item in role_counts]
    groups = sorted(
        {group_of_role(role) for role in roles if group_of_role(role)},
        key=lambda key: GROUP_ORDER.get(key or "", 999),
    )
    resource_count, type_count = counts.get(int(creator.id), (0, 0))
    return CreatorSummary(
        **summary_fields(creator),
        roles=roles,
        role_groups=groups,
        role_counts=role_counts,
        resource_count=resource_count,
        type_count=type_count,
    )
