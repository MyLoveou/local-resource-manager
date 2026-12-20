"""漫画包导入：目录、单图与压缩包拆页。"""

from __future__ import annotations

import asyncio
import shutil
import tempfile
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.library.application.covers import apply_ingest_cover
from app.library.application.ingest.comic_archive import (
    archive_page_names,
    extract_comic_archive,
    is_comic_archive,
    read_page_manifest,
)
from app.library.application.ingest.fingerprint import hash_file
from app.library.application.ingest.placement import comic_pages
from app.library.application.packages import ResourcePackage
from app.library.application.packages.layouts import PackageLayout
from app.library.application.series_title import title_from_path
from app.library.application.thumbnails import try_register_thumbnail
from app.library.domain.media_types import FILE_ROLE_PAGE, FILE_ROLE_PRIMARY
from app.library.domain.models import Resource, ResourceStatus, ResourceType, StorageKind
from app.library.infrastructure.import_job_store import ImportJobState
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.fs.file_ops import FileOps
from app.shared.log import logger


def recover_comic_source_names(root: Path) -> list[str] | None:
    """从仍可读的导入源恢复页原始相对名（旧库没有 comic_page_sources 时用）。"""
    try:
        if root.is_dir():
            pages = comic_pages(root)
            return [page.relative_to(root).as_posix() for page in pages] or None
        if is_comic_archive(root):
            return archive_page_names(root) or None
        if root.is_file():
            return [root.name]
    except OSError:
        return None
    return None


async def ingest_comic(
    resources: ResourceRepository,
    job: ImportJobState,
    type_: ResourceType,
    layout: PackageLayout,
    root: Path,
    *,
    store_root: Path,
    ops: FileOps,
    storage_mode: str = "copy",
) -> None:
    archive_dir: Path | None = None
    try:
        if is_comic_archive(root):
            archive_dir = Path(tempfile.mkdtemp(prefix="sm-comic-"))
            pages = await asyncio.to_thread(extract_comic_archive, root, archive_dir)
            source_names = await asyncio.to_thread(read_page_manifest, archive_dir)
        elif root.is_file():
            pages = [root]
            source_names = [root.name]
        else:
            pages = await asyncio.to_thread(comic_pages, root)
            source_names = [page.relative_to(root).as_posix() for page in pages]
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
        # 复制页面（写事务之外）→ 一次短事务写资源与文件行（F3）。
        package = ResourcePackage(
            store_root,
            type_,
            0,
            ops,
            cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
            staging=True,
            storage_mode=storage_mode,
        )
        staging_root = package.root.resolve()
        prepared: list[tuple[Path, int]] = []
        try:
            job.phase = "copy"
            for index, src in enumerate(pages):
                rel = f"pages/{index + 1:03d}{src.suffix.lower()}"
                dest = await asyncio.to_thread(package.put_relative, src, rel)
                page_size = size
                if index != 0:
                    page_size = await asyncio.to_thread(lambda p=dest: p.stat().st_size)
                prepared.append((dest, page_size))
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
            package.promote(resource.id)
            role_paths: dict[str, Path] = {}
            for index, (staged_dest, page_size) in enumerate(prepared):
                dest = package.root / staged_dest.relative_to(staging_root)
                role = FILE_ROLE_PRIMARY if index == 0 else FILE_ROLE_PAGE
                if index == 0:
                    role_paths[FILE_ROLE_PRIMARY] = dest
                await resources.add_file(
                    resource.id,
                    path=str(dest),
                    sha256=digest if index == 0 else None,
                    size=page_size,
                    format_=dest.suffix.lower().lstrip("."),
                    role=role,
                    commit=False,
                )
            if source_names is not None and len(source_names) == len(prepared):
                for index, name in enumerate(source_names):
                    await resources.session.execute(
                        text(
                            'INSERT OR REPLACE INTO comic_page_sources '
                            '(resource_id, page_index, name) VALUES (:rid, :index, :name)'
                        ),
                        {'rid': resource.id, 'index': index, 'name': name},
                    )
            await resources.commit()
        except IntegrityError:
            await resources.rollback()
            await asyncio.to_thread(ops.remove_tree, package.root)
            job.skipped_duplicate += 1
            return
        except OSError as exc:
            await resources.rollback()
            await asyncio.to_thread(ops.remove_tree, package.root)
            logger.warning("漫画导入跳过 %s: %s", root, exc)
            job.skipped_error += 1
            return
        except BaseException:
            await resources.rollback()
            await asyncio.to_thread(ops.remove_tree, package.root)
            raise
        job.imported += 1
        job.phase = "cover"
        await apply_ingest_cover(
            resources,
            resource,
            package,
            type_,
            role_paths=role_paths,
            source_root=root,
        )
        job.phase = "thumb"
        await try_register_thumbnail(resources, resource.id, package, type_, role_paths)
    except OSError as exc:
        logger.warning("漫画导入跳过 %s: %s", root, exc)
        job.skipped_error += 1
    finally:
        if archive_dir is not None:
            await asyncio.to_thread(shutil.rmtree, archive_dir, True)
