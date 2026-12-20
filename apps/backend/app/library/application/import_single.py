"""单文件导入的单条落库流程（从 import_service 拆出）。

职责：哈希/去重 → 暂存复制 → probe → 短写事务（建资源、写 files、建组织）
→ 提交后的封面/缩略图/建议/刮削入队。可被测试替换的依赖由调用方注入，
以保留 `import_service` 模块上的 patch 点。
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from app.library.application.ingest.fingerprint import hash_file
from app.library.application.ingest.organization import ImportOrganization
from app.library.application.audio_tags import AudioTags
from app.library.application.media_probe import ProbeFields
from app.library.application.packages import ResourcePackage
from app.library.application.probe_fields import probe_file_fields
from app.library.application.video_naming import (
    ParsedVideoName,
    load_parse_settings,
    parse_video_name,
)
from app.library.domain.media_types import FILE_ROLE_PRIMARY
from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
    StorageKind,
)
from app.library.domain.type_profile import SINGLE_VIDEO_TYPES
from app.shared.log import logger


async def ingest_one(
    service: Any,
    resources: Any,
    job: Any,
    type_: ResourceType,
    layout: Any,
    source: Path,
    *,
    apply_cover: Any,
    register_thumbnail: Any,
    suggest_after_ingest: Any,
    integrity_error: type[BaseException],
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
    # 先复制到暂存目录并完成 ffprobe，写库事务只包住建行/改名的短片段（F3）。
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
    video_duration: float | None = None
    audio_tags: AudioTags | None = None
    try:
        job.phase = "copy"
        staged_paths = await asyncio.to_thread(layout.place_primary, package, source)
        probed_by_role: dict[str, ProbeFields] = {}
        sizes: dict[str, int] = {}
        for role, dest in staged_paths.items():
            probed = ProbeFields()
            if role == FILE_ROLE_PRIMARY:
                job.phase = "probe"
                probed = await asyncio.to_thread(service._probe, type_, dest)
                video_duration = probed.duration
                if type_ == ResourceType.AUDIO and probed.audio_tags is not None:
                    audio_tags = probed.audio_tags
                    if audio_tags.title:
                        title = audio_tags.title
                    if audio_tags.album_artist or audio_tags.artist:
                        author = audio_tags.album_artist or audio_tags.artist
            probed_by_role[role] = probed
            sizes[role] = (
                size if role == FILE_ROLE_PRIMARY
                else (await asyncio.to_thread(dest.stat)).st_size
            )
        # 短写事务：建资源 → 暂存目录改名为正式包目录 → 写文件行，一次提交。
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
        package.promote(resource.id)
        role_paths = {
            role: package.root / dest.relative_to(staging_root)
            for role, dest in staged_paths.items()
        }
        for role, dest in role_paths.items():
            await resources.add_file(
                resource.id,
                path=str(dest),
                sha256=digest if role == FILE_ROLE_PRIMARY else None,
                size=sizes[role],
                format_=dest.suffix.lower().lstrip("."),
                role=role,
                **probe_file_fields(probed_by_role[role]),
                commit=False,
            )
        if audio_tags is not None:
            # 与资源/文件同事务；失败会整条回滚，不留半套专辑关系。
            await resources.ingest_local_audio(
                resource.id, audio_tags, fallback_title=resource.title
            )
        cover = package.resolve_cover(role_paths)
        if type_ == ResourceType.IMAGE and cover is not None:
            resource.cover_path = f"/library/resources/{resource.id}/content"
            await resources.update(resource.id, resource, commit=False)
        await ImportOrganization(category_ids, tag_names).apply(resources, resource.id)
        await resources.commit()
    except integrity_error:
        await service._discard_failed(resources, package)
        job.skipped_duplicate += 1
        return
    except OSError as exc:
        await service._discard_failed(resources, package)
        logger.warning("导入跳过 %s: %s", source, exc)
        job.skipped_error += 1
        return
    except BaseException:
        # 未预期异常 / 取消：清理暂存目录并回滚，交给批次层中止整批。
        await service._discard_failed(resources, package)
        raise
    job.imported += 1
    job.phase = "cover"
    primary = role_paths.get(FILE_ROLE_PRIMARY)
    await apply_cover(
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
    await register_thumbnail(resources, resource.id, package, type_, role_paths)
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
