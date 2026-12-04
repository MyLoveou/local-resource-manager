"""暂存待删除的资源包，以数据库事务的结果决定恢复或清理。"""

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING

from app.library.application.packages.resource_package import PURGE_STAGE_PREFIX, ResourcePackage
from app.library.domain.models import ResourceType
from app.shared.errors import InvalidStateError
from app.shared.fs.file_ops import FileOps
from app.shared.log import logger

if TYPE_CHECKING:
    from app.library.infrastructure.repositories import ResourceRepository


def _stage(ops: FileOps, root: Path, staged: Path) -> None:
    if root.exists():
        if staged.exists():
            raise OSError(f"purge staging already exists for {root}")
        ops.rename(root, staged)


def _restore(ops: FileOps, root: Path, staged: Path) -> None:
    if staged.exists():
        if root.exists():
            raise OSError(f"cannot restore staged package over {root}")
        ops.rename(staged, root)


async def purge_package(
    resources: "ResourceRepository", ops: FileOps, package: ResourcePackage, resource_id: int
) -> bool:
    deleted = False
    try:
        deleted = await resources.delete_trashed_row(resource_id)
        if not deleted:
            if await resources.get(resource_id) is not None:
                raise InvalidStateError("resource is not trashed")
            await resources.rollback()
            return False
        stage = asyncio.create_task(asyncio.to_thread(_stage, ops, package.root, package.purge_root))
        try:
            await asyncio.shield(stage)
        except asyncio.CancelledError:
            await asyncio.gather(stage, return_exceptions=True)
            raise
        await resources.commit()
    except BaseException:
        try:
            await resources.rollback()
            if deleted and await resources.get(resource_id) is not None:
                await asyncio.to_thread(_restore, ops, package.root, package.purge_root)
        except Exception:
            logger.exception("恢复待删除资源包失败 resource=%s", resource_id)
        raise

    try:
        await asyncio.to_thread(ops.remove_tree, package.purge_root)
    except OSError:
        logger.exception("清理暂存资源包失败，启动时重试 resource=%s", resource_id)
    return True


async def recover_pending_purges(resources: "ResourceRepository", store_root: Path) -> None:
    ops = FileOps()
    for type_ in ResourceType:
        staged_paths = await asyncio.to_thread(
            lambda: list((store_root / type_.value).glob(f"{PURGE_STAGE_PREFIX}*"))
        )
        for staged in staged_paths:
            suffix = staged.name.removeprefix(PURGE_STAGE_PREFIX)
            if len(suffix) > 19 or not suffix.isascii() or not suffix.isdecimal() or suffix.startswith("0"):
                continue
            resource_id = int(suffix)
            if resource_id > 2**63 - 1:
                continue
            resource = await resources.get(resource_id)
            try:
                if resource is None:
                    await asyncio.to_thread(ops.remove_tree, staged)
                elif resource.type == type_:
                    await asyncio.to_thread(_restore, ops, staged.with_name(suffix), staged)
            except OSError:
                logger.exception("处理暂存资源包失败 path=%s", staged)
