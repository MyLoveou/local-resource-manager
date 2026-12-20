"""游戏扩展配置：启动参数、工作目录、多启动项与存档备份。

配置保存在 resource.extra["game"]，不新增迁移；存档备份写到设置中的备份目录。
"""

from __future__ import annotations

import asyncio
import json
import os
import shlex
import subprocess
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.game_sessions import start_game
from app.library.api.game_backup_job_models import (
    GameBackupJobList,
    GameBackupJobOut,
    GameJobConflict,
)
from app.library.domain.models import Resource, ResourceType
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.config import settings
from app.shared.db.db import get_session
from app.shared.models import ApiModel
from app.settings.application.service import get_view

router = APIRouter(tags=["library-games"])

_VERSION = "game-saves"
_MAX_PATHS = 10
_MAX_LAUNCHES = 10
# 每个游戏只保留最近 N 份自动备份（N 来自 settings.system.game_backup_keep）；
# 手动备份与 pre-restore-* 不参与轮转。
_DEFAULT_AUTO_BACKUP_KEEP = 20


class GameLaunch(ApiModel):
    label: str = Field(default="", max_length=80)
    path: str = Field(min_length=1, max_length=1000)
    args: str = Field(default="", max_length=500)


class GameConfigOut(ApiModel):
    resource_id: int
    save_paths: list[str] = Field(default_factory=list)
    launch_args: str = ""
    working_directory: str = ""
    launches: list[GameLaunch] = Field(default_factory=list)
    engine: str = ""
    engine_label: str = ""
    auto_backup: bool = False


class GameConfigIn(ApiModel):
    save_paths: list[str] = Field(default_factory=list)
    launch_args: str = Field(default="", max_length=500)
    working_directory: str = Field(default="", max_length=1000)
    launches: list[GameLaunch] = Field(default_factory=list)
    engine: str = Field(default="", max_length=40)
    engine_label: str = Field(default="", max_length=80)
    auto_backup: bool | None = None


class GameSaveBackupOut(ApiModel):
    name: str
    path: str
    size: int
    created_at: str


class GameSaveBackupList(ApiModel):
    directory: str
    items: list[GameSaveBackupOut] = Field(default_factory=list)


class GameLaunchResult(ApiModel):
    pid: int
    path: str
    backup: str | None = None
    backup_error: str | None = None


def _as_row(resource: Resource) -> dict[str, object]:
    extra = dict(resource.extra or {})
    raw = extra.get("game")
    return dict(raw) if isinstance(raw, dict) else {}


def _config_out(resource: Resource) -> GameConfigOut:
    assert resource.id is not None
    raw = _as_row(resource)
    paths = raw.get("savePaths")
    launches = raw.get("launches")
    return GameConfigOut(
        resource_id=resource.id,
        save_paths=[str(item) for item in paths] if isinstance(paths, list) else [],
        launch_args=str(raw.get("launchArgs") or ""),
        working_directory=str(raw.get("workingDirectory") or ""),
        launches=[GameLaunch(**item) for item in launches] if isinstance(launches, list) else [],
        engine=str(raw.get("engine") or ""),
        engine_label=str(raw.get("engineLabel") or ""),
        auto_backup=bool(raw.get("autoBackup", False)),
    )


async def _game(resources: ResourceRepository, resource_id: int) -> Resource:
    resource = await resources.get(resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="游戏不存在")
    if resource.type != ResourceType.GAME:
        raise HTTPException(status_code=422, detail="该资源不是游戏")
    return resource


