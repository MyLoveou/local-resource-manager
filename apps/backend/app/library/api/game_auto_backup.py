"""游戏会话结束（进程退出）后 / 运行中定时的自动存档备份触发决策。

只决定「此刻该不该为某游戏提交一个 auto 备份任务」，真正的打包/轮转/进度/取消复用
`game_backup_jobs.submit_backup`。所有进行中的备份/恢复任务都会让自动触发跳过。
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api import game_backup_jobs
from app.library.api.game_saves import _VERSION, game_config_for_session
from app.library.api.game_sessions import active_resource_ids
from app.shared.config import settings
from app.shared.log import logger
from app.settings.application.service import get_view

# 每个资源上次「定时备份」尝试的 wall time（含失败）；成功时 zip mtime 会更新。
_LAST_INTERVAL_ATTEMPT: dict[int, float] = {}


def reset_interval_attempts() -> None:
    _LAST_INTERVAL_ATTEMPT.clear()


def _backup_directory(backup_root: str, resource_id: int) -> Path:
    return Path(backup_root).resolve() / "game-saves" / str(resource_id)


def _latest_auto_mtime(directory: Path) -> float | None:
    """目录里最新 `auto-*.zip` 的 mtime（launch/exit/interval 都算）。"""
    latest: float | None = None
    try:
        items = list(directory.glob("auto-*.zip"))
    except OSError:
        return None
    for item in items:
        try:
            if not item.is_file():
                continue
            stamp = item.stat().st_mtime
        except OSError:
            continue
        if latest is None or stamp > latest:
            latest = stamp
    return latest


async def _game_config(session: AsyncSession, resource_id: int):
    return await game_config_for_session(session, resource_id)


async def auto_backup_after_exit(factory, resource_ids: Iterable[int]) -> list[str]:
    """对刚被 monitor 关闭会话的游戏，各提交一次 `auto-exit-*` 备份（autoBackup 开启时）。"""
    started: list[str] = []
    for resource_id in dict.fromkeys(int(item) for item in resource_ids):
        _LAST_INTERVAL_ATTEMPT.pop(resource_id, None)
        try:
            async with factory() as session:
                config = await _game_config(session, resource_id)
                if config is None or not config.auto_backup:
                    continue
                view = await get_view(session, settings.db_path, _VERSION)
                directory = _backup_directory(view.system.backup_dir, resource_id)
                keep = int(view.system.game_backup_keep)
                save_paths = list(config.save_paths)
            job = game_backup_jobs.submit_backup(
                resource_id=resource_id,
                save_paths=save_paths,
                directory=directory,
                trigger="exit",
                keep=keep,
            )
        except game_backup_jobs.GameJobConflict:
            logger.info("游戏 %s 已有备份/恢复任务，跳过退出后自动备份", resource_id)
            continue
        except Exception:  # noqa: BLE001 - 触发失败不能打断 monitor
            logger.exception("创建退出后自动备份任务失败（资源 %s）", resource_id)
            continue
        started.append(job.id)
        logger.info("已创建退出后自动备份任务 job=%s resource=%s", job.id, resource_id)
    return started


async def auto_backup_interval_tick(factory, *, now: float | None = None) -> list[str]:
    """运行中定时备份：每个进行中会话且 autoBackup 的游戏，每 N 分钟最多一次。"""
    current = time.time() if now is None else now
    started: list[str] = []
    async with factory() as session:
        active_ids = await active_resource_ids(session)
        if not active_ids:
            return []
        view = await get_view(session, settings.db_path, _VERSION)
        interval = int(view.system.game_backup_interval_minutes)
        if interval <= 0:
            return []
        keep = int(view.system.game_backup_keep)
        for raw_id in active_ids:
            resource_id = int(raw_id)
            config = await _game_config(session, resource_id)
            if config is None or not config.auto_backup:
                continue
            directory = _backup_directory(view.system.backup_dir, resource_id)
            latest = _latest_auto_mtime(directory)
            last = _LAST_INTERVAL_ATTEMPT.get(resource_id)
            if latest is not None and (last is None or latest > last):
                last = latest
            if last is not None and current - last < interval * 60:
                continue
            try:
                job = game_backup_jobs.submit_backup(
                    resource_id=resource_id,
                    save_paths=list(config.save_paths),
                    directory=directory,
                    trigger="interval",
                    keep=keep,
                )
            except game_backup_jobs.GameJobConflict:
                continue
            _LAST_INTERVAL_ATTEMPT[resource_id] = current
            started.append(job.id)
            logger.info(
                "已创建定时自动备份任务 job=%s resource=%s interval=%smin",
                job.id,
                resource_id,
                interval,
            )
    return started
