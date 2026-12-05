"""Library 健康检查：服务存活 + 只读体检报告 + 批量修复。"""
from __future__ import annotations

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.covers import (
    COVER_ORIGIN_FOLDER,
    attach_cover_image,
    is_user_locked,
)
from app.library.application.ingest import find_folder_cover, find_sidecar_cover
from app.library.application.packages import layout_for
from app.library.application.packages.resource_package import (
    ResourcePackage,
    default_library_store,
)
from app.library.domain.media_types import (
    FILE_ROLE_COVER,
    FILE_ROLE_COVER_PREVIOUS,
    FILE_ROLE_EPISODE_COVER,
    FILE_ROLE_PREVIEW,
    FILE_ROLE_PRIMARY,
    FILE_ROLE_SEASON_COVER,
    FILE_ROLE_THUMBNAIL,
    IMAGE_EXTENSIONS,
)
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.orm import (
    EpisodeRow,
    FileRow,
    ResourceCategoryRow,
    ResourceRow,
    SeasonRow,
)
from app.library.infrastructure.repositories import ResourceRepository
from app.library.infrastructure.resource_query import apply_privacy
from app.shared.config import settings
from app.shared.db.db import get_session
from app.shared.fs.file_ops import FileOps
from app.shared.log import logger
from app.shared.models import ApiModel, StrictApiModel

router = APIRouter(tags=["library-health"])

# 与体检报告保持同一份判定：报告用 camelCase key，修复接口两种命名都收。
_NO_COVER_TYPES = ("video", "anime", "av")
_SERIES_TYPES = ("anime", "av")
_UNSCRAPED_TYPES = ("video", "anime")
_SCRAPED_OK = ResourceRow.scraped_source.is_(None) | (ResourceRow.scraped_source == "")
_FIXABLE_KEYS = frozenset({"missing_cover", "unscraped", "missing_file"})
_KEY_ALIASES = {
    "missingfile": "missing_file",
    "missingfiles": "missing_file",
    "nocover": "missing_cover",
    "missingcover": "missing_cover",
    "unscraped": "unscraped",
    "noepisodes": "no_episodes",
    "nocategory": "no_category",
}
_ISSUE_LABELS = {
    "missing_file": "文件丢失",
    "missing_cover": "缺少封面",
    "no_episodes": "缺集",
    "unscraped": "尚未刮削元数据",
    "no_category": "未分类",
}
# 报告 key 与内部条件 key 的顺序；报告展示顺序也依赖这个元组。
_REPORT_CHECKS = (
    ("missingFiles", "missing_file"),
    ("noCover", "missing_cover"),
    ("noEpisodes", "no_episodes"),
    ("unscraped", "unscraped"),
    ("noCategory", "no_category"),
)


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


class HealthIssue(ApiModel):
    """一条问题的资源，供前端「跳转修复」逐个打开。"""

    id: int
    title: str
    type: str
    path: str | None = None
    reason: str


class HealthFixRequest(StrictApiModel):
    key: str
    resource_ids: list[int] | None = None
    dry_run: bool = False


class HealthFixItem(ApiModel):
    resource_id: int
    title: str
    # fixed / skipped / failed；dry_run 时为 planned
    status: str
    message: str


class HealthFixResult(ApiModel):
    fixed: int
    skipped: int
    failed: int
    items: list[HealthFixItem]


def _active():
    return ResourceRow.status == "active"


def _cond_missing_file():
    return ResourceRow.status == "lost"


def _cond_no_cover():
    return (
        _active()
        & ResourceRow.cover_path.is_(None)
        & ResourceRow.type.in_(_NO_COVER_TYPES)
    )


def _cond_no_episodes():
    return (
        _active()
        & ResourceRow.type.in_(_SERIES_TYPES)
        & ~exists(
            select(1)
            .select_from(SeasonRow)
            .join(EpisodeRow, EpisodeRow.season_id == SeasonRow.id)
            .where(SeasonRow.resource_id == ResourceRow.id)
        )
    )


def _cond_unscraped():
    return _active() & ResourceRow.type.in_(_UNSCRAPED_TYPES) & _SCRAPED_OK


def _cond_no_category():
    return (
        _active()
        & ResourceRow.category_id.is_(None)
        & ~exists(
            select(1)
            .select_from(ResourceCategoryRow)
            .where(ResourceCategoryRow.resource_id == ResourceRow.id)
        )
    )


_EXPRESSIONS = {
    "missing_file": _cond_missing_file,
    "missing_cover": _cond_no_cover,
    "no_episodes": _cond_no_episodes,
    "unscraped": _cond_unscraped,
    "no_category": _cond_no_category,
}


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
    total = await session.scalar(
        apply_privacy(
            select(func.count())
            .select_from(ResourceRow)
            .where(_active(), *([ResourceRow.type == type_.value] if type_ else []))
        )
    )
    checks = [
        await _check(session, report_key, _EXPRESSIONS[canonical](), type_)
        for report_key, canonical in _REPORT_CHECKS
    ]
    return HealthReport(total=int(total or 0), checks=checks)


