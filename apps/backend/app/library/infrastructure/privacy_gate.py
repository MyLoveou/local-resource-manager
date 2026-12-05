"""隐私库 · 进程内解锁状态。

`resources.private = 1` 的资源在锁定态不出现在任何浏览接口里；输入隐私密码后
在空闲超时内视为解锁，这些资源重新回到原库，与解锁前的位置一致。

状态只存在于当前后端进程，后端或桌面端退出即自动锁定，不落盘。
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

DEFAULT_IDLE_MINUTES = 30

_lock = threading.Lock()
_unlocked_until: datetime | None = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def is_unlocked() -> bool:
    """解锁中返回 True；空闲超时后自动回到锁定态。"""
    global _unlocked_until
    with _lock:
        if _unlocked_until is None:
            return False
        if _now() >= _unlocked_until:
            _unlocked_until = None
            return False
        return True


def unlock(idle_minutes: int = DEFAULT_IDLE_MINUTES) -> None:
    global _unlocked_until
    with _lock:
        _unlocked_until = _now() + timedelta(minutes=idle_minutes)


def lock() -> None:
    global _unlocked_until
    with _lock:
        _unlocked_until = None


def unlocked_until() -> str | None:
    """解锁截止时间（ISO 8601，UTC），锁定态返回 None。"""
    if not is_unlocked():
        return None
    with _lock:
        return None if _unlocked_until is None else _unlocked_until.isoformat()
