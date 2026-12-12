"""隐私库 · 进程内解锁状态。

`resources.private = 1` 的资源在锁定态不出现在任何浏览接口里；输入隐私密码后
在空闲超时内视为解锁，这些资源重新回到原库，与解锁前的位置一致。

状态只存在于当前后端进程，后端或桌面端退出即自动锁定，不落盘。

同时维护解锁失败的退避窗口（同样只在本进程内）：连续失败达到阈值后，
一段时间内直接拒绝再试，避免 6 位密码被在线穷举。
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

DEFAULT_IDLE_MINUTES = 30

# 连续失败 MAX_FAILURES 次 → 退避 FAILURE_WINDOW_SECONDS 秒。
MAX_FAILURES = 5
FAILURE_WINDOW_SECONDS = 30

_lock = threading.Lock()
_unlocked_until: datetime | None = None
_failure_times: deque[float] = deque()
_blocked_until: float = 0.0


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
    """立即锁定。

    刻意不动退避计数：`POST /library/privacy/lock` 只需「已配置密码」即可调用，
    若在这里清空失败记录，攻击者就能靠反复 lock 绕过失败退避。
    """
    global _unlocked_until
    with _lock:
        _unlocked_until = None


def retry_after() -> int:
    """还需等待多少秒才能再试解锁；0 表示当前允许尝试。"""
    with _lock:
        now = time.monotonic()
        if now >= _blocked_until:
            return 0
        return max(1, math.ceil(_blocked_until - now))


def note_failure() -> int:
    """记一次解锁失败；达到阈值则进入退避窗口，返回退避秒数（0 = 未触发）。"""
    global _blocked_until
    with _lock:
        now = time.monotonic()
        while _failure_times and now - _failure_times[0] > FAILURE_WINDOW_SECONDS:
            _failure_times.popleft()
        _failure_times.append(now)
        if len(_failure_times) >= MAX_FAILURES:
            _failure_times.clear()
            _blocked_until = now + FAILURE_WINDOW_SECONDS
            return FAILURE_WINDOW_SECONDS
        return 0


def reset_failures() -> None:
    """清空失败记录与退避窗口（密码正确或重新锁定后调用）。"""
    global _blocked_until
    with _lock:
        _failure_times.clear()
        _blocked_until = 0.0


def unlocked_until() -> str | None:
    """解锁截止时间（ISO 8601，UTC），锁定态返回 None。"""
    if not is_unlocked():
        return None
    with _lock:
        return None if _unlocked_until is None else _unlocked_until.isoformat()
