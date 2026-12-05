"""复制入库用例。"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.library.application.covers import apply_ingest_cover
from app.library.application.importers import importer_for
from app.library.application.ingest.fingerprint import hash_file
from app.library.application.ingest.organization import ImportOrganization
from app.library.application.ingest.placement import (
    comic_pages,
    copy_tree_filtered,
    find_launch,
    normalize_path,
)
from app.library.domain.type_profile import SINGLE_VIDEO_TYPES, ingest_kind, profile_for
from app.library.application.thumbnails import source_for_grid_thumbnail, try_register_thumbnail
from app.library.application.packages import ResourcePackage, layout_for
from app.library.application.packages.layouts import PackageLayout
from app.library.application.packages.resource_package import default_library_store
from app.library.application.media_probe import ProbeFields, probe_media
from app.library.application.series_plan import PlannedItem, explain_series_plan
from app.library.application.confirmed_import import ChangedImportSource, ConfirmedImport, reject_plan_conflict, verify_digest, verify_source
from app.library.application.import_progress import advance, copy_reporter, import_cpu_workers, report_hash
from app.library.application.series_title import ai_title_for, season_search_title, title_from_path
from app.library.application.smart_import.pipeline import suggest_after_ingest
from app.library.application.video_naming import ParsedVideoName, load_parse_settings, parse_video_name
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.config import settings
from app.shared.fs.file_ops import FileOps
from app.shared.log import logger
from app.library.domain.media_types import (
    FILE_ROLE_EPISODE,
    FILE_ROLE_EXTRA,
    FILE_ROLE_LAUNCH,
    FILE_ROLE_PAGE,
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
    ) -> None:
        self._resources = resources
        self._session_factory = session_factory
        self._store_root = store_root or default_library_store(settings.db_path)
        self._ops = file_ops or FileOps()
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
        if kind == "package" and source_kind != "file":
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

        await asyncio.gather(*(one(path) for path in candidates))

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
        try:
            if digest is not None:
                # 复用事件预计算的 sha256，只补一次 stat 拿大小（避免二次全量哈希）
                size = await asyncio.to_thread(os.path.getsize, source)
            else:
                digest, size = await asyncio.to_thread(hash_file, source)
        except OSError as exc:
            logger.warning("导入跳过 %s: %s", source, exc)
            job.skipped_error += 1
            return
        if await resources.file_exists_by_sha256(digest):
            job.skipped_duplicate += 1
            return
        extra = {"importSourcePath": str(source)}
        # 视频文件名元数据解析：bilidown 内置规则 + 用户自定义规则
        parsed_name: ParsedVideoName | None = None
        title = source.stem
        author: str | None = None
        if type_ in SINGLE_VIDEO_TYPES:
            parse_settings = await load_parse_settings(resources.session)
            parsed_name = parse_video_name(source.stem, list(parse_settings.rules))
            if parsed_name is not None:
                title = parsed_name.title or source.stem
                # EP 前缀轻增强（开关）：43. 标题
                if parse_settings.title_with_ep and parsed_name.ep is not None:
                    title = f"{parsed_name.ep:02d}. {title}"
                author = parsed_name.author
                if parsed_name.bv:
                    bili: dict[str, object] = {"bv": parsed_name.bv}
                    if parsed_name.ep is not None:
                        bili["ep"] = parsed_name.ep
                    extra["bilibili"] = bili
        package: ResourcePackage | None = None
        try:
            resource = await resources.create(
                Resource(
                    type=type_,
                    title=title,
                    author=author,
                    status=ResourceStatus.ACTIVE,
                    storage_kind=StorageKind.OWNED,
                    extra=extra,
                    timeline_visible=(
                        None if timeline_visible is None else bool(timeline_visible)
                    ),
                    map_visible=(
                        None if map_visible is None else bool(map_visible)
                    ),
                ),
                commit=False,
            )
            assert resource.id is not None
            package = ResourcePackage(
                self._store_root,
                type_,
                resource.id,
                self._ops,
                cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
            )
            job.phase = "copy"
            role_paths = await asyncio.to_thread(layout.place_primary, package, source)
            video_duration: float | None = None
            for role, dest in role_paths.items():
                probed = ProbeFields()
                if role == FILE_ROLE_PRIMARY:
                    probed = await asyncio.to_thread(self._probe, type_, dest)
                    video_duration = probed.duration
                file_size = size
                if role != FILE_ROLE_PRIMARY:
                    file_size = (await asyncio.to_thread(dest.stat)).st_size
                await resources.add_file(
                    resource.id,
                    path=str(dest),
                    sha256=digest if role == FILE_ROLE_PRIMARY else None,
                    size=file_size,
                    format_=dest.suffix.lower().lstrip("."),
                    role=role,
                    duration=probed.duration,
                    width=probed.width,
                    height=probed.height,
                    codec=probed.codec,
                    fps=probed.fps,
                    bitrate=probed.bitrate,
                    exif_taken_at=probed.exif_taken_at,
                    exif_lat=probed.exif_lat,
                    exif_lng=probed.exif_lng,
                    exif_camera=probed.exif_camera,
                    exif_lens=probed.exif_lens,
                    exif_iso=probed.exif_iso,
                    exif_aperture=probed.exif_aperture, exif_shutter=probed.exif_shutter,
                    icc_profile=probed.icc_profile, color_space=probed.color_space, dominant_color=probed.dominant_color,
                    commit=False,
                )
            cover = package.resolve_cover(role_paths)
            if type_ == ResourceType.IMAGE and cover is not None:
                resource.cover_path = f"/library/resources/{resource.id}/content"
                await resources.update(resource.id, resource, commit=False)
            await ImportOrganization(category_ids, tag_names).apply(resources, resource.id)
            await resources.commit()
            job.imported += 1
            job.phase = "cover"
            primary = role_paths.get(FILE_ROLE_PRIMARY)
            await apply_ingest_cover(
                resources,
                resource,
                package,
                type_,
                role_paths=role_paths,
                source_file=source,
                video_path=primary if type_ in SINGLE_VIDEO_TYPES else None,
                video_duration=video_duration if type_ in SINGLE_VIDEO_TYPES else None,
                audio_path=primary if type_ == ResourceType.AUDIO else None,
            )
            job.phase = "thumb"
            await try_register_thumbnail(resources, resource.id, package, type_, role_paths)
            await suggest_after_ingest(
                resources, job_id=getattr(job, "id", None), resource_id=resource.id,
                type_=type_, source_name=source.name, dir_name=source.parent.name,
            )
            job.phase = "index"
            if parsed_name is not None and parsed_name.bv:
                # 文件名带 BV：直接按 BV 获取元数据（监视与手动导入一致）
                from app.scrape.application.enqueue import enqueue_search_after_import

                await enqueue_search_after_import(
                    resources.session, resource.id, type_, query=parsed_name.bv
                )
            elif auto_scrape:
                from app.scrape.application.enqueue import enqueue_search_after_import

                await enqueue_search_after_import(resources.session, resource.id, type_)
        except IntegrityError:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            job.skipped_duplicate += 1
        except OSError as exc:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            logger.warning("导入跳过 %s: %s", source, exc)
            job.skipped_error += 1

    async def plan_series(
        self,
        resources: ResourceRepository,
        root: Path,
        videos: list[Path],
    ) -> ExplainedPlan:
        """AI 开启时由模型主导季/集/特典拆分；不可用或结果不合法则退回规则。

        仓储必须用调用方传进来的这个：有的导入路径 `self._resources` 是 None。
        """
        from app.library.application.series_plan_ai import plan_with_ai
        from app.library.application.smart_import.preferences import is_ai_enabled

        note = ""
        try:
            if await is_ai_enabled(resources._session):
                ai_plan = await plan_with_ai(root, videos)
                if ai_plan is not None:
                    return ai_plan
                note = "AI 结构未生效：模型不可用或结果不合法"
                logger.info("AI 结构不可用，退回规则拆分 root=%s", root.name)
            else:
                note = "AI 结构未启用（导入向导里未勾选）"
        except Exception as exc:  # noqa: BLE001 - 识别失败不得中断导入
            note = f"AI 结构未生效：{type(exc).__name__}"
            logger.warning("AI 结构拆分异常，退回规则: %s", exc)
        plan = explain_series_plan(root, videos)
        if not note:
            return plan
        # 把「为什么不是 AI 给的」带进任务详情，避免又一次静默退回
        return replace(plan, details=tuple(plan.details) + (note,))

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
        if confirmed:
            explained = confirmed.explained
        else:
            rules = await load_rules(resources._session)
            ignored = await asyncio.to_thread(rules.classify, videos, root)
            explained = await self.plan_series(resources, root, [p for p in videos if p not in ignored])
            if ignored:
                # 与预览一致：后台导入也要报告哪些文件因忽略规则被跳过。
                explained = replace(
                    explained,
                    details=(
                        *explained.details,
                        *(f'{p.relative_to(root)} · {reason}' for p, reason in ignored.items()),
                    ),
                )
        job.message = explained.message
        job.code = explained.code
        job.details = list(explained.details)
        if not explained.ok:
            logger.warning("系列目录无法自动识别 %s: %s", root, explained.code)
            job.skipped_error += 1
            return
        plan = list(explained.items)
        job.total = max(1, len(plan) * 3)
        job.phase = "hash"
        hashes: list[tuple[PlannedItem, str, int]] = []
        for item in plan:
            try:
                digest, size = await asyncio.to_thread(hash_file, item.src)
            except OSError as exc:
                await verify_source(confirmed, job)
                logger.warning("系列跳过文件 %s: %s", item.src, exc)
                job.skipped_error += 1
                return
            verify_digest(confirmed, job, item.src, digest)
            if await resources.file_exists_by_sha256(digest):
                reject_plan_conflict(confirmed, job, item.src)
                job.skipped_duplicate += 1
                return
            hashes.append((item, digest, size))
            job.done += 1
            report_hash(job, explained.message, len(hashes), len(plan))

        await verify_source(confirmed, job)
        package: ResourcePackage | None = None
        try:
            resource = await resources.create(
                Resource(
                    type=type_,
                    title=confirmed.title if confirmed else await ai_title_for(root, resources),
                    status=ResourceStatus.ACTIVE,
                    storage_kind=StorageKind.OWNED,
                    extra={"importSourcePath": str(root)},
                ),
                commit=False,
            )
            assert resource.id is not None
            package = ResourcePackage(
                self._store_root,
                type_,
                resource.id,
                self._ops,
                cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
            )
            job.phase = "copy"
            season_ids: dict[int, int] = {}
            role_paths: dict[str, Path] = {}
            episode_files: list[tuple[int, int, Path, float | None]] = []
            episode_sources: dict[Path, Path] = {}
            copied_bytes = 0
            bytes_total = sum(size for _, _, size in hashes) or 1
            for index, (item, digest, size) in enumerate(hashes):
                report = copy_reporter(job, explained.message, index, len(hashes), copied_bytes, bytes_total)
                dest = await asyncio.to_thread(package.put_relative, item.src, item.dest_rel, report)
                copied_bytes += size
                job.phase = "probe"
                probed = await asyncio.to_thread(self._probe, type_, dest)
                if index == 0:
                    role = FILE_ROLE_PRIMARY
                    role_paths[FILE_ROLE_PRIMARY] = dest
                elif item.kind == "extra":
                    role = FILE_ROLE_EXTRA
                else:
                    role = FILE_ROLE_EPISODE
                file_row = await resources.add_file(
                    resource.id,
                    path=str(dest),
                    sha256=digest,
                    size=size,
                    format_=dest.suffix.lower().lstrip("."),
                    role=role,
                    duration=probed.duration,
                    width=probed.width,
                    height=probed.height,
                    codec=probed.codec,
                    fps=probed.fps,
                    bitrate=probed.bitrate,
                    commit=False,
                )
                if item.kind == "episode":
                    assert item.episode is not None
                    season_id = season_ids.get(item.season)
                    if season_id is None:
                        season_row = await resources.add_season(
                            resource.id,
                            item.season,
                            title=season_search_title(root, item.src),
                            sort_index=item.season,
                            commit=False,
                        )
                        season_id = season_row.id
                        season_ids[item.season] = season_id
                    await resources.add_episode(
                        season_id,
                        file_row.id,
                        item.episode,
                        title=item.title,
                        sort_index=item.episode,
                        commit=False,
                    )
                    episode_files.append((item.season, item.episode, dest, probed.duration))
                    episode_sources[item.src] = dest
                else:
                    await resources.add_extra(
                        resource.id,
                        file_row.id,
                        title=item.title or item.src.stem,
                        sort_index=index,
                        commit=False,
                    )
            await organization.apply(resources, resource.id)
            await verify_source(confirmed, job)
            await resources.commit()
            job.imported += 1
            job.phase = "cover"
            first_ep = min(episode_files, default=None)
            await apply_ingest_cover(
                resources,
                resource,
                package,
                type_,
                role_paths=role_paths,
                source_root=root,
                episode_path=None if first_ep is None else first_ep[2],
                episode_duration=None if first_ep is None else first_ep[3],
            )
            job.phase = "thumb"
            await try_register_thumbnail(resources, resource.id, package, type_, role_paths)
            if not confirmed:
                await suggest_after_ingest(
                    resources, job_id=getattr(job, "id", None), resource_id=resource.id,
                    type_=type_, source_name=root.name, dir_name=root.name,
                )
            job.phase = "index"
            try:
                from app.library.application.series_assets import (
                    generate_episode_covers,
                    register_subtitles,
                )

                await register_subtitles(resources._session, resources, resource.id, root, episode_sources)
                job.phase = "cover"
                await generate_episode_covers(
                    resources._session, resources, resource.id, on_step=lambda: advance(job)
                )
                job.percent = 100.0
            except Exception as exc:  # noqa: BLE001 - 封面/字幕失败不影响导入
                logger.warning("系列封面/字幕生成失败 resource=%s: %s", resource.id, exc)
            if auto_scrape:
                from app.scrape.application.enqueue import enqueue_search_after_import

                await enqueue_search_after_import(resources._session, resource.id, type_)
        except ChangedImportSource:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            raise
        except IntegrityError:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            job.skipped_duplicate += 1
        except OSError as exc:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            logger.warning("系列导入跳过 %s: %s", root, exc)
            job.skipped_error += 1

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
        profile = profile_for(type_)
        if profile is None or profile.package_contents is None:
            job.skipped_error += 1
            return
        if profile.package_contents == "image_pages":
            await self._ingest_comic(resources, job, type_, layout, root)
            return
        await self._ingest_game(resources, job, type_, layout, root, storage)

    async def _ingest_comic(
        self,
        resources: ResourceRepository,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        root: Path,
    ) -> None:
        pages = await asyncio.to_thread(comic_pages, root)
        if not pages:
            job.skipped_error += 1
            return
        try:
            digest, size = await asyncio.to_thread(hash_file, pages[0])
        except OSError as exc:
            logger.warning("漫画导入跳过 %s: %s", root, exc)
            job.skipped_error += 1
            return
        if await resources.file_exists_by_sha256(digest):
            job.skipped_duplicate += 1
            return
        package: ResourcePackage | None = None
        try:
            resource = await resources.create(
                Resource(
                    type=type_,
                    title=title_from_path(root),
                    status=ResourceStatus.ACTIVE,
                    storage_kind=StorageKind.OWNED,
                    extra={"importSourcePath": str(root)},
                ),
                commit=False,
            )
            assert resource.id is not None
            package = ResourcePackage(
                self._store_root,
                type_,
                resource.id,
                self._ops,
                cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
            )
            job.phase = "copy"
            role_paths: dict[str, Path] = {}
            for index, src in enumerate(pages):
                rel = f"pages/{index + 1:03d}{src.suffix.lower()}"
                dest = await asyncio.to_thread(package.put_relative, src, rel)
                role = FILE_ROLE_PRIMARY if index == 0 else FILE_ROLE_PAGE
                if index == 0:
                    role_paths[FILE_ROLE_PRIMARY] = dest
                page_digest, page_size = (digest, size) if index == 0 else (None, None)
                if index != 0:
                    page_size = (await asyncio.to_thread(dest.stat)).st_size
                await resources.add_file(
                    resource.id,
                    path=str(dest),
                    sha256=page_digest,
                    size=page_size if page_size is not None else size,
                    format_=dest.suffix.lower().lstrip("."),
                    role=role,
                    commit=False,
                )
            await resources.commit()
            job.imported += 1
            job.phase = "cover"
            await apply_ingest_cover(
                resources, resource, package, type_, role_paths=role_paths, source_root=root
            )
            job.phase = "thumb"
            await try_register_thumbnail(resources, resource.id, package, type_, role_paths)
        except IntegrityError:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            job.skipped_duplicate += 1
        except OSError as exc:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            logger.warning("漫画导入跳过 %s: %s", root, exc)
            job.skipped_error += 1

    async def _ingest_game(
        self,
        resources: ResourceRepository,
        job: ImportJobState,
        type_: ResourceType,
        layout: PackageLayout,
        root: Path,
        storage: StorageKind,
    ) -> None:
        launch_src = await asyncio.to_thread(find_launch, root)
        package: ResourcePackage | None = None
        try:
            digest: str | None = None
            size: int | None = None
            launch_store: Path | None = None
            if launch_src is not None:
                digest, size = await asyncio.to_thread(hash_file, launch_src)
                indexed_path = normalize_path(launch_src)
                if storage == StorageKind.INDEXED and await resources.file_exists_by_path(indexed_path):
                    job.skipped_duplicate += 1
                    return
                if digest and await resources.file_exists_by_sha256(digest):
                    job.skipped_duplicate += 1
                    return
            resource = await resources.create(
                Resource(
                    type=type_,
                    title=title_from_path(root),
                    status=ResourceStatus.ACTIVE,
                    storage_kind=storage,
                    extra={"importSourcePath": str(root.resolve())},
                ),
                commit=False,
            )
            assert resource.id is not None
            package = ResourcePackage(
                self._store_root,
                type_,
                resource.id,
                self._ops,
                cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
            )
            job.phase = "copy"
            role_paths: dict[str, Path] = {}
            if storage == StorageKind.OWNED:
                await asyncio.to_thread(copy_tree_filtered, self._ops, root, package.root)
                if launch_src is not None:
                    launch_store = package.root / launch_src.relative_to(root)
            else:
                if launch_src is not None:
                    launch_store = launch_src
            if launch_store is not None:
                path_value = (
                    normalize_path(launch_store)
                    if storage == StorageKind.INDEXED
                    else str(launch_store)
                )
                await resources.add_file(
                    resource.id,
                    path=path_value,
                    sha256=digest,
                    size=size,
                    format_=launch_store.suffix.lower().lstrip("."),
                    role=FILE_ROLE_LAUNCH,
                    commit=False,
                )
                role_paths[FILE_ROLE_PRIMARY] = launch_store
            await resources.commit()
            job.imported += 1
            job.phase = "cover"
            await apply_ingest_cover(
                resources,
                resource,
                package,
                type_,
                role_paths=role_paths,
                source_root=root,
                launch_path=launch_store,
            )
            job.phase = "thumb"
            await try_register_thumbnail(resources, resource.id, package, type_, role_paths)
        except IntegrityError:
            await resources.rollback()
            if package is not None and storage == StorageKind.OWNED:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            elif package is not None and storage == StorageKind.INDEXED:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            job.skipped_duplicate += 1
        except OSError as exc:
            await resources.rollback()
            if package is not None:
                await asyncio.to_thread(self._ops.remove_tree, package.root)
            logger.warning("游戏导入跳过 %s: %s", root, exc)
            job.skipped_error += 1

