"""资源集合与单项。"""
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from app.library.api.deps import get_repos
from app.library.application.packages.resource_package import default_library_store
from app.library.application.schemas import (
    AvMetadataBatchRequest,
    CoverReplace,
    ResourceBatchRequest,
    ResourceBatchResult,
    ResourcePage,
    ResourcePatch,
    ResourceSortField,
    SubtitleAdd,
)
from app.library.application.use_cases import LibraryQueryService
from app.library.application.covers import CoverNotAllowedError
from app.library.application.av_recognition import (
    AvRecognitionError,
    apply_local_av_metadata,
    recognize_av_batch,
)
from app.library.domain.media_filters import MediaFilters
from app.library.infrastructure.repositories import ResourceRepository, TaskSummaryRepository
from app.shared.config import settings
from app.shared.errors import InvalidStateError
from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
)
from app.shared.runtime_paths import resolve_library_path

router = APIRouter(prefix="/resources", tags=["library-resources"])


def _library_file_or_404(raw_path: str) -> Path:
    """只允许打开库目录内的文件。"""
    store = default_library_store(settings.db_path).resolve()
    try:
        resolved = resolve_library_path(raw_path).resolve()
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail="file not found") from exc
    if not resolved.is_file() or not resolved.is_relative_to(store):
        raise HTTPException(status_code=404, detail="file not found")
    return resolved


def _file_response(path: Path, *, long_cache: bool) -> FileResponse:
    """缩略图长缓存；原片短缓存。"""
    suffix = path.suffix.lower()
    media_type = {
        ".glb": "model/gltf-binary",
        ".gltf": "model/gltf+json",
    }.get(suffix)
    response = FileResponse(path, media_type=media_type)
    if long_cache:
        response.headers["Cache-Control"] = "private, max-age=86400"
    else:
        response.headers["Cache-Control"] = "private, max-age=120"
    return response


