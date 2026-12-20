"""标签词表：本类筛选列表、统计与未使用词条删除。"""
from fastapi import APIRouter, Depends, Query

from app.library.api.deps import get_repos
from app.library.application.schemas import TagList
from app.library.application.schemas_extra import TagStats
from app.library.domain.models import ResourceType
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository
from app.shared.errors import AppError

router = APIRouter(prefix="/tags", tags=["library-tags"])


@router.get("", response_model=TagList)
async def list_tags(
    type_: ResourceType | None = Query(default=None, alias="type"),
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> TagList:
    resources, _ = repos
    return TagList(items=await resources.list_tags(type_))


@router.get("/stats", response_model=TagStats)
async def get_tag_stats(
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> TagStats:
    resources, _ = repos
    return TagStats(items=await resources.list_tag_stats())


@router.delete("/{tag_id}", status_code=204)
async def delete_tag(
    tag_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> None:
    resources, _ = repos
    outcome = await resources.delete_unused_tag(tag_id)
    if outcome == "missing":
        raise AppError(status_code=404, detail="tag not found")
    if outcome == "in_use":
        raise AppError(status_code=409, detail="tag is in use")