def _clean_paths(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = value.strip()
        if not text:
            continue
        path = Path(text).expanduser()
        if not path.is_absolute():
            raise ValueError(f"存档路径必须是绝对路径：{text}")
        normalized = str(path)
        if normalized not in result:
            result.append(normalized)
    if len(result) > _MAX_PATHS:
        raise ValueError(f"存档目录最多 {_MAX_PATHS} 个")
    return result


@router.get("/resources/{resource_id}/game-config", response_model=GameConfigOut)
async def get_game_config(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> GameConfigOut:
    return _config_out(await _game(ResourceRepository(session), resource_id))


@router.put("/resources/{resource_id}/game-config", response_model=GameConfigOut)
async def put_game_config(
    resource_id: int,
    body: GameConfigIn,
    session: AsyncSession = Depends(get_session),
) -> GameConfigOut:
    resources = ResourceRepository(session)
    resource = await _game(resources, resource_id)
    try:
        save_paths = _clean_paths(body.save_paths)
        working = body.working_directory.strip()
        if working and not Path(working).expanduser().is_absolute():
            raise ValueError("工作目录必须是绝对路径")
        launches: list[dict[str, str]] = []
        for item in body.launches[:_MAX_LAUNCHES]:
            path = Path(item.path.strip()).expanduser()
            if not str(path).strip():
                continue
            if not path.is_absolute():
                raise ValueError(f"启动项必须是绝对路径：{item.path}")
            launches.append({"label": item.label.strip(), "path": str(path), "args": item.args.strip()})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    extra = dict(resource.extra or {})
    previous = extra.get("game")
    old = dict(previous) if isinstance(previous, dict) else {}
    engine = body.engine.strip() or str(old.get("engine") or "")
    engine_label = body.engine_label.strip() or str(old.get("engineLabel") or "")
    auto_backup = (
        body.auto_backup
        if body.auto_backup is not None
        else bool(old.get("autoBackup", False))
    )
    extra["game"] = {
        "savePaths": save_paths,
        "launchArgs": body.launch_args.strip(),
        "workingDirectory": working,
        "launches": launches,
        "engine": engine,
        "engineLabel": engine_label,
        "autoBackup": auto_backup,
    }
    resource.extra = extra
    updated = await resources.update(resource_id, resource)
    if updated is None:
        raise HTTPException(status_code=404, detail="游戏不存在")
    return _config_out(updated)


async def _backup_dir(session: AsyncSession, resource_id: int) -> Path:
    view = await get_view(session, settings.db_path, _VERSION)
    return Path(view.system.backup_dir).resolve() / "game-saves" / str(resource_id)


async def _auto_backup_keep(session: AsyncSession) -> int:
    """自动备份保留份数：读 settings.system（缺失/非法已在视图层回落到默认 20）。"""
    view = await get_view(session, settings.db_path, _VERSION)
    return int(view.system.game_backup_keep)


def _zip_paths(paths: list[str], target: Path, *, resource_id: int | None = None) -> int:
    count = 0
    failures: list[str] = []
    manifest = {
        "version": 1,
        "createdAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "resourceId": resource_id,
        "paths": [],
    }
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for index, raw in enumerate(paths):
            root = Path(raw)
            if not root.exists():
                continue
            kind = "file" if root.is_file() else "dir"
            manifest["paths"].append({"index": index, "path": raw, "kind": kind})
            if root.is_file():
                try:
                    archive.write(root, f"{index}-{root.name}")
                    count += 1
                except OSError as exc:
                    failures.append(f"{root}: {exc}")
                continue
            base = root.name or f"save-{index}"
            for file in root.rglob("*"):
                if not file.is_file():
                    continue
                try:
                    archive.write(file, f"{index}-{base}/{file.relative_to(root).as_posix()}")
                    count += 1
                except OSError as exc:
                    failures.append(f"{file}: {exc}")
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
    if failures:
        shown = "；".join(failures[:3])
        suffix = f"（另有 {len(failures) - 3} 个）" if len(failures) > 3 else ""
        raise OSError(f"以下存档文件无法读取：{shown}{suffix}")
    return count


def _discard_backup(path: Path) -> None:
    """尽力清理失败留下的半成品；调用方负责报告原始错误。"""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def _prune_auto_backups(directory: Path, keep: int | None = None) -> None:
    """只轮转 auto-*.zip，按 (mtime_ns, name) 稳定倒序保留最近若干份。"""
    retain = _DEFAULT_AUTO_BACKUP_KEEP if keep is None else max(1, keep)
    candidates: list[tuple[int, str, Path]] = []
    for item in directory.glob("auto-*.zip"):
        try:
            if not item.is_file():
                continue
            candidates.append((item.stat().st_mtime_ns, item.name, item))
        except FileNotFoundError:
            continue
    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    for _, _, stale in candidates[retain:]:
        try:
            stale.unlink()
        except FileNotFoundError:
            continue


def _backup_out(path: Path) -> GameSaveBackupOut:
    stat = path.stat()
    created = datetime.fromtimestamp(stat.st_mtime, UTC).isoformat()
    return GameSaveBackupOut(name=path.name, path=str(path), size=stat.st_size, created_at=created)


async def _auto_backup(
    session: AsyncSession,
    resource_id: int,
    config: GameConfigOut,
) -> tuple[str | None, str | None]:
    if not config.auto_backup:
        return None, None
    if not config.save_paths:
        return None, "未配置存档目录"
    paths = [item for item in config.save_paths if Path(item).exists()]
    if not paths:
        return None, "配置的存档目录不存在"
    try:
        directory = await _backup_dir(session, resource_id)
    except OSError as exc:
        return None, f"获取备份目录失败：{exc}"
    name = f"auto-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S-%f')}.zip"
    target = directory / name
    try:
        directory.mkdir(parents=True, exist_ok=True)
        retain = await _auto_backup_keep(session)
        count = await asyncio.to_thread(
            _zip_paths, paths, target, resource_id=resource_id
        )
    except OSError as exc:
        _discard_backup(target)
        return None, f"写入自动备份失败：{exc}"
    if count == 0:
        _discard_backup(target)
        return None, "存档目录中没有可备份的文件"
    try:
        await asyncio.to_thread(_prune_auto_backups, directory, retain)
    except OSError as exc:
        return name, f"清理旧自动备份失败：{exc}"
    return name, None


@router.post("/resources/{resource_id}/game-config/launch", response_model=GameLaunchResult)
async def launch_game(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> GameLaunchResult:
    resources = ResourceRepository(session)
    resource = await _game(resources, resource_id)
    from app.library.api import game_backup_jobs

    game_backup_jobs.assert_no_active_job(resource_id)
    config = _config_out(resource)
    if not config.launches:
        raise HTTPException(status_code=422, detail="请先配置启动项")
    launch = config.launches[0]
    path = Path(launch.path)
    if not path.exists():
        raise HTTPException(status_code=422, detail=f"启动项不存在：{launch.path}")
    args = shlex.split(launch.args, posix=os.name != "nt")
    cwd = config.working_directory or str(path.parent)
    backup, backup_error = await _auto_backup(session, resource_id, config)
    try:
        process = subprocess.Popen(
            [str(path), *args],
            cwd=cwd,
            close_fds=True,
        )
    except OSError as exc:
        raise HTTPException(status_code=422, detail=f"启动失败：{exc}") from exc
    await start_game(resource_id, session, source="launch")
    return GameLaunchResult(
        pid=process.pid,
        path=str(path),
        backup=backup,
        backup_error=backup_error,
    )


@router.get("/resources/{resource_id}/game-saves", response_model=GameSaveBackupList)
async def list_game_saves(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> GameSaveBackupList:
    await _game(ResourceRepository(session), resource_id)
    directory = await _backup_dir(session, resource_id)
    items = sorted(directory.glob("*.zip"), key=lambda item: item.stat().st_mtime, reverse=True)
    return GameSaveBackupList(directory=str(directory), items=[_backup_out(item) for item in items])


@router.post("/resources/{resource_id}/game-saves/backup", response_model=GameSaveBackupOut)
async def backup_game_saves(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> GameSaveBackupOut:
    resources = ResourceRepository(session)
    resource = await _game(resources, resource_id)
    from app.library.api import game_backup_jobs

    game_backup_jobs.assert_no_active_job(resource_id)
    config = _config_out(resource)
    if not config.save_paths:
        raise HTTPException(status_code=422, detail="请先配置存档目录")
    directory = await _backup_dir(session, resource_id)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    target = directory / f"{stamp}.zip"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        count = await asyncio.to_thread(
            _zip_paths,
            config.save_paths,
            target,
            resource_id=resource_id,
        )
    except OSError as exc:
        _discard_backup(target)
        raise HTTPException(status_code=422, detail=f"备份失败：{exc}") from exc
    if count == 0:
        _discard_backup(target)
        raise HTTPException(status_code=422, detail="存档目录不存在或没有文件")
    return _backup_out(target)


async def game_config_for_session(
    session: AsyncSession, resource_id: int
) -> GameConfigOut | None:
    """按资源 id 读游戏配置（自动备份触发用）；不存在/非游戏返回 None。"""
    resource = await ResourceRepository(session).get(resource_id)
    if resource is None or resource.type != ResourceType.GAME:
        return None
    return _config_out(resource)


@router.post(
    "/resources/{resource_id}/game-saves/backup-jobs", response_model=GameBackupJobOut
)
async def start_game_backup_job(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> GameBackupJobOut:
    """异步备份任务：立即返回任务快照，线程里流式打包并更新进度（可取消）。"""
    from app.library.api import game_backup_jobs

    resource = await _game(ResourceRepository(session), resource_id)
    config = _config_out(resource)
    if not config.save_paths:
        raise HTTPException(status_code=422, detail="请先配置存档目录")
    if not any(Path(item).exists() for item in config.save_paths):
        raise HTTPException(status_code=422, detail="存档目录不存在或没有文件")
    directory = await _backup_dir(session, resource_id)
    keep = await _auto_backup_keep(session)
    try:
        return game_backup_jobs.submit_backup(
            resource_id=resource_id,
            save_paths=config.save_paths,
            directory=directory,
            trigger="manual",
            keep=keep,
        )
    except GameJobConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/resources/{resource_id}/game-backup-jobs", response_model=GameBackupJobList)
async def list_game_backup_jobs(
    resource_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> GameBackupJobList:
    from app.library.api import game_backup_jobs

    await _game(ResourceRepository(session), resource_id)
    return GameBackupJobList(items=game_backup_jobs.list_jobs(resource_id, limit))


@router.get(
    "/resources/{resource_id}/game-backup-jobs/{job_id}", response_model=GameBackupJobOut
)
async def get_game_backup_job(
    resource_id: int,
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> GameBackupJobOut:
    from app.library.api import game_backup_jobs

    await _game(ResourceRepository(session), resource_id)
    job = game_backup_jobs.get_job(job_id, resource_id)
    if job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return job


@router.post(
    "/resources/{resource_id}/game-backup-jobs/{job_id}/cancel",
    response_model=GameBackupJobOut,
)
async def cancel_game_backup_job(
    resource_id: int,
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> GameBackupJobOut:
    from app.library.api import game_backup_jobs

    await _game(ResourceRepository(session), resource_id)
    job = game_backup_jobs.request_cancel(job_id, resource_id)
    if job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return job
