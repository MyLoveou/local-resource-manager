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

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.game_sessions import start_game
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


def _zip_paths(paths: list[str], target: Path, *, resource_id: int | None = None) -> int:
    count = 0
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
                archive.write(root, f"{index}-{root.name}")
                count += 1
                continue
            base = root.name or f"save-{index}"
            for file in root.rglob("*"):
                if not file.is_file():
                    continue
                try:
                    archive.write(file, f"{index}-{base}/{file.relative_to(root).as_posix()}")
                    count += 1
                except OSError:
                    continue
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
    return count


def _backup_out(path: Path) -> GameSaveBackupOut:
    stat = path.stat()
    created = datetime.fromtimestamp(stat.st_mtime, UTC).isoformat()
    return GameSaveBackupOut(name=path.name, path=str(path), size=stat.st_size, created_at=created)


async def _auto_backup(
    session: AsyncSession,
    resource_id: int,
    config: GameConfigOut,
) -> str | None:
    if not config.auto_backup:
        return None
    paths = [item for item in config.save_paths if Path(item).exists()]
    if not paths:
        return None
    directory = await _backup_dir(session, resource_id)
    name = f"auto-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S-%f')}.zip"
    target = directory / name
    try:
        directory.mkdir(parents=True, exist_ok=True)
        count = await asyncio.to_thread(
            _zip_paths, paths, target, resource_id=resource_id
        )
    except OSError:
        target.unlink(missing_ok=True)
        return None
    if count == 0:
        target.unlink(missing_ok=True)
        return None
    return name


@router.post("/resources/{resource_id}/game-config/launch", response_model=GameLaunchResult)
async def launch_game(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> GameLaunchResult:
    resources = ResourceRepository(session)
    resource = await _game(resources, resource_id)
    config = _config_out(resource)
    if not config.launches:
        raise HTTPException(status_code=422, detail="请先配置启动项")
    launch = config.launches[0]
    path = Path(launch.path)
    if not path.exists():
        raise HTTPException(status_code=422, detail=f"启动项不存在：{launch.path}")
    args = shlex.split(launch.args, posix=os.name != "nt")
    cwd = config.working_directory or str(path.parent)
    backup = await _auto_backup(session, resource_id, config)
    try:
        process = subprocess.Popen(
            [str(path), *args],
            cwd=cwd,
            close_fds=True,
        )
    except OSError as exc:
        raise HTTPException(status_code=422, detail=f"启动失败：{exc}") from exc
    await start_game(resource_id, session, source="launch")
    return GameLaunchResult(pid=process.pid, path=str(path), backup=backup)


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
    config = _config_out(resource)
    if not config.save_paths:
        raise HTTPException(status_code=422, detail="请先配置存档目录")
    directory = await _backup_dir(session, resource_id)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
    target = directory / f"{stamp}.zip"
    count = await asyncio.to_thread(
        _zip_paths,
        config.save_paths,
        target,
        resource_id=resource_id,
    )
    if count == 0:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="存档目录不存在或没有文件")
    return _backup_out(target)
