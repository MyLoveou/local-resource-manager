"""游戏存档备份/恢复的异步任务：内存注册表 + 后台线程执行（路由在 game_saves / game_restore）。

- 任务只在内存里（重启丢失历史），不新增数据库表/迁移。
- 每个任务一个 daemon 线程；进度字段在 `threading.RLock` 下更新，取消用 `threading.Event`。
- 同一资源同时最多一个活动任务；手动备份/恢复与自动备份（exit/interval）共用本注册表。
- 备份先写 `<name>.part`，成功后 rename 成最终 zip；失败/取消删半成品，列表不会出现半截 zip。
"""

from __future__ import annotations

import os
import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException

from app.library.api import game_restore as _restore_api
from app.library.api.game_backup_engine import (
    JobCancelled,
    restore_archive_staged,
    zip_paths_progress,
)
from app.library.api.game_backup_job_models import (
    GameBackupJobList,
    GameBackupJobOut,
    GameJobConflict,
)
from app.library.api.game_saves import (
    _discard_backup,
    _prune_auto_backups,
)
from app.shared.log import logger

_MAX_JOBS = 200
_ACTIVE_STATES = ("queued", "running")
_AUTO_TRIGGERS = ("exit", "interval")


@dataclass
class _Job:
    id: str
    resource_id: int
    kind: str
    trigger: str
    created_at: str
    state: str = "queued"
    phase: str = "queued"
    processed_files: int = 0
    total_files: int = 0
    processed_bytes: int = 0
    total_bytes: int = 0
    error: str | None = None
    cancel_requested: bool = False
    started_at: str | None = None
    finished_at: str | None = None
    backup: str | None = None
    restored_files: int = 0
    pre_restore_backup: str | None = None
    cancel: threading.Event = field(default_factory=threading.Event, repr=False, compare=False)


_LOCK = threading.RLock()
_JOBS: OrderedDict[str, _Job] = OrderedDict()


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _out(job: _Job) -> GameBackupJobOut:
    return GameBackupJobOut(
        id=job.id,
        resource_id=job.resource_id,
        kind=job.kind,
        trigger=job.trigger,
        state=job.state,
        phase=job.phase,
        processed_files=job.processed_files,
        total_files=job.total_files,
        processed_bytes=job.processed_bytes,
        total_bytes=job.total_bytes,
        error=job.error,
        cancel_requested=job.cancel_requested,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        backup=job.backup,
        restored_files=job.restored_files,
        pre_restore_backup=job.pre_restore_backup,
    )


def _active_for(resource_id: int) -> _Job | None:
    for job in _JOBS.values():
        if job.resource_id == resource_id and job.state in _ACTIVE_STATES:
            return job
    return None


def has_active_job(resource_id: int) -> bool:
    with _LOCK:
        return _active_for(resource_id) is not None


def assert_no_active_job(resource_id: int) -> None:
    """旧同步 API 与并发入口用：有活动任务时 409。"""
    if has_active_job(resource_id):
        raise HTTPException(
            status_code=409, detail="该游戏有进行中的备份或恢复任务，请等待完成或先取消"
        )


def _trim_locked() -> None:
    while len(_JOBS) > _MAX_JOBS:
        stale = next(
            (key for key, item in _JOBS.items() if item.state not in _ACTIVE_STATES), None
        )
        if stale is None:
            break
        _JOBS.pop(stale, None)


def _register(job: _Job) -> None:
    with _LOCK:
        if _active_for(job.resource_id) is not None:
            raise GameJobConflict("该游戏已有进行中的备份或恢复任务")
        _JOBS[job.id] = job
        _trim_locked()


def list_jobs(resource_id: int, limit: int = 20) -> list[GameBackupJobOut]:
    with _LOCK:
        items = [job for job in _JOBS.values() if job.resource_id == resource_id]
        return [_out(job) for job in reversed(items[-limit:])]


def get_job(job_id: str, resource_id: int | None = None) -> GameBackupJobOut | None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None or (resource_id is not None and job.resource_id != resource_id):
            return None
        return _out(job)


def request_cancel(job_id: str, resource_id: int) -> GameBackupJobOut | None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None or job.resource_id != resource_id:
            return None
        if job.state in _ACTIVE_STATES:
            job.cancel_requested = True
            job.cancel.set()
        return _out(job)


def clear_jobs() -> None:
    """测试隔离用：清空注册表（不终止已启动线程）。"""
    with _LOCK:
        _JOBS.clear()


def _update(job_id: str, **fields: object) -> None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return
        for key, value in fields.items():
            setattr(job, key, value)


def _cancel_event(job_id: str) -> threading.Event:
    with _LOCK:
        job = _JOBS.get(job_id)
        return job.cancel if job is not None else threading.Event()


def _part_path(target: Path) -> Path:
    return target.with_name(target.name + ".part")


def _progress(job_id: str, phase_map: dict[str, str] | None = None):
    def report(
        phase: str, files_done: int, files_total: int, bytes_done: int, bytes_total: int
    ) -> None:
        mapped = phase_map.get(phase, phase) if phase_map else phase
        _update(
            job_id,
            phase=mapped,
            processed_files=files_done,
            total_files=files_total,
            processed_bytes=bytes_done,
            total_bytes=bytes_total,
        )

    return report


