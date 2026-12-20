"""系列导入：结构规划（AI 优先、规则兜底）与整目录落库流程。

从 import_service 拆出；`plan_series` 是 `ImportService.plan_series` 的实现，
`ingest_series` 负责忽略规则、逐文件哈希/校验/复制/probe、短写事务与季集/特典树、
封面/缩略图/建议/字幕/剧集封面/刮削收尾。可 patch 的依赖由调用方注入。
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path
from typing import Any

from app.library.application.av_import import apply_av_import
from app.library.application.confirmed_import import (
    ChangedImportSource,
    ConfirmedImport,
    reject_plan_conflict,
    verify_digest,
    verify_source,
)
from app.library.application.import_progress import advance, copy_reporter, report_hash
from app.library.application.import_rules import load_rules
from app.library.application.ingest.fingerprint import hash_file
from app.library.application.ingest.organization import ImportOrganization
from app.library.application.media_probe import ProbeFields
from app.library.application.packages import ResourcePackage
from app.library.application.packages.layouts import PackageLayout
from app.library.application.probe_fields import probe_file_fields
from app.library.application.series_plan import PlannedItem, explain_series_plan
from app.library.application.series_title import season_search_title
from app.library.domain.media_types import (
    FILE_ROLE_EPISODE,
    FILE_ROLE_EXTRA,
    FILE_ROLE_PRIMARY,
)
from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
    StorageKind,
)
from app.shared.log import logger


async def plan_series(
    resources: Any,
    root: Path,
    videos: list[Path],
) -> Any:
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


async def ingest_series(
    service: Any,
    resources: Any,
    job: Any,
    type_: ResourceType,
    layout: PackageLayout,
    root: Path,
    videos: list[Path],
    organization: ImportOrganization,
    *,
    title_for: Any,
    apply_cover: Any,
    register_thumbnail: Any,
    suggest_after_ingest: Any,
    integrity_error: type[BaseException],
    auto_scrape: bool = True,
    confirmed: ConfirmedImport | None = None,
) -> None:
    if confirmed:
        explained = confirmed.explained
    else:
        rules = await load_rules(resources._session)
        ignored = await asyncio.to_thread(rules.classify, videos, root)
        explained = await service.plan_series(
            resources, root, [p for p in videos if p not in ignored]
        )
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

    # 先复制+探测（写事务之外），失败只需删暂存目录；写库只剩一次短事务。
    package = ResourcePackage(
        service._store_root,
        type_,
        0,
        service._ops,
        cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
        staging=True,
        storage_mode=service._storage_mode,
    )
    staging_root = package.root.resolve()
    prepared: list[tuple[PlannedItem, str, int, str, Path, ProbeFields]] = []
    copied_bytes = 0
    bytes_total = sum(size for _, _, size in hashes) or 1
    try:
        job.phase = "copy"
        for index, (item, digest, size) in enumerate(hashes):
            report = copy_reporter(
                job, explained.message, index, len(hashes), copied_bytes, bytes_total
            )
            dest = await asyncio.to_thread(package.put_relative, item.src, item.dest_rel, report)
            copied_bytes += size
            job.phase = "probe"
            probed = await asyncio.to_thread(service._probe, type_, dest)
            if index == 0:
                role = FILE_ROLE_PRIMARY
            elif item.kind == "extra":
                role = FILE_ROLE_EXTRA
            else:
                role = FILE_ROLE_EPISODE
            prepared.append((item, digest, size, role, dest, probed))
        await verify_source(confirmed, job)
        resource = await resources.create(
            Resource(
                type=type_,
                title=confirmed.title if confirmed else await title_for(root, resources),
                status=ResourceStatus.ACTIVE,
                storage_kind=StorageKind.OWNED,
                extra={"importSourcePath": str(root)},
            ),
            commit=False,
        )
        assert resource.id is not None
        if type_ is ResourceType.AV:
            await apply_av_import(resource, root, resources)
        package.promote(resource.id)
        season_ids: dict[int, int] = {}
        role_paths: dict[str, Path] = {}
        episode_files: list[tuple[int, int, Path, float | None]] = []
        episode_sources: dict[Path, Path] = {}
        for index, (item, digest, size, role, staged_dest, probed) in enumerate(prepared):
            dest = package.root / staged_dest.relative_to(staging_root)
            file_row = await resources.add_file(
                resource.id,
                path=str(dest),
                sha256=digest,
                size=size,
                format_=dest.suffix.lower().lstrip("."),
                role=role,
                **probe_file_fields(probed),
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
        await resources.commit()
    except ChangedImportSource:
        await service._discard_failed(resources, package)
        raise
    except integrity_error:
        await service._discard_failed(resources, package)
        job.skipped_duplicate += 1
        return
    except OSError as exc:
        await service._discard_failed(resources, package)
        logger.warning("系列导入跳过 %s: %s", root, exc)
        job.skipped_error += 1
        return
    except BaseException:
        await service._discard_failed(resources, package)
        raise
    job.imported += 1
    job.phase = "cover"
    first_ep = min(episode_files, default=None)
    await apply_cover(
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
    await register_thumbnail(resources, resource.id, package, type_, role_paths)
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
