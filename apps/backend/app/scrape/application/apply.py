"""确认后按勾选字段回填；不改用户评价。"""

from __future__ import annotations

import asyncio
import tempfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from app.library.application.covers.attach import attach_cover_image
from app.library.application.covers.origin import COVER_ORIGIN_SCRAPED, is_user_locked
from app.library.application.packages import layout_for
from app.library.application.packages.resource_package import ResourcePackage, default_library_store
from app.library.infrastructure.orm import FileRow
from app.library.infrastructure.repositories import ResourceRepository
from app.scrape.application.images import fetch_poster_bytes, normalize_https, unique_https
from app.scrape.application.providers.base import ScrapeDetail
from app.shared.config import settings
from app.shared.fs.file_ops import FileOps
from app.shared.runtime_paths import to_stored_library_path
from app.library.domain.catalog_merge import merge_work_catalog
from app.library.domain.models import (
    Resource,
    ResourceType,
    WorkCatalog,
)


def _allowed_cover_set(detail: ScrapeDetail) -> set[str]:
    return set(unique_https([*detail.cover_urls, detail.poster_url]))


def up_from_catalog(catalog: WorkCatalog | None) -> str | None:
    if catalog is None:
        return None
    for row in catalog.infobox:
        key = str(row.get("key") or "")
        if key not in {"UP主", "作者", "原作"}:
            continue
        value = row.get("value")
        text = str(value).strip() if value is not None else ""
        if text:
            return text
    return None


def catalog_summary(catalog: WorkCatalog | None) -> str | None:
    if catalog is None:
        return None
    return catalog.original_title or catalog.name_cn or catalog.date or "已有档案"


from app.scrape.application.text_undo import remember, snapshot


async def apply_scrape_detail(
    resources: ResourceRepository,
    resource: Resource,
    detail: ScrapeDetail,
    *,
    cover_url: str | None = None,
    apply_title: bool = True,
    apply_synopsis: bool = True,
    apply_author: bool = True,
    apply_tags: bool = True,
    apply_catalog: bool = True,
    apply_cover: bool = True,
    replace_user_cover: bool = False,
    season: int | None = None,
) -> None:
    if resource.id is None:
        return
    if season is not None:
        await _apply_to_season(
            resources,
            resource,
            season,
            detail,
            apply_title=apply_title,
            apply_catalog=apply_catalog,
            apply_synopsis=apply_synopsis,
            apply_cover=apply_cover,
            cover_url=cover_url,
        )
        return
    if not any((apply_title, apply_synopsis, apply_author, apply_tags, apply_catalog, apply_cover)):
        raise RuntimeError("至少选择一项写入")
    poster: str | None = None
    payload: tuple[bytes, str] | None = None
    if apply_cover:
        poster = normalize_https(cover_url) or normalize_https(detail.poster_url)
        if poster:
            allowed = _allowed_cover_set(detail)
            if poster not in allowed:
                raise RuntimeError("封面不在候选中")
            if not (is_user_locked(resource) and not replace_user_cover):
                payload = await fetch_poster_bytes(poster)
    before = await snapshot(resources._session, resource.id, None)
    if apply_title and detail.title.strip():
        resource.title = detail.title
    if apply_synopsis:
        resource.synopsis = detail.synopsis
    if apply_catalog and detail.catalog:
        resource.catalog = merge_work_catalog(resource.catalog, detail.catalog)
    if apply_author:
        up = up_from_catalog(detail.catalog)
        if up:
            resource.author = up
    resource.last_scraped_at = datetime.now()
    resource.scraped_source = detail.source_ref
    resource._touch()
    await resources.update(resource.id, resource, commit=False)
    if apply_tags and detail.tags:
        await resources.add_tags_union(resource.id, detail.tags, commit=False)
    await resources.commit()
    # B 规则：作品级档案同时成为「第 1 季」的档案（仅当那季还没有自己的档案）
    if apply_catalog:
        await _sync_first_season(resources, resource, detail, apply_synopsis=apply_synopsis)
    if payload is None:
        await remember(resources._session, resource.id, None, before)
        await resources.commit()
        return
    tmp_path: Path | None = None
    try:
        suffix = ".jpg"
        mime = payload[1]
        if mime == "image/png":
            suffix = ".png"
        elif mime == "image/webp":
            suffix = ".webp"
        handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
        handle.write(payload[0])
        handle.close()
        tmp_path = Path(handle.name)
        layout = layout_for(resource.type)
        package = ResourcePackage(
            default_library_store(settings.db_path),
            resource.type,
            resource.id,
            FileOps(),
            cover_falls_back_to_primary=bool(layout and layout.cover_falls_back_to_primary),
        )
        fresh = await resources.get(resource.id)
        if fresh is None:
            return
        await attach_cover_image(
            resources,
            fresh,
            package,
            tmp_path,
            COVER_ORIGIN_SCRAPED,
            honor_user_lock=not replace_user_cover,
            preserve_previous=True,
        )
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    # 封面写入之后才快照，撤销快照里才看得到新封面
    await remember(resources._session, resource.id, None, before)
    await resources.commit()


