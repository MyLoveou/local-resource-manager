"""Library 健康检查：服务存活 + 只读的库体检报告。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.models import ResourceType
from app.library.infrastructure.orm import (
    EpisodeRow,
    ResourceCategoryRow,
    ResourceRow,
    SeasonRow,
)
from app.shared.db.db import get_session
from app.library.infrastructure.resource_query import apply_privacy
from app.shared.models import ApiModel

router = APIRouter(tags=["library-health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "app": "library", "version": "0.0.0"}


class HealthSample(ApiModel):
    id: int
    type: str
    title: str


class HealthCheck(ApiModel):
    key: str
    count: int
    samples: list[HealthSample]


class HealthReport(ApiModel):
    total: int
    checks: list[HealthCheck]


def _base(type_: ResourceType | None):
    stmt = apply_privacy(select(ResourceRow.id, ResourceRow.type, ResourceRow.title))
    if type_ is not None:
        stmt = stmt.where(ResourceRow.type == type_.value)
    return stmt


async def _check(
    session: AsyncSession,
    key: str,
    where,
    type_: ResourceType | None,
) -> HealthCheck:
    count_stmt = apply_privacy(select(func.count()).select_from(ResourceRow).where(where))
    if type_ is not None:
        count_stmt = count_stmt.where(ResourceRow.type == type_.value)
    count = await session.scalar(count_stmt)
    rows = (
        await session.execute(_base(type_).where(where).order_by(ResourceRow.id).limit(5))
    ).all()
    return HealthCheck(
        key=key,
        count=int(count or 0),
        samples=[HealthSample(id=row.id, type=row.type, title=row.title) for row in rows],
    )


@router.get("/health/report")
async def health_report(
    type_: ResourceType | None = Query(default=None, alias="type"),
    session: AsyncSession = Depends(get_session),
) -> HealthReport:
    """按资源类型（缺省全库）汇总常见数据问题，只读、不修数据。"""
    active = ResourceRow.status == "active"
    missing_files = ResourceRow.status == "lost"
    no_cover = active & ResourceRow.cover_path.is_(None) & ResourceRow.type.in_(
        ["video", "anime", "av"]
    )
    no_episodes = active & ResourceRow.type.in_(["anime", "av"]) & ~exists(
        select(1)
        .select_from(SeasonRow)
        .join(EpisodeRow, EpisodeRow.season_id == SeasonRow.id)
        .where(SeasonRow.resource_id == ResourceRow.id)
    )
    unscraped = active & ResourceRow.type.in_(["video", "anime"]) & (
        ResourceRow.scraped_source.is_(None) | (ResourceRow.scraped_source == "")
    )
    no_category = active & ResourceRow.category_id.is_(None) & ~exists(
        select(1)
        .select_from(ResourceCategoryRow)
        .where(ResourceCategoryRow.resource_id == ResourceRow.id)
    )

    total = await session.scalar(
        apply_privacy(
            select(func.count())
            .select_from(ResourceRow)
            .where(active, *([ResourceRow.type == type_.value] if type_ else []))
        )
    )
    checks = [
        await _check(session, "missingFiles", missing_files, type_),
        await _check(session, "noCover", no_cover, type_),
        await _check(session, "noEpisodes", no_episodes, type_),
        await _check(session, "unscraped", unscraped, type_),
        await _check(session, "noCategory", no_category, type_),
    ]
    return HealthReport(total=int(total or 0), checks=checks)
