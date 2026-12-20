"""整包/游戏导入流程（从 import_service 拆出）。

`ingest_package` 按类型档案分派：漫画图片页走 ingest_comic，其余交给游戏流程
（启动项发现、整树/索引存储、引擎识别与配置、封面/缩略图收尾）。
可 patch 的依赖由调用方注入，保持 `import_service` 上的既有 patch 点。
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from app.library.application.game_import import autoconfigure_game
from app.library.application.ingest.comic_import import ingest_comic
from app.library.application.ingest.fingerprint import hash_file
from app.library.application.ingest.placement import copy_tree_filtered, normalize_path
from app.library.application.packages import ResourcePackage
from app.library.application.packages.layouts import PackageLayout
from app.library.application.series_title import title_from_path
from app.library.domain.media_types import FILE_ROLE_LAUNCH, FILE_ROLE_PRIMARY
from app.library.domain.models import (
    Resource,
    ResourceStatus,
    ResourceType,
    StorageKind,
)
from app.library.domain.type_profile import profile_for
from app.shared.log import logger


async def ingest_package(
    service: Any,
    resources: Any,
    job: Any,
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
        await ingest_comic(
            resources,
            job,
            type_,
            layout,
            root,
            store_root=service._store_root,
            ops=service._ops,
            storage_mode=service._storage_mode,
        )
        return
    await service._ingest_game(resources, job, type_, layout, root, storage)


async def ingest_game(
    service: Any,
    resources: Any,
    job: Any,
    type_: ResourceType,
    layout: PackageLayout,
    root: Path,
    storage: StorageKind,
    *,
    launch_finder: Any,
    apply_cover: Any,
    register_thumbnail: Any,
    integrity_error: type[BaseException],
) -> None:
    launch_src = await asyncio.to_thread(launch_finder, root)
    digest: str | None = None
    size: int | None = None
    if launch_src is not None:
        try:
            digest, size = await asyncio.to_thread(hash_file, launch_src)
        except OSError as exc:
            await resources.rollback()
            logger.warning("游戏导入跳过 %s: %s", root, exc)
            job.skipped_error += 1
            return
        indexed_path = normalize_path(launch_src)
        if storage == StorageKind.INDEXED and await resources.file_exists_by_path(indexed_path):
            job.skipped_duplicate += 1
            return
        if digest and await resources.file_exists_by_sha256(digest):
            job.skipped_duplicate += 1
            return
    detection = None
    if type_ == ResourceType.GAME:
        # 引擎识别要遍历安装目录，必须在写事务外完成。
        from app.library.application.game_detect import detect_game

        try:
            detection = await asyncio.to_thread(detect_game, root)
        except OSError:
            detection = None
    package = ResourcePackage(
        service._store_root,
        type_,
        0,
        service._ops,
        cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
        staging=True,
        storage_mode=service._storage_mode,
    )
    try:
        job.phase = "copy"
        if storage == StorageKind.OWNED:
            # 整树复制（最慢的一段）不持有写事务。
            await asyncio.to_thread(copy_tree_filtered, service._ops, root, package.root)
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
        package.promote(resource.id)
        role_paths: dict[str, Path] = {}
        launch_store: Path | None = None
        if launch_src is not None:
            if storage == StorageKind.OWNED:
                launch_store = package.root / launch_src.relative_to(root)
            else:
                launch_store = launch_src
        if type_ == ResourceType.GAME:
            auto_root = package.root if storage == StorageKind.OWNED else root.resolve()
            auto = await asyncio.to_thread(
                autoconfigure_game, root, auto_root, launch_store, detection=detection
            )
            resource.extra = {**auto, "importSourcePath": str(root.resolve())}
            # 之前这里只改内存对象，行不会更新；显式写回。
            await resources.update(resource.id, resource, commit=False)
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
    except integrity_error:
        await service._discard_failed(resources, package)
        job.skipped_duplicate += 1
        return
    except OSError as exc:
        await service._discard_failed(resources, package)
        logger.warning("游戏导入跳过 %s: %s", root, exc)
        job.skipped_error += 1
        return
    except BaseException:
        await service._discard_failed(resources, package)
        raise
    job.imported += 1
    job.phase = "cover"
    await apply_cover(
        resources,
        resource,
        package,
        type_,
        role_paths=role_paths,
        source_root=root,
        launch_path=launch_store,
    )
    job.phase = "thumb"
    await register_thumbnail(resources, resource.id, package, type_, role_paths)