def _canonical_key(raw: str) -> str:
    """接受 missing_file / missingFiles / noCover 等写法。"""
    compact = (raw or "").strip().lower().replace("_", "").replace("-", "")
    canonical = _KEY_ALIASES.get(compact)
    if canonical is None:
        raise HTTPException(status_code=422, detail=f"不支持的问题类型: {raw}")
    return canonical


def _dedupe_ids(resource_ids: list[int] | None) -> list[int] | None:
    if resource_ids is None:
        return None
    return list(dict.fromkeys(int(resource_id) for resource_id in resource_ids))


async def _issue_rows(
    session: AsyncSession,
    canonical: str,
    resource_ids: list[int] | None,
    limit: int | None = None,
):
    """问题范围内的资源（隐私库在未解锁时由 apply_privacy 排除）。"""
    stmt = apply_privacy(
        select(ResourceRow.id, ResourceRow.type, ResourceRow.title).where(
            _EXPRESSIONS[canonical]()
        )
    )
    if resource_ids is not None:
        stmt = stmt.where(ResourceRow.id.in_(resource_ids))
    stmt = stmt.order_by(ResourceRow.id)
    if limit is not None:
        stmt = stmt.limit(limit)
    return (await session.execute(stmt)).all()


_PRIMARY_FILE_ROLES = frozenset({FILE_ROLE_PRIMARY, "episode"})


async def _first_paths(session: AsyncSession, resource_ids: list[int]) -> dict[int, str]:
    """每条资源挑一个代表性路径：优先 primary/episode，否则第一条。"""
    if not resource_ids:
        return {}
    rows = (
        await session.execute(
            select(FileRow.resource_id, FileRow.path, FileRow.role)
            .where(FileRow.resource_id.in_(resource_ids))
            .order_by(FileRow.resource_id, FileRow.id)
        )
    ).all()
    primary: dict[int, str] = {}
    fallback: dict[int, str] = {}
    for resource_id, path, role in rows:
        target = primary if role in _PRIMARY_FILE_ROLES else fallback
        target.setdefault(resource_id, path)
    result = dict(fallback)
    result.update(primary)
    return result


