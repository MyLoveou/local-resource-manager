"""批量导入的并发调度：一条失败即取消整批并等清理完，再抛出。"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path


class ImportBatchFailed(RuntimeError):
    """单条资源出现未处理异常时中止整批导入，避免留下半成品。"""


async def run_batch(candidates: list[Path], one: Callable[[Path], Awaitable[None]]) -> None:
    """并发跑完 candidates；任一失败则取消其余任务并等它们回滚/清理后抛出。"""
    jobs = [(path, asyncio.create_task(one(path))) for path in candidates]
    sources = {task: path for path, task in jobs}
    pending: set[asyncio.Task[None]] = {task for _, task in jobs}
    try:
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_EXCEPTION)
            failures = [
                (sources[task], task.exception())
                for task in done
                if not task.cancelled() and task.exception() is not None
            ]
            if not failures:
                continue
            failures.sort(key=lambda item: str(item[0]))
            failed_source, exc = failures[0]
            # 一条失败就停掉整批：取消其余任务并等它们清理完暂存/回滚，
            # 否则协程会带着写事务继续跑到导入锁释放之后。
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            pending = set()
            assert exc is not None
            raise ImportBatchFailed(
                f"导入失败：{failed_source.name}（{type(exc).__name__}: {exc}）"
            ) from exc
    finally:
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