async def _apply_to_season(
    resources: ResourceRepository,
    resource: Resource,
    season: int,
    detail: ScrapeDetail,
    *,
    apply_title: bool,
    apply_catalog: bool,
    apply_synopsis: bool,
    apply_cover: bool,
    cover_url: str | None,
) -> None:
    """把元数据写到某一季：档案、标题、简介、封面，以及这一季的刮削状态。"""
    from sqlalchemy import text as sql_text

    if resource.id is None:
        return
    session = resources._session
    before = await snapshot(session, resource.id, season)
    catalog = None
    if apply_catalog and detail.catalog is not None:
        existing = await resources.get_season(resource.id, season)
        raw = existing.catalog_json if existing is not None else None
        existing_catalog = WorkCatalog.model_validate_json(raw) if raw else None
        catalog = merge_work_catalog(existing_catalog, detail.catalog)
    payload = catalog.model_dump_json() if catalog is not None else None
    cover_id = None
    if apply_cover:
        cover_id = await _save_season_cover(resources, resource, season, detail, cover_url)
    await session.execute(
        sql_text(
            "UPDATE seasons SET catalog_json = COALESCE(:catalog, catalog_json), "
            "title = COALESCE(:title, title), "
            "synopsis = COALESCE(:synopsis, synopsis), "
            "cover_file_id = COALESCE(:cover, cover_file_id), "
            "scraped_source = :source, "
            "last_scraped_at = datetime('now') "
            "WHERE resource_id = :rid AND season_number = :season"
        ),
        {
            "catalog": payload,
            "title": detail.title if apply_title and detail.title.strip() else None,
            "synopsis": detail.synopsis if apply_synopsis and detail.synopsis else None,
            "cover": cover_id,
            "source": detail.source_ref,
            "rid": resource.id,
            "season": season,
        },
    )
    await remember(session, resource.id, season, before)
    await session.commit()


async def _save_season_cover(
    resources: ResourceRepository,
    resource: Resource,
    season: int,
    detail: ScrapeDetail,
    cover_url: str | None,
) -> int | None:
    """下载候选海报并存成季封面文件；失败不影响其它字段。"""
    from app.library.domain.media_types import FILE_ROLE_SEASON_COVER

    poster = normalize_https(cover_url) or normalize_https(detail.poster_url)
    if not poster or poster not in _allowed_cover_set(detail):
        return None
    payload = await fetch_poster_bytes(poster)
    if payload is None:
        return None
    data, mime = payload
    suffix = {"image/png": ".png", "image/webp": ".webp"}.get(mime, ".jpg")
    layout = layout_for(resource.type)
    package = ResourcePackage(
        default_library_store(settings.db_path),
        resource.type,
        resource.id,
        FileOps(),
        cover_falls_back_to_primary=bool(layout and layout.cover_falls_back_to_primary),
    )
    dest = await asyncio.to_thread(package.season_cover_dest, season, suffix)
    # 换季封面时保留旧文件引用，供撤销回滚（撤销只改 seasons.cover_file_id）
    row = await resources.get_season(resource.id, season)
    old = None
    if row is not None and row.cover_file_id is not None:
        old = await resources.get_file(resource.id, row.cover_file_id)
        if old is not None:
            old_path = Path(old.path)
            if old_path.resolve() == dest.resolve() and old_path.is_file():
                # 同后缀会被新文件覆盖：先挪到旁边，保留旧文件
                parked = old_path.with_name(
                    f"season{season:02d}-cover-undo-{old.id}{old_path.suffix.lower()}"
                )
                await asyncio.to_thread(old_path.replace, parked)
                old.path = to_stored_library_path(parked)
                await resources.session.flush()
    await asyncio.to_thread(dest.write_bytes, data)
    file_row = await resources.add_file(
        resource.id,
        path=str(dest),
        sha256=None,
        size=dest.stat().st_size,
        format_=suffix.lstrip("."),
        role=FILE_ROLE_SEASON_COVER,
        commit=False,
    )
    # 只保留「当前封面 + 上一张（撤销用）」两行，更早的季封面行/文件清掉
    keep = {file_row.id, old.id if old is not None else None}
    stale = (
        await resources.session.execute(
            select(FileRow).where(
                FileRow.resource_id == resource.id,
                FileRow.role == FILE_ROLE_SEASON_COVER,
                FileRow.id.notin_([i for i in keep if i is not None]),
            )
        )
    ).scalars().all()
    for stale_row in stale:
        stale_path = Path(stale_row.path)
        if stale_path.name.startswith(f"season{season:02d}-cover"):
            try:
                await asyncio.to_thread(stale_path.unlink)
            except OSError:
                pass
            await resources.delete_file_row(stale_row.id, commit=False)
    return file_row.id


async def _sync_first_season(
    resources: ResourceRepository,
    resource: Resource,
    detail: ScrapeDetail,
    *,
    apply_synopsis: bool,
) -> None:
    """B 规则：作品级档案同时成为第 1 季的档案，但只在那季还没有自己的档案时。

    详情页/信息栏的季面板只读季数据；不同步的话作品级刮削在番剧界面等于不可见。
    """
    from sqlalchemy import text as sql_text

    if resource.id is None or detail.catalog is None:
        return
    if resource.type not in (ResourceType.ANIME, ResourceType.AV):
        return
    row = await resources.get_season(resource.id, 1)
    if row is None or row.catalog_json:
        return
    session = resources._session
    await session.execute(
        sql_text(
            "UPDATE seasons SET catalog_json = :catalog, "
            "synopsis = COALESCE(synopsis, :synopsis), "
            "scraped_source = :source, "
            "last_scraped_at = datetime('now') "
            "WHERE id = :id"
        ),
        {
            "catalog": detail.catalog.model_dump_json(),
            "synopsis": detail.synopsis if apply_synopsis else None,
            "source": detail.source_ref,
            "id": row.id,
        },
    )
    await session.commit()
