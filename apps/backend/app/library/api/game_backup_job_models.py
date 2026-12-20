"""游戏存档备份/恢复任务的 DTO（纯 pydantic，无 infra / DB 依赖，供 API 与注册表共用）。"""

from __future__ import annotations

from pydantic import Field

from app.shared.models import ApiModel


class GameJobConflict(RuntimeError):
    """同一资源已有进行中的备份/恢复任务。"""


class GameBackupJobOut(ApiModel):
    id: str
    resource_id: int
    kind: str = "backup"  # backup | restore | auto
    trigger: str = "manual"  # manual | exit | interval
    state: str = "queued"  # queued | running | succeeded | failed | cancelled
    phase: str = "queued"
    processed_files: int = 0
    total_files: int = 0
    processed_bytes: int = 0
    total_bytes: int = 0
    error: str | None = None
    cancel_requested: bool = False
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    backup: str | None = None
    restored_files: int = 0
    pre_restore_backup: str | None = None


class GameBackupJobList(ApiModel):
    items: list[GameBackupJobOut] = Field(default_factory=list)
