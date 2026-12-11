"""游戏引擎与存档目录识别接口。"""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.api.game_saves import _game
from app.library.application.game_detect import detect_game
from app.library.domain.models import Resource
from app.library.infrastructure.repositories import ResourceRepository
from app.shared.db.db import get_session
from app.shared.models import ApiModel

router = APIRouter(tags=["library-games"])


class SavePathSuggestionOut(ApiModel):
    path: str
    exists: bool
    label: str


class GameLaunchSuggestionOut(ApiModel):
    label: str
    path: str
    args: str = ""


class GameDetectionOut(ApiModel):
    resource_id: int
    root: str
    engine: str
    engine_label: str
    confidence: float
    evidence: list[str] = Field(default_factory=list)
    save_paths: list[SavePathSuggestionOut] = Field(default_factory=list)
    launch_candidates: list[GameLaunchSuggestionOut] = Field(default_factory=list)
    working_directory: str = ""
    notes: list[str] = Field(default_factory=list)


def _candidate_roots(resource: Resource) -> list[Path]:
    extra = dict(resource.extra or {})
    values: list[str] = []
    for key in ("gameRoot", "importSourcePath"):
        value = extra.get(key)
        if isinstance(value, str) and value.strip():
            values.append(value)
    for file in resource.files:
        if file.role in {"launch", "primary"} and file.path:
            values.append(str(Path(file.path).parent))
    result: list[Path] = []
    for value in values:
        path = Path(value).expanduser()
        if path not in result:
            result.append(path)
    return result


def _root(resource: Resource) -> Path:
    candidates = _candidate_roots(resource)
    ordered = [path for path in candidates if path.is_dir()]
    if not ordered:
        raise HTTPException(status_code=422, detail="找不到游戏安装目录")
    # 优先用显式记录的 root；旧资源回退到启动文件所在目录。
    return ordered[0]


@router.get("/resources/{resource_id}/game-config/detect", response_model=GameDetectionOut)
async def detect_game_config(
    resource_id: int,
    session: AsyncSession = Depends(get_session),
) -> GameDetectionOut:
    resource = await _game(ResourceRepository(session), resource_id)
    assert resource.id is not None
    root = _root(resource)
    result = await asyncio.to_thread(detect_game, root)
    return GameDetectionOut(
        resource_id=resource.id,
        root=result.root,
        engine=result.engine,
        engine_label=result.engine_label,
        confidence=result.confidence,
        evidence=result.evidence,
        save_paths=[
            SavePathSuggestionOut(path=item.path, exists=item.exists, label=item.label)
            for item in result.save_paths
        ],
        launch_candidates=[
            GameLaunchSuggestionOut(label=item.label, path=item.path, args=item.args)
            for item in result.launch_candidates
        ],
        working_directory=result.working_directory,
        notes=result.notes,
    )
