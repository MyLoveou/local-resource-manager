"""游戏存档备份的恢复与删除。"""

from __future__ import annotations

import asyncio
import json
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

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
_PREFIX = re.compile(r"^(\d+)-(.+)$")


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


def _manifest(archive: zipfile.ZipFile, save_paths: list[str]) -> dict:
    try:
        raw = json.loads(archive.read("manifest.json"))
        entries = raw.get("paths")
        if isinstance(entries, list):
            return {
                int(item["index"]): item
                for item in entries
                if isinstance(item, dict) and isinstance(item.get("index"), int)
            }
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return {
        index: {"index": index, "kind": "dir" if Path(path).is_dir() else "file", "path": path}
        for index, path in enumerate(save_paths)
    }


def _safe_target(root: Path, parts: tuple[str, ...]) -> Path | None:
    if any(part in {"..", ""} or part.startswith(("/", "\\")) for part in parts):
        return None
    base = root.resolve()
    target = (base / Path(*parts)).resolve()
    try:
        target.relative_to(base)
    except ValueError:
        return None
    return target


def _restore_archive(archive_path: Path, save_paths: list[str]) -> int:
    restored = 0
    written_total = 0
    with zipfile.ZipFile(archive_path) as archive:
        manifest = _manifest(archive, save_paths)
        infos = archive.infolist()
        if len(infos) > _MAX_FILES:
            raise ValueError("备份文件数量过多")
        total = sum(info.file_size for info in infos)
        if total > _MAX_BYTES:
            raise ValueError("备份解压后超过 2 GB")
        for info in infos:
            if info.is_dir() or info.filename == "manifest.json":
                continue
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                continue
            name = info.filename.replace("\\", "/")
            match = _PREFIX.match(name.split("/", 1)[0])
            if match is None:
                continue
            index = int(match.group(1))
            entry = manifest.get(index)
            if entry is None or index >= len(save_paths):
                continue
            root = Path(save_paths[index]).expanduser()
            relative = name.split("/")[1:]
            kind = str(entry.get("kind") or "dir")
            if kind == "file" and not relative:
                target = root if not root.is_dir() else root / match.group(2)
            elif kind == "file":
                target = root if not root.is_dir() else root / Path(relative[-1]).name
            else:
                if root.is_file():
                    continue
                target = _safe_target(root, tuple(relative))
            if target is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("wb") as destination:
                while chunk := source.read(1024 * 1024):
                    written_total += len(chunk)
                    if written_total > _MAX_BYTES:
                        raise ValueError("备份解压后超过 2 GB")
                    destination.write(chunk)
            restored += 1
    return restored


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
    directory = await _backup_dir(session, resource_id)
    target = _backup_file(directory, name)
    await asyncio.to_thread(target.unlink)
    return GameBackupDeleted(deleted=True)
