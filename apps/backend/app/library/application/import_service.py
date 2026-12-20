"""复制入库用例。

这是对外稳定入口与导入编排层：校验资源类型/存储、按类型分派、管理写库会话与
重试边界；具体落库流程按职责拆在 `import_single`（单文件）、`import_series`
（系列规划与整目录）、`import_package`（整包/游戏）。模块顶部的导入名继续作为
兼容的 public 重导出保留，既有 `from ...import_service import X` 与 patch 点不变。
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.library.application.covers import apply_ingest_cover
from app.library.application.game_import import autoconfigure_game
from app.library.application.importers import importer_for
from app.library.application.ingest.comic_import import ingest_comic
from app.library.application.ingest.fingerprint import hash_file
from app.library.application.ingest.organization import ImportOrganization
from app.library.application.ingest.placement import (
    copy_tree_filtered,
    find_launch,
    normalize_path,
)
from app.library.domain.type_profile import SINGLE_VIDEO_TYPES, ingest_kind, profile_for
from app.library.application.av_import import apply_av_import
from app.library.application.thumbnails import source_for_grid_thumbnail, try_register_thumbnail
from app.library.application.packages import ResourcePackage, layout_for
from app.library.application.packages.layouts import PackageLayout
from app.library.application.packages.resource_package import default_library_store
from app.library.application.media_probe import ProbeFields, probe_media
from app.library.application.probe_fields import probe_file_fields
from app.library.application.series_plan import PlannedItem, explain_series_plan
from app.library.application.confirmed_import import ChangedImportSource, ConfirmedImport, reject_plan_conflict, verify_digest, verify_source
from app.library.application.import_progress import advance, copy_reporter, import_cpu_workers, report_hash
from app.library.application.series_title import ai_title_for, season_search_title, title_from_path
from app.library.application.smart_import.pipeline import suggest_after_ingest
from app.library.application.video_naming import ParsedVideoName, load_parse_settings, parse_video_name
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.config import settings
from app.shared.fs.file_ops import FileOps, normalize_import_storage_mode
from app.shared.log import logger
from app.library.domain.media_types import (
    FILE_ROLE_EPISODE,
    FILE_ROLE_EXTRA,
    FILE_ROLE_LAUNCH,
    FILE_ROLE_PRIMARY,
    FILE_ROLE_PREVIEW,
    FILE_ROLE_THUMBNAIL,
)
from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
    StorageKind,
)

from app.library.application.import_batch import ImportBatchFailed as ImportBatchFailed, run_batch
from app.library.application.import_rules import load_rules


class ImportService:
    """列举 → 去重 → 建资源 → Layout 复制 → 写 files。"""

    def __init__(
        self,
        resources: ResourceRepository | None = None,
        *,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        store_root: Path | None = None,
        file_ops: FileOps | None = None,
        probe: Callable[[ResourceType, Path], ProbeFields] | None = None,
        workers: int | None = None,
        storage_mode: str = "copy",
    ) -> None:
        self._resources = resources
        self._session_factory = session_factory
        self._store_root = store_root or default_library_store(settings.db_path)
        self._ops = file_ops or FileOps()
        self._storage_mode = normalize_import_storage_mode(storage_mode)
        self._probe = probe or probe_media
        self._workers = workers if workers is not None else import_cpu_workers()

    async def run(
        self,
        job: ImportJobState,
        type_: ResourceType,
        source_kind: str,
        paths: list[str],
        storage_kind: str | None = None,
        *,
        prehashed: dict[str, str] | None = None,
        auto_scrape: bool = True,
        timeline_visible: bool | None = None,
        map_visible: bool | None = None,
        category_ids: list[int] | None = None,
        tag_names: list[str] | None = None,
        confirmed: ConfirmedImport | None = None,
    ) -> None:
        """执行导入。prehashed: 路径→sha256（监视导入复用事件预计算值，避免二次全量哈希）；
        auto_scrape=False 时导入后不入刮削队列（监视导入默认关）。"""
        importer = importer_for(type_)
        layout = layout_for(type_)
        profile = profile_for(type_)
        if importer is None or layout is None or profile is None:
            job.skipped_error += 1
            return
        storage = StorageKind(storage_kind) if storage_kind else profile.default_storage
        if storage not in profile.allowed_storage:
            job.skipped_error += 1
            return
        kind = ingest_kind(type_)
        if kind == "series":
            organization = ImportOrganization(category_ids, tag_names)
            await self._run_series(job, type_, layout, importer, source_kind, paths, confirmed, organization)
            return
        if kind == "package" and (
            source_kind != "file" or profile.package_contents == "image_pages"
        ):
            await self._run_package(job, type_, layout, paths, storage)
            return
        candidates = await asyncio.to_thread(importer.collect, source_kind, [Path(p) for p in paths])
        if self._session_factory is not None:
            async with self._session_factory() as session:
                rules = await load_rules(session)
        else:
            rules = await load_rules(self._resources._session)
        ignored = await asyncio.to_thread(rules.classify, candidates, Path(paths[0]).resolve() if source_kind == 'directory' else None)
        candidates = [p for p in candidates if p not in ignored]
        job.details.extend(f'{p.name} · {reason}' for p, reason in ignored.items())
        job.total = len(candidates)
        job.phase = "hash"
        if self._session_factory is not None:
            await self._run_pooled(
                job, type_, layout, candidates, prehashed, auto_scrape, timeline_visible,
                map_visible, category_ids, tag_names,
            )
            return
        if self._resources is None:
            raise RuntimeError("ImportService needs resources or session_factory")
        for candidate in candidates:
            if job.cancel_requested:
                break
            digest = prehashed.get(str(candidate)) if prehashed else None
            await self._ingest_one(
                self._resources, job, type_, layout, candidate,
                digest=digest, auto_scrape=auto_scrape,
                timeline_visible=timeline_visible,
                map_visible=map_visible,
                category_ids=category_ids,
                tag_names=tag_names,
            )
            job.done += 1
            await asyncio.sleep(0)

    async def _run_pooled(
        self,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        candidates: list[Path],
        prehashed: dict[str, str] | None = None,
        auto_scrape: bool = True,
        timeline_visible: bool | None = None,
        map_visible: bool | None = None,
        category_ids: list[int] | None = None,
        tag_names: list[str] | None = None,
    ) -> None:
        factory = self._session_factory
        assert factory is not None
        sem = asyncio.Semaphore(self._workers)

        async def one(source: Path) -> None:
            async with sem:
                if job.cancel_requested:
                    return
                last_error: Exception | None = None
                for attempt in range(4):
                    try:
                        async with factory() as session:
                            repo = ResourceRepository(session)
                            digest = prehashed.get(str(source)) if prehashed else None
                            await self._ingest_one(
                                repo, job, type_, layout, source,
                                digest=digest, auto_scrape=auto_scrape,
                                timeline_visible=timeline_visible,
                                map_visible=map_visible,
                                category_ids=category_ids,
                                tag_names=tag_names,
                            )
                        last_error = None
                        break
                    except OperationalError as exc:
                        last_error = exc
                        await asyncio.sleep(0.05 * (attempt + 1))
                if last_error is not None:
                    logger.warning("导入写库重试耗尽 %s: %s", source, last_error)
                    job.skipped_error += 1
                job.done += 1
                await asyncio.sleep(0)

        await run_batch(candidates, one)

    async def _run_series(
        self,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        importer,
        source_kind: str,
        paths: list[str],
        confirmed: ConfirmedImport | None,
        organization: ImportOrganization,
    ) -> None:
        """一目录一部作品。"""
        root = Path(confirmed.root if confirmed else paths[0])
        videos = [] if confirmed else await asyncio.to_thread(importer.collect, source_kind, [root])
        job.total = 1
        job.phase = "hash"
        args = (job, type_, layout, root, videos, organization)
        if self._session_factory is not None:
            for attempt in range(4):
                try:
                    async with self._session_factory() as session:
                        await self._ingest_series(ResourceRepository(session), *args, confirmed=confirmed)
                    break
                except OperationalError as exc:
                    if attempt == 3:
                        logger.warning("系列导入写库重试耗尽 %s: %s", root, exc)
                        job.skipped_error += 1
                    else:
                        await asyncio.sleep(0.05 * (attempt + 1))
        elif self._resources is not None:
            await self._ingest_series(self._resources, *args, confirmed=confirmed)
        else:
            raise RuntimeError("ImportService needs resources or session_factory")
        job.done = 1

    async def _discard_failed(
        self, resources: ResourceRepository, package: ResourcePackage,
    ) -> None:
        """失败清理：回滚未提交的行，删掉暂存/正式包目录。"""
        try:
            await resources.rollback()
        finally:
            await asyncio.to_thread(self._ops.remove_tree, package.root)

    async def _ingest_one(
        self,
        resources: ResourceRepository,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        source: Path,
        *,
        digest: str | None = None,
        auto_scrape: bool = True,
        timeline_visible: bool | None = None,
        map_visible: bool | None = None,
        category_ids: list[int] | None = None,
        tag_names: list[str] | None = None,
    ) -> None:
        """单文件落库流程，实现见 import_single.ingest_one。"""
        from app.library.application.import_single import ingest_one

        await ingest_one(
            self, resources, job, type_, layout, source,
            digest=digest, auto_scrape=auto_scrape,
            timeline_visible=timeline_visible,
            map_visible=map_visible,
            category_ids=category_ids,
            tag_names=tag_names,
            # 这些名字在 import_service 上可被调用方/测试 patch，调用时从本模块取。
            apply_cover=apply_ingest_cover,
            register_thumbnail=try_register_thumbnail,
            suggest_after_ingest=suggest_after_ingest,
            integrity_error=IntegrityError,
        )

    async def plan_series(
        self,
        resources: ResourceRepository,
        root: Path,
        videos: list[Path],
    ) -> ExplainedPlan:
        """AI 开启时由模型主导季/集/特典拆分；不可用或结果不合法则退回规则。

        仓储必须用调用方传进来的这个：有的导入路径 `self._resources` 是 None。
        """
        from app.library.application.import_series import plan_series as _plan_series

        return await _plan_series(resources, root, videos)

    async def _ingest_series(
        self,
        resources: ResourceRepository,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        root: Path,
        videos: list[Path],
        organization: ImportOrganization,
        *,
        auto_scrape: bool = True,
        confirmed: ConfirmedImport | None = None,
    ) -> None:
        """系列整目录落库流程，实现见 import_series.ingest_series。"""
        from app.library.application.import_series import ingest_series

        await ingest_series(
            self, resources, job, type_, layout, root, videos, organization,
            auto_scrape=auto_scrape, confirmed=confirmed,
            # 可被 patch 的依赖：调用时从 import_service 模块全局解析。
            title_for=ai_title_for,
            apply_cover=apply_ingest_cover,
            register_thumbnail=try_register_thumbnail,
            suggest_after_ingest=suggest_after_ingest,
            integrity_error=IntegrityError,
        )

    async def _run_package(
        self,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        paths: list[str],
        storage: StorageKind,
    ) -> None:
        """一目录一部作品。"""
        root = Path(paths[0])
        job.total = 1
        job.phase = "hash"
        if self._session_factory is not None:
            last_error: Exception | None = None
            for attempt in range(4):
                try:
                    async with self._session_factory() as session:
                        repo = ResourceRepository(session)
                        await self._ingest_package(repo, job, type_, layout, root, storage)
                    last_error = None
                    break
                except OperationalError as exc:
                    last_error = exc
                    await asyncio.sleep(0.05 * (attempt + 1))
            if last_error is not None:
                logger.warning("包导入写库重试耗尽 %s: %s", root, last_error)
                job.skipped_error += 1
            job.done = 1
            return
        if self._resources is None:
            raise RuntimeError("ImportService needs resources or session_factory")
        await self._ingest_package(self._resources, job, type_, layout, root, storage)
        job.done = 1

    async def _ingest_package(
        self,
        resources: ResourceRepository,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        root: Path,
        storage: StorageKind,
    ) -> None:
        """整包分派流程，实现见 import_package.ingest_package。"""
        from app.library.application.import_package import ingest_package

        await ingest_package(self, resources, job, type_, layout, root, storage)

    async def _ingest_game(
        self,
        resources: ResourceRepository,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        root: Path,
        storage: StorageKind,
    ) -> None:
        """游戏整包落库流程，实现见 import_package.ingest_game。"""
        from app.library.application.import_package import ingest_game

        await ingest_game(
            self, resources, job, type_, layout, root, storage,
            # 可被 patch 的依赖：调用时从 import_service 模块全局解析。
            launch_finder=find_launch,
            apply_cover=apply_ingest_cover,
            register_thumbnail=try_register_thumbnail,
            integrity_error=IntegrityError,
        )