@router.get("", response_model=ResourcePage)
async def list_resources(
    type_: ResourceType | None = Query(default=None, alias="type"),
    status: ResourceStatus | None = Query(default=None),
    limit: int = Query(default=80, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    after_created_at: str | None = Query(default=None, alias="afterCreatedAt"),
    after_id: int | None = Query(default=None, alias="afterId"),
    after_key: str | None = Query(default=None, alias="afterKey"),
    q: str | None = Query(default=None, max_length=200),
    tag_ids: list[int] | None = Query(default=None, alias="tagIds"),
    category_id: int | None = Query(default=None, alias="categoryId"),
    category_ids: list[int] | None = Query(default=None, alias="categoryIds"),
    uncategorized: bool = Query(default=False),
    include_collected: bool = Query(default=False, alias="includeCollected"),
    taken_date: str | None = Query(default=None, alias="takenDate"),
    untimed: bool = Query(default=False),
    timeline_visible: bool | None = Query(default=None, alias="timelineVisible"),
    timeline_media: bool = Query(default=False, alias="timelineMedia"),
    map_visible: bool | None = Query(default=None, alias="mapVisible"),
    map_only: bool = Query(default=False, alias="mapOnly"),
    character_ids: list[int] | None = Query(default=None, alias="characterIds"),
    person_ids: list[int] | None = Query(default=None, alias="personIds"),
    sort: ResourceSortField = Query(default=ResourceSortField.CREATED_AT),
    order: Literal["asc", "desc"] = Query(default="desc"),
    private: bool = Query(default=False),
    include_total: bool = Query(default=True, alias="includeTotal"),
    codec: str | None = Query(default=None, max_length=32),
    audio_codec: str | None = Query(default=None, alias="audioCodec", max_length=32),
    audio_language: str | None = Query(default=None, alias="audioLanguage", max_length=16),
    min_width: int | None = Query(default=None, alias="minWidth", ge=0),
    max_width: int | None = Query(default=None, alias="maxWidth", ge=0),
    min_height: int | None = Query(default=None, alias="minHeight", ge=0),
    max_height: int | None = Query(default=None, alias="maxHeight", ge=0),
    min_duration: float | None = Query(default=None, alias="minDuration", ge=0),
    max_duration: float | None = Query(default=None, alias="maxDuration", ge=0),
    min_bitrate: int | None = Query(default=None, alias="minBitrate", ge=0),
    max_bitrate: int | None = Query(default=None, alias="maxBitrate", ge=0),
    min_fps: float | None = Query(default=None, alias="minFps", ge=0),
    max_fps: float | None = Query(default=None, alias="maxFps", ge=0),
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> ResourcePage:
    """资源分页列表（可按类型/状态/关键词/标签/分类过滤；默认不含合集成员）。

    private=True 只返回隐私库中的资源，且必须处于解锁态。
    """
    resources, tasks = repos
    if private:
        from app.library.application import privacy as privacy_service
        await privacy_service.require_unlocked(resources.session)
    media = MediaFilters(
        codec=codec,
        audio_codec=audio_codec,
        audio_language=audio_language,
        min_width=min_width,
        max_width=max_width,
        min_height=min_height,
        max_height=max_height,
        min_duration=min_duration,
        max_duration=max_duration,
        min_bitrate=min_bitrate,
        max_bitrate=max_bitrate,
        min_fps=min_fps,
        max_fps=max_fps,
    )
    try:
        media.validate()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await LibraryQueryService(resources, tasks).list_page(
        type_, status, limit, offset, sort, order,
        after_created_at=after_created_at,
        after_id=after_id,
        after_key=after_key,
        q=q,
        tag_ids=tag_ids,
        category_id=category_id,
        category_ids=category_ids,
        uncategorized=uncategorized,
        include_collected=include_collected,
        taken_date=taken_date,
        untimed=untimed,
        timeline_visible=timeline_visible,
        timeline_media=timeline_media,
        map_visible=map_visible,
        map_only=map_only,
        character_ids=character_ids,
        person_ids=person_ids,
        private=private,
        media=media,
        include_total=include_total,
    )


@router.post("/batch", response_model=ResourceBatchResult)
async def batch_resources(
    body: ResourceBatchRequest,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> ResourceBatchResult:
    """批量 trash / restore / purge / add_tags；逐条处理，失败项返回明细。"""
    resources, tasks = repos
    return await LibraryQueryService(resources, tasks).batch(
        body.action, body.ids, body.tag_names, body.category_ids, body.character_ids, body.person_ids
    )


@router.post("/av-metadata/batch", response_model=ResourceBatchResult)
async def parse_av_metadata_batch(
    body: AvMetadataBatchRequest,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> ResourceBatchResult:
    """批量本地识别 AV 番号（不联网）；逐条返回成功 id 与失败原因。"""
    resources, _ = repos
    return await recognize_av_batch(resources, body.ids)


@router.get("/{resource_id}/content")
async def get_resource_content(
    resource_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> FileResponse:
    """流式返回库内 primary 副本（锁定态的隐私资源按不存在处理）。"""
    resources, _ = repos
    if not await resources.is_visible(resource_id):
        raise HTTPException(status_code=404, detail="file not found")
    row = await resources.get_file_by_role(resource_id, "primary")
    if row is None:
        raise HTTPException(status_code=404, detail="file not found")
    return _file_response(_library_file_or_404(row.path), long_cache=False)


@router.get("/{resource_id}/files/{file_id}/content")
async def get_resource_file_content(
    resource_id: int,
    file_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> FileResponse:
    """流式返回包内指定文件（锁定态的隐私资源按不存在处理）。"""
    resources, _ = repos
    if not await resources.is_visible(resource_id):
        raise HTTPException(status_code=404, detail="file not found")
    row = await resources.get_file(resource_id, file_id)
    if row is None:
        raise HTTPException(status_code=404, detail="file not found")
    long_cache = row.role == "thumbnail"
    return _file_response(_library_file_or_404(row.path), long_cache=long_cache)


@router.get("/{resource_id}", response_model=Resource)
async def get_resource(
    resource_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """资源详情。"""
    resources, _ = repos
    resource = await resources.get(resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.post("/{resource_id}/cover", response_model=Resource)
async def replace_cover(
    resource_id: int,
    body: CoverReplace,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """将本机图片复制为包内 cover，不替换 primary。"""
    resources, tasks = repos
    try:
        resource = await LibraryQueryService(resources, tasks).replace_cover(resource_id, body)
    except CoverNotAllowedError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.post("/{resource_id}/subtitles", response_model=Resource)
async def add_subtitle(
    resource_id: int,
    body: SubtitleAdd,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """将本机字幕复制进包内，按原始视频名改名。"""
    resources, tasks = repos
    try:
        resource = await LibraryQueryService(resources, tasks).add_subtitle(resource_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.post("", response_model=Resource)
async def create_resource(
    resource: Resource,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """创建资源（入库）。"""
    resources, _ = repos
    return await resources.create(resource)


@router.patch("/{resource_id}", response_model=Resource)
async def patch_resource(
    resource_id: int,
    body: ResourcePatch,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """部分更新标题/描述/评分/分类名/标签名。"""
    resources, tasks = repos
    try:
        resource = await LibraryQueryService(resources, tasks).patch(resource_id, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.post("/{resource_id}/av-metadata", response_model=Resource)
async def parse_av_metadata(
    resource_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """从标题/文件名识别 AV 番号，补齐发行日期与片商（本地兜底）。"""
    resources, _ = repos
    resource = await resources.get(resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    try:
        apply_local_av_metadata(resource)
    except AvRecognitionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    updated = await resources.update(resource_id, resource)
    if updated is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return updated


@router.delete("/{resource_id}", response_model=Resource)
async def delete_resource(
    resource_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """软删：移入回收站。"""
    resources, tasks = repos
    resource = await LibraryQueryService(resources, tasks).trash(resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.post("/{resource_id}/restore", response_model=Resource)
async def restore_resource(
    resource_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> Resource:
    """从回收站恢复。"""
    resources, tasks = repos
    try:
        resource = await LibraryQueryService(resources, tasks).restore(resource_id)
    except InvalidStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if resource is None:
        raise HTTPException(status_code=404, detail="resource not found")
    return resource


@router.post("/{resource_id}/purge")
async def purge_resource(
    resource_id: int,
    repos: tuple[ResourceRepository, TaskSummaryRepository] = Depends(get_repos),
) -> dict[str, bool]:
    """彻底删除：删库内包并 DROP 行。"""
    resources, tasks = repos
    try:
        ok = await LibraryQueryService(resources, tasks).purge(resource_id)
    except InvalidStateError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="failed to delete package") from exc
    if not ok:
        raise HTTPException(status_code=404, detail="resource not found")
    return {"ok": True}
