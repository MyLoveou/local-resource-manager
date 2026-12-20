"""游戏存档自动备份的全局设置：默认值、范围钳制与字段合并。

字段落在既有 settings.system（KEY_SYSTEM JSON）里，不新增表/迁移：
- game_backup_keep：自动备份保留份数（1–100，默认 20）
- game_backup_interval_minutes：运行中定时备份间隔分钟（0 关闭，默认 30）
"""

from __future__ import annotations

GAME_BACKUP_KEEP_DEFAULT = 20
GAME_BACKUP_KEEP_MIN = 1
GAME_BACKUP_KEEP_MAX = 100
GAME_BACKUP_INTERVAL_DEFAULT = 30
GAME_BACKUP_INTERVAL_MIN = 0
GAME_BACKUP_INTERVAL_MAX = 1440


def _clamp(value: object, default: int, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def clamp_game_backup_keep(value: object) -> int:
    return _clamp(value, GAME_BACKUP_KEEP_DEFAULT, GAME_BACKUP_KEEP_MIN, GAME_BACKUP_KEEP_MAX)


def clamp_game_backup_interval(value: object) -> int:
    return _clamp(
        value,
        GAME_BACKUP_INTERVAL_DEFAULT,
        GAME_BACKUP_INTERVAL_MIN,
        GAME_BACKUP_INTERVAL_MAX,
    )


def game_backup_fields(stored: dict) -> dict[str, int]:
    """从已存储的 system JSON 读出（钳制后的）游戏备份设置。"""
    return {
        "game_backup_keep": clamp_game_backup_keep(stored.get("game_backup_keep")),
        "game_backup_interval_minutes": clamp_game_backup_interval(
            stored.get("game_backup_interval_minutes")
        ),
    }


def apply_game_backup_patch(incoming: dict[str, object], merged: dict[str, object]) -> None:
    """把 PATCH 中出现的游戏备份字段（钳制后）并入待保存的 system JSON。"""
    if incoming.get("game_backup_keep") is not None:
        merged["game_backup_keep"] = clamp_game_backup_keep(incoming["game_backup_keep"])
    if incoming.get("game_backup_interval_minutes") is not None:
        merged["game_backup_interval_minutes"] = clamp_game_backup_interval(
            incoming["game_backup_interval_minutes"]
        )
