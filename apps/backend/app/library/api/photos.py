"""照片时间线与旧图回填路由。"""

from fastapi import APIRouter, Depends, HTTPException, Query

from app.library.api.deps import get_repos
from app.library.application.photos import (
    PAGE_LIMIT_MAX,
    InvalidTimelineCursor,
    PhotoTimelineService,
)
from app.library.application.schemas import PhotoBackfillResult, ThumbnailBackfillResult, PhotoTimeline
from app.library.domain.models import CategoryRule, ResourceType
from app.library.domain.type_profile import PHOTO_VIEW_TYPES
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository

router = APIRouter(prefix="/photos", tags=["library-photos"])


def _service(
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> PhotoTimelineService:
    resources, _tasks = repos
    return PhotoTimelineService(resources)


@router.get("/timeline", response_model=PhotoTimeline)
async def photo_timeline(
    scope: str = Query(default="image"),
    type_: ResourceType | None = Query(default=None, alias="type"),
    include_all: bool = Query(default=False, alias="includeAll"),
    year: int | None = Query(default=None, ge=1, le=9999),
    month: int | None = Query(default=None, ge=1, le=12),
    category_id: int | None = Query(default=None, alias="categoryId"),
    category_ids: list[int] | None = Query(default=None, alias="categoryIds"),
    image_category_ids: list[int] | None = Query(default=None, alias="imageCategoryIds"),
    video_category_ids: list[int] | None = Query(default=None, alias="videoCategoryIds"),
    image_exclude_category_ids: list[int] | None = Query(default=None, alias="imageExcludeCategoryIds"),
    video_exclude_category_ids: list[int] | None = Query(default=None, alias="videoExcludeCategoryIds"),
    tag_ids: list[int] | None = Query(default=None, alias="tagIds"),
    date_from: str | None = Query(default=None, alias="dateFrom"),
    date_to: str | None = Query(default=None, alias="dateTo"),
    include_untimed: bool = Query(default=False, alias="includeUntimed"),
    map_visible: bool | None = Query(default=None, alias="mapVisible"),
    map_only: bool = Query(default=False, alias="mapOnly"),
    min_lat: float | None = Query(default=None, alias="minLat", ge=-90, le=90),
    max_lat: float | None = Query(default=None, alias="maxLat", ge=-90, le=90),
    min_lng: float | None = Query(default=None, alias="minLng", ge=-180, le=180),
    max_lng: float | None = Query(default=None, alias="maxLng", ge=-180, le=180),
    character_ids: list[int] | None = Query(default=None, alias="characterIds"),
    person_ids: list[int] | None = Query(default=None, alias="personIds"),
    limit: int | None = Query(default=None, ge=1, le=PAGE_LIMIT_MAX),
    cursor: str | None = Query(default=None),
    service: PhotoTimelineService = Depends(_service),
) -> PhotoTimeline:
    """Timeline by scope (image/video/media); per-type include/exclude rules.

    传 ``limit`` 时启用 keyset 分页（按拍摄时间倒序，无拍摄时间排最后），
    响应带 ``hasMore``/``nextCursor``；不传则保持旧契约一次返回全部。

    ``minLat/maxLat/minLng/maxLng`` 四者齐全时只返回 primary 文件坐标落在
    视口内的资源（含边界，NULL 坐标排除），可与 ``mapVisible``/``mapOnly``
    组合；缺任一参数时忽略视口过滤。
    """
    if scope != "media" and scope not in PHOTO_VIEW_TYPES:
        raise HTTPException(status_code=422, detail="invalid scope")
    if type_ is not None:
        scope = type_.value
    if cursor is not None and limit is None:
        raise HTTPException(status_code=422, detail="cursor requires limit")
    legacy_categories = list(category_ids or [])
    if category_id is not None:
        legacy_categories.append(category_id)
    includes = {"image": list(image_category_ids or []), "video": list(video_category_ids or [])}
    if scope in includes:
        includes[scope].extend(legacy_categories)
    try:
        return await service.timeline(
            include_all=include_all,
            scope=scope,
            year=year,
            month=month,
            image_rule=CategoryRule(
                include=includes["image"], exclude=list(image_exclude_category_ids or [])
            ),
            video_rule=CategoryRule(
                include=includes["video"], exclude=list(video_exclude_category_ids or [])
            ),
            tag_ids=tag_ids,
            date_from=date_from,
            date_to=date_to,
            include_untimed=include_untimed,
            map_visible=map_visible,
            map_only=map_only,
            min_lat=min_lat,
            max_lat=max_lat,
            min_lng=min_lng,
            max_lng=max_lng,
            character_ids=character_ids,
            person_ids=person_ids,
            limit=limit,
            cursor=cursor,
        )
    except InvalidTimelineCursor as exc:
        raise HTTPException(status_code=422, detail="invalid cursor") from exc


@router.post("/backfill", response_model=PhotoBackfillResult)
async def photo_backfill(
    service: PhotoTimelineService = Depends(_service),
) -> PhotoBackfillResult:
    """回填拍摄时间/GPS；只补旧图，不覆盖已有值。"""
    return await service.backfill()


@router.post("/backfill-thumbnails", response_model=ThumbnailBackfillResult)
async def photo_thumbnail_backfill(
    force: bool = Query(default=False),
    service: PhotoTimelineService = Depends(_service),
) -> ThumbnailBackfillResult:
    """补齐缺失缩略图；force=true 时重建已有缩略图。"""
    return await service.backfill_thumbnails(force=force)


@router.post("/{resource_id}/thumbnail/rebuild", response_model=ThumbnailBackfillResult)
async def photo_thumbnail_rebuild(
    resource_id: int,
    service: PhotoTimelineService = Depends(_service),
) -> ThumbnailBackfillResult:
    """单张重建缩略图，并为 HEIC/HEIF 生成浏览器预览。"""
    return await service.rebuild_thumbnail(resource_id)