@router.get("/health/issues/{key}", response_model=list[HealthIssue])
async def health_issues(
    key: str,
    limit: int = Query(default=50, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
) -> list[HealthIssue]:
    """某类问题的资源清单（id/title/type/path/reason），供跳转修复。"""
    canonical = _canonical_key(key)
    rows = await _issue_rows(session, canonical, None, limit=limit)
    paths = await _first_paths(session, [row.id for row in rows])
    return [
        HealthIssue(
            id=row.id,
            title=row.title,
            type=row.type,
            path=paths.get(row.id),
            reason=_ISSUE_LABELS[canonical],
        )
        for row in rows
    ]


# 已有 cover 角色时跳过：这些文件不是「可用原图」，再拿它们生成封面会自我循环。
_SKIP_COVER_ROLES = frozenset(
    {
        FILE_ROLE_COVER,
        FILE_ROLE_COVER_PREVIOUS,
        FILE_ROLE_THUMBNAIL,
        FILE_ROLE_PREVIEW,
        FILE_ROLE_SEASON_COVER,
        FILE_ROLE_EPISODE_COVER,
    }
)


def _package_for(resource: Resource) -> ResourcePackage:
    layout = layout_for(resource.type)
    return ResourcePackage(
        default_library_store(settings.db_path),
        resource.type,
        resource.id or 0,
        FileOps(),
        cover_falls_back_to_primary=bool(layout and layout.cover_falls_back_to_primary),
    )


async def _find_cover_image(resource: Resource, package: ResourcePackage) -> Path | None:
    """第一个可用图片：包目录海报 → 资源内图片文件 → 视频旁车图。"""
    root = package.root
    if root.is_dir():
        found = await asyncio.to_thread(find_folder_cover, root)
        if found is not None:
            return found
    for file in resource.files or []:
        if file.role in _SKIP_COVER_ROLES:
            continue
        path = Path(file.path)
        if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file():
            return path
    for file in resource.files or []:
        if file.role in _SKIP_COVER_ROLES:
            continue
        path = Path(file.path)
        if not path.is_file():
            continue
        found = await asyncio.to_thread(find_sidecar_cover, path)
        if found is not None and found.suffix.lower() in IMAGE_EXTENSIONS:
            return found
    return None


async def _attach_cover(
    resources: ResourceRepository, resource: Resource, package: ResourcePackage, src: Path
) -> bool:
    """包内已有同名 cover 时先落到临时副本，避免 shutil 复制自身。"""
    dest = package.root / f"cover{src.suffix.lower()}"
    with TemporaryDirectory() as tmp:
        if src.resolve() == dest.resolve():
            src = FileOps().copy(src, Path(tmp) / src.name)
        return await attach_cover_image(
            resources, resource, package, src, COVER_ORIGIN_FOLDER
        )


async def _fix_cover(session: AsyncSession, resource_id: int, dry_run: bool) -> tuple[str, str]:
    resources = ResourceRepository(session)
    resource = await resources.get(resource_id)
    if resource is None:
        return "failed", "资源不存在"
    if is_user_locked(resource):
        return "skipped", "用户已锁定封面"
    package = _package_for(resource)
    source = await _find_cover_image(resource, package)
    if source is None:
        return "skipped", "未找到可用图片文件"
    if dry_run:
        return "planned", f"将使用 {source.name} 生成封面"
    if not await _attach_cover(resources, resource, package, source):
        return "failed", "封面写入失败"
    return "fixed", f"已使用 {source.name} 生成封面"


async def _fix_scrape(session: AsyncSession, resource_id: int, dry_run: bool) -> tuple[str, str]:
    from app.scrape.application.jobs import ScrapeError, create_or_reuse_job
    from app.scrape.application.providers import is_scrapeable, providers_for
    from app.scrape.application.queue import enqueue_job, worker_is_running
    from app.scrape.domain.models import ScrapeJobStatus

    resources = ResourceRepository(session)
    resource = await resources.get(resource_id)
    if resource is None:
        return "failed", "资源不存在"
    if not is_scrapeable(resource.type):
        return "skipped", "该类型不支持刮削"
    try:
        providers_for(resource.type)
    except RuntimeError as exc:
        return "skipped", f"没有可用元数据渠道：{exc}"
    if dry_run:
        return "planned", "将创建或复用刮削任务"
    try:
        job = await create_or_reuse_job(session, resource_id)
    except ScrapeError as exc:
        return ("failed" if exc.status_code >= 500 else "skipped"), str(exc)
    if job.id is not None and job.status == ScrapeJobStatus.QUEUED and worker_is_running():
        await enqueue_job(job.id)
    return "fixed", f"刮削任务 #{job.id} 已就绪"


async def _safe_rollback(session: AsyncSession) -> None:
    try:
        await session.rollback()
    except Exception:  # noqa: BLE001 - 回滚失败不应掩盖原始错误
        pass


@router.post("/health/fix", response_model=HealthFixResult)
async def health_fix(
    body: HealthFixRequest,
    session: AsyncSession = Depends(get_session),
) -> HealthFixResult:
    """批量修复某类问题；逐条独立提交，单条失败不影响其它条。

    dry_run 只做可行性判断，返回将要处理的项（status=planned），不写库。
    """
    canonical = _canonical_key(body.key)
    if canonical not in _FIXABLE_KEYS:
        raise HTTPException(
            status_code=422,
            detail=f"{body.key} 暂不支持自动修复（可人工处理）",
        )
    rows = await _issue_rows(
        session, canonical, _dedupe_ids(body.resource_ids)
    )
    fixed = skipped = failed = 0
    items: list[HealthFixItem] = []

    if canonical == "missing_file":
        # 缺文件只报告：自动删除会丢用户数据，必须人工确认。
        if body.dry_run:
            # 没有可自动处理的项，dry_run 预览为空。
            return HealthFixResult(fixed=0, skipped=0, failed=0, items=[])
        for row in rows:
            skipped += 1
            items.append(
                HealthFixItem(
                    resource_id=row.id,
                    title=row.title,
                    status="skipped",
                    message="缺文件需人工处理，不自动删除",
                )
            )
        return HealthFixResult(fixed=fixed, skipped=skipped, failed=failed, items=items)

    fix = _fix_cover if canonical == "missing_cover" else _fix_scrape
    for row in rows:
        try:
            status, message = await fix(session, row.id, body.dry_run)
        except Exception as exc:  # noqa: BLE001 - 逐条容错，继续修下一条
            logger.warning("健康修复失败 resource=%s key=%s: %s", row.id, canonical, exc)
            await _safe_rollback(session)
            status, message = "failed", str(exc) or "修复失败"
        if body.dry_run:
            # dry_run 只返回将要处理的项，不写库也不计 skipped/failed。
            if status == "planned":
                items.append(
                    HealthFixItem(
                        resource_id=row.id, title=row.title, status=status, message=message
                    )
                )
            continue
        if status == "fixed":
            fixed += 1
        elif status == "skipped":
            skipped += 1
        else:
            failed += 1
        items.append(
            HealthFixItem(
                resource_id=row.id, title=row.title, status=status, message=message
            )
        )
    return HealthFixResult(fixed=fixed, skipped=skipped, failed=failed, items=items)