def _run_backup(
    job_id: str,
    resource_id: int,
    save_paths: list[str],
    directory: Path,
    target: Path,
    trigger: str,
    keep: int,
) -> None:
    cancel = _cancel_event(job_id)
    _update(job_id, state="running", started_at=_now_iso(), phase="scanning")
    part = _part_path(target)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        count = zip_paths_progress(
            save_paths,
            part,
            resource_id=resource_id,
            progress=_progress(job_id),
            cancel=cancel,
        )
        if cancel.is_set():
            raise JobCancelled()
        if count == 0:
            raise ValueError("存档目录不存在或没有文件")
        os.replace(part, target)
        warning: str | None = None
        if trigger != "manual":
            try:
                _prune_auto_backups(directory, keep)
            except OSError as exc:
                warning = f"清理旧自动备份失败：{exc}"
                logger.warning("清理旧自动备份失败（资源 %s）：%s", resource_id, exc)
        _update(
            job_id,
            state="succeeded",
            phase="done",
            backup=target.name,
            error=warning,
            cancel_requested=cancel.is_set(),
            finished_at=_now_iso(),
        )
    except JobCancelled:
        _discard_backup(part)
        _update(
            job_id,
            state="cancelled",
            phase="done",
            cancel_requested=True,
            finished_at=_now_iso(),
        )
        logger.info("游戏存档备份已取消（资源 %s，%s）", resource_id, trigger)
    except Exception as exc:  # noqa: BLE001 - 任务线程必须把任何失败写成可见终态
        _discard_backup(part)
        logger.warning("游戏存档备份失败（资源 %s，%s）：%s", resource_id, trigger, exc)
        _update(
            job_id,
            state="failed",
            phase="done",
            error=str(exc) or exc.__class__.__name__,
            finished_at=_now_iso(),
        )


def _run_restore(
    job_id: str,
    resource_id: int,
    save_paths: list[str],
    directory: Path,
    archive_path: Path,
    archive_name: str,
    pre_target: Path,
) -> None:
    cancel = _cancel_event(job_id)
    _update(job_id, state="running", started_at=_now_iso(), phase="preparing")
    pre_part = _part_path(pre_target)
    pre_name: str | None = None
    stage = "覆盖前备份"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        count = zip_paths_progress(
            save_paths,
            pre_part,
            resource_id=resource_id,
            progress=_progress(
                job_id, {"scanning": "preparing", "archiving": "preparing", "done": "preparing"}
            ),
            cancel=cancel,
        )
        if cancel.is_set():
            raise JobCancelled()
        if count:
            os.replace(pre_part, pre_target)
            pre_name = pre_target.name
        else:
            _discard_backup(pre_part)
        _update(job_id, pre_restore_backup=pre_name)
        stage = "恢复"
        restored = restore_archive_staged(
            archive_path,
            save_paths,
            max_files=_restore_api._MAX_FILES,
            max_bytes=_restore_api._MAX_BYTES,
            progress=_progress(job_id),
            cancel=cancel,
        )
        if restored == 0:
            raise ValueError("备份中没有可恢复的存档文件")
        _update(
            job_id,
            state="succeeded",
            phase="done",
            backup=archive_name,
            restored_files=restored,
            pre_restore_backup=pre_name,
            cancel_requested=cancel.is_set(),
            finished_at=_now_iso(),
        )
    except JobCancelled:
        if pre_name is None:
            _discard_backup(pre_part)
        _update(
            job_id,
            state="cancelled",
            phase="done",
            cancel_requested=True,
            pre_restore_backup=pre_name,
            finished_at=_now_iso(),
        )
        logger.info("游戏存档恢复已取消（资源 %s）", resource_id)
    except Exception as exc:  # noqa: BLE001
        if pre_name is None:
            _discard_backup(pre_part)
        message = f"{stage}失败：{exc}"
        logger.warning("游戏存档恢复失败（资源 %s）：%s", resource_id, exc)
        _update(
            job_id,
            state="failed",
            phase="done",
            error=message,
            pre_restore_backup=pre_name,
            finished_at=_now_iso(),
        )


def submit_backup(
    *,
    resource_id: int,
    save_paths: list[str],
    directory: Path,
    trigger: str = "manual",
    keep: int = 20,
) -> GameBackupJobOut:
    """注册并启动一个备份任务；同名资源有活动任务时抛 `GameJobConflict`。"""
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    auto = trigger in _AUTO_TRIGGERS
    name = f"auto-{trigger}-{stamp}.zip" if auto else f"{stamp}.zip"
    job = _Job(
        id=uuid.uuid4().hex,
        resource_id=resource_id,
        kind="auto" if auto else "backup",
        trigger=trigger,
        created_at=_now_iso(),
    )
    _register(job)
    out = _out(job)
    thread = threading.Thread(
        target=_run_backup,
        args=(job.id, resource_id, list(save_paths), directory, directory / name, trigger, keep),
        name=f"game-backup-{job.id[:8]}",
        daemon=True,
    )
    thread.start()
    return out


def submit_restore(
    *,
    resource_id: int,
    save_paths: list[str],
    directory: Path,
    archive_path: Path,
) -> GameBackupJobOut:
    """注册并启动一个恢复任务（archive 必须在 directory 内）。"""
    job = _Job(
        id=uuid.uuid4().hex,
        resource_id=resource_id,
        kind="restore",
        trigger="manual",
        created_at=_now_iso(),
    )
    _register(job)
    out = _out(job)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    pre_target = directory / f"pre-restore-{stamp}.zip"
    thread = threading.Thread(
        target=_run_restore,
        args=(
            job.id,
            resource_id,
            list(save_paths),
            directory,
            archive_path,
            archive_path.name,
            pre_target,
        ),
        name=f"game-restore-{job.id[:8]}",
        daemon=True,
    )
    thread.start()
    return out
