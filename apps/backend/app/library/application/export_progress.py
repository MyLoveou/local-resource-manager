"""合集导出的进度与取消（进程内注册表）。

导出是一次同步请求里的长复制：一个 4 GB 的原盘要几十秒，前端不能只让按钮转圈——
既不知道已经导出几个文件，也没法喊停。这里放三件事：

- **进度**：总数（计划导出的文件数）与已导出数，按 collection_id 查询。
- **取消**：给运行中的记录打标，复制循环在每个分块之间检查它。
- **串行**：同一合集同时只允许一次导出，避免两个请求往同一目标目录各写一份。

只依赖标准库：应用层不引入基础设施模块（分层门禁）。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

STATE_IDLE = "idle"
STATE_RUNNING = "running"
STATE_DONE = "done"
STATE_CANCELLED = "cancelled"
STATE_FAILED = "failed"

# 结束的记录只留最近若干条，够前端在导出刚结束时读一次即可
KEEP_FINISHED = 32


class ExportInProgress(Exception):
    """同一合集已有导出在跑。"""

    def __init__(self, collection_id: int) -> None:
        super().__init__("collection export already running")
        self.collection_id = collection_id


@dataclass
class ExportRun:
    """一次导出的运行记录；字段由复制循环就地推进。"""

    collection_id: int
    target_dir: str
    total: int = 0
    done: int = 0
    state: str = STATE_RUNNING
    error: str | None = None
    # 本次新写的目标文件：取消时按这个清单清理，绝不动导出前就存在的文件
    created: list[str] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)

    @property
    def cancel_requested(self) -> bool:
        return self.state == STATE_CANCELLED

    @property
    def running(self) -> bool:
        return self.state == STATE_RUNNING

    def percent(self) -> float | None:
        if self.total <= 0:
            return None
        return round(min(100.0, self.done * 100.0 / self.total), 1)


_LOCK = threading.Lock()
_RUNS: dict[int, ExportRun] = {}


def _prune_locked() -> None:
    finished = [key for key, run in _RUNS.items() if not run.running]
    for key in finished[: max(0, len(finished) - KEEP_FINISHED)]:
        _RUNS.pop(key, None)


def begin(collection_id: int, target_dir: str) -> ExportRun:
    """登记一次导出；已有运行中的导出时抛 ExportInProgress。"""
    with _LOCK:
        current = _RUNS.get(collection_id)
        if current is not None and current.running:
            raise ExportInProgress(collection_id)
        run = ExportRun(collection_id=collection_id, target_dir=str(target_dir))
        _RUNS[collection_id] = run
        _prune_locked()
        return run


def get(collection_id: int) -> ExportRun | None:
    with _LOCK:
        return _RUNS.get(collection_id)


def cancel(collection_id: int) -> ExportRun | None:
    """请求取消；没有运行中的导出时返回最后一条记录（可能是 done/failed）。"""
    with _LOCK:
        run = _RUNS.get(collection_id)
        if run is None:
            return None
        if run.running:
            run.state = STATE_CANCELLED
        return run


def finish(run: ExportRun, state: str, *, error: str | None = None) -> None:
    """收尾：running 之外的终态不再被覆盖（取消优先于 done）。"""
    with _LOCK:
        if run.state == STATE_CANCELLED and state == STATE_DONE:
            state = STATE_CANCELLED
        run.state = state
        run.error = error


def forget(collection_id: int) -> None:
    """测试用：清掉记录，避免用例之间互相影响。"""
    with _LOCK:
        _RUNS.pop(collection_id, None)
