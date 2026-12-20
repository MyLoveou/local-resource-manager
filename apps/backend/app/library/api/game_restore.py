"""游戏存档备份的恢复与删除。"""

from __future__ import annotations

import asyncio
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.game_backup_job_models import GameBackupJobOut, GameJobConflict
from app.library.api.game_saves import (
    _backup_dir,
    _backup_out,
    _config_out,
    _discard_backup,
    _game,
    _zip_paths,
)
from app.library.api.game_sessions import has_active_session
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.db import get_session
from app.shared.models import ApiModel

router = APIRouter(tags=["library-games"])

_MAX_FILES = 20_000
_MAX_BYTES = 2 * 1024 * 1024 * 1024


class GameRestoreResult(ApiModel):
    backup: str
    restored_files: int
    pre_restore_backup: str | None = None


class GameBackupDeleted(ApiModel):
    deleted: bool


def _backup_name(name: str) -> str:
    value = name.strip()
    if not value or Path(value).name != value or not value.lower().endswith(".zip"):
        raise HTTPException(status_code=422, detail="备份文件名不合法")
    return value


def _backup_file(directory: Path, name: str) -> Path:
    target = (directory / _backup_name(name)).resolve()
    if target.parent != directory.resolve():
        raise HTTPException(status_code=422, detail="备份文件不在当前游戏目录")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="备份不存在")
    return target


def _restore_archive(archive_path: Path, save_paths: list[str]) -> int:
    """事务化恢复（委托引擎）：staging 全成功才替换；签名/上限常量保持兼容旧调用与测试。"""
    from app.library.api.game_backup_engine import restore_archive_staged

    return restore_archive_staged(
        archive_path,
        save_paths,
        max_files=_MAX_FILES,
        max_bytes=_MAX_BYTES,
    )


@router.post(
    "/resources/{resource_id}/game-saves/{name}/restore",
    response_model=GameRestoreResult,
)
async def restore_game_save(
    resource_id: int,
    name: str,
    session: AsyncSession = Depends(get_session),
) -> GameRestoreResult:
    resources = ResourceRepository(session)
    resource = await _game(resources, resource_id)
    from app.library.api import game_backup_jobs

    game_backup_jobs.assert_no_active_job(resource_id)
    if await has_active_session(session, resource_id):
        raise HTTPException(status_code=409, detail="游戏正在运行，请先退出再恢复存档")
    config = _config_out(resource)
    if not config.save_paths:
        raise HTTPException(status_code=422, detail="请先配置存档目录")
    directory = await _backup_dir(session, resource_id)
    target = _backup_file(directory, name)

    pre_name: str | None = None
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    pre_target = directory / f"pre-restore-{stamp}.zip"
    try:
        count = await asyncio.to_thread(
            _zip_paths,
            config.save_paths,
            pre_target,
            resource_id=resource_id,
        )
    except OSError as exc:
        _discard_backup(pre_target)
        raise HTTPException(status_code=422, detail=f"覆盖前备份失败：{exc}") from exc
    if count:
        pre_name = pre_target.name
    else:
        _discard_backup(pre_target)

    try:
        restored = await asyncio.to_thread(_restore_archive, target, config.save_paths)
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        raise HTTPException(status_code=422, detail=f"恢复失败：{exc}") from exc
    if restored == 0:
        raise HTTPException(status_code=422, detail="备份中没有可恢复的存档文件")
    return GameRestoreResult(
        backup=target.name,
        restored_files=restored,
        pre_restore_backup=pre_name,
    )


@router.delete(
    "/resources/{resource_id}/game-saves/{name}",
    response_model=GameBackupDeleted,
)
async def delete_game_save(
    resource_id: int,
    name: str,
    session: AsyncSession = Depends(get_session),
) -> GameBackupDeleted:
    await _game(ResourceRepository(session), resource_id)
    from app.library.api import game_backup_jobs

    game_backup_jobs.assert_no_active_job(resource_id)
    directory = await _backup_dir(session, resource_id)
    target = _backup_file(directory, name)
    await asyncio.to_thread(target.unlink)
    return GameBackupDeleted(deleted=True)


@router.post(
    "/resources/{resource_id}/game-saves/{name}/restore-jobs",
    response_model=GameBackupJobOut,
)
async def start_game_restore_job(
    resource_id: int,
    name: str,
    session: AsyncSession = Depends(get_session),
) -> GameBackupJobOut:
    """异步恢复任务：立即返回任务快照；线程里先覆盖前备份，再 staging 事务化替换。"""
    from app.library.api import game_backup_jobs

    resource = await _game(ResourceRepository(session), resource_id)
    if await has_active_session(session, resource_id):
        raise HTTPException(status_code=409, detail="游戏正在运行，请先退出再恢复存档")
    config = _config_out(resource)
    if not config.save_paths:
        raise HTTPException(status_code=422, detail="请先配置存档目录")
    directory = await _backup_dir(session, resource_id)
    target = _backup_file(directory, name)
    try:
        return game_backup_jobs.submit_restore(
            resource_id=resource_id,
            save_paths=config.save_paths,
            directory=directory,
            archive_path=target,
        )
    except GameJobConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
