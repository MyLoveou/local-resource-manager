"""进程内刮削队列。

写锁边界（审查 F6）：迁移/备份期间 background_write 会挡住后台写。刮削的绝大部分
墙钟时间花在外部 HTTP 上，所以这里把一次作业拆成「短写 → 纯网络 → 短写」三段：

1. 短写锁内：取任务、建/领 task 行、标记 running；
2. 锁外：调各渠道（search_hits），带作业级超时；
3. 短写锁内：落候选、写终态、收尾 task 行。

网络阶段既不持锁也不持 session，超时/失败只会让本次作业落 failed，不会永久占用写门。
"""

from __future__ import annotations

import asyncio
import os

from app.scrape.application.jobs import (
    SearchTarget,
    fail_search,
    finish_search,
    prepare_search,
    search_hits,
)
from app.scrape.application.task_recovery import claim_task
from app.scrape.domain.models import ScrapeJobStatus
from app.scrape.infrastructure.repo import ScrapeRepository
from app.shared import tasks
from app.shared.db.db import get_session_factory
from app.shared.log import logger
from app.shared.maintenance import background_write

# 作业级上限（秒），只包住纯网络阶段；SCRAPE_JOB_TIMEOUT=0 关闭。
# 单次 HTTP 另有连接/总时长上限，见 app/scrape/application/http_defaults.py。
DEFAULT_JOB_TIMEOUT_SEC = 120


def _env_int(name: str, default: int) -> int:
    """读整型环境变量：缺失/非法/空串一律回落默认值并告警，不抛异常。

    过去直接 `int(os.getenv(...))`，用户写 `SCRAPE_JOB_TIMEOUT=abc` 会让后端
    在 import 期抛 ValueError 起不来（R3）。这里保持宽容，日志里能查到坏值。
    """
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("invalid %s=%r, falling back to %s", name, raw, default)
        return default


JOB_TIMEOUT_SEC = _env_int("SCRAPE_JOB_TIMEOUT", DEFAULT_JOB_TIMEOUT_SEC)

# 启动补偿每批读取/入队的 id 数。恢复期间队列峰值约为一批，不再是全部 unfinished。
_RECOVERY_BATCH_SIZE = 200

_queue: asyncio.Queue[int] | None = None
_worker: asyncio.Task[None] | None = None


def scrape_queue() -> asyncio.Queue[int]:
    global _queue
    if _queue is None:
        _queue = asyncio.Queue()
    return _queue


async def enqueue_job(job_id: int) -> None:
    await scrape_queue().put(job_id)


async def _mark_failed(job_id: int, reason: str) -> None:
    """把任务落成 failed，避免卡在 running 挡住后续任务。"""
    try:
        factory = get_session_factory()
        async with factory() as session:
            async with background_write():
                repo = ScrapeRepository(session)
                job = await repo.get_job(job_id)
                if job is not None and not job.is_terminal:
                    job.fail(reason)
                    await repo.save_job(job)
    except Exception:  # noqa: BLE001 - 兜底失败不应该再抛
        logger.exception("标记刮削失败时出错 job=%s", job_id)


async def _close_task(task_id: str | None, reason: str) -> None:
    """失败时把对应的 tasks 行标失败。"""
    if task_id is None:
        return
    try:
        factory = get_session_factory()
        async with factory() as session:
            async with background_write():
                await tasks.fail(session, task_id, reason)
    except Exception:  # noqa: BLE001
        logger.exception("关闭刮削任务记录失败 task=%s", task_id)


def _timeout_reason(exc: BaseException) -> str | None:
    """作业级超时返回可读原因；其它异常返回 None。"""
    if isinstance(exc, asyncio.TimeoutError):
        return "搜索超时"
    return None


async def _search_with_timeout(target: SearchTarget) -> list:
    """锁外执行网络阶段，带作业级上限（<=0 表示不限制）。"""
    if JOB_TIMEOUT_SEC <= 0:
        return await search_hits(target)
    return await asyncio.wait_for(search_hits(target), timeout=JOB_TIMEOUT_SEC)


async def _finish_task(
    session, task_id: str | None, status: ScrapeJobStatus | None, reason: str
) -> None:
    """task 行收尾：只有拿到 job 终态时才动，避免误标别人的任务。"""
    if task_id is None or status is None:
        return
    try:
        async with background_write():
            if status == ScrapeJobStatus.FAILED:
                await tasks.fail(session, task_id, reason or "刮削失败")
            else:
                await tasks.finish(session, task_id)
    except Exception:  # noqa: BLE001 - 用独立 session 再兜一次，别留 running
        logger.exception("收尾刮削任务行失败 task=%s", task_id)
        await _close_task(task_id, reason or "刮削失败")


async def _run_job(session, job_id: int) -> bool:
    """跑完一个作业：三段式，任何出口都不会把任务留在 running。

    返回是否真的处理了作业。已终态/不存在的作业（重复入队的旧 id）返回 False，
    调用方不应再为它睡节流间隔。
    """
    task_id: str | None = None
    status: ScrapeJobStatus | None = None
    reason = ""
    try:
        async with background_write():
            job = await ScrapeRepository(session).get_job(job_id)
            if job is None or job.is_terminal:
                return False
            task_id = await claim_task(session, job)
            target = await prepare_search(session, job_id)

        if target is None:
            status, reason = ScrapeJobStatus.FAILED, "资源不存在"
        else:
            try:
                hits = await _search_with_timeout(target)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - 超时与渠道失败都要落 failed
                timeout_reason = _timeout_reason(exc)
                reason = timeout_reason or (str(exc) if str(exc) else "搜索失败")[:200]
                logger.warning("刮削作业失败 job=%s: %s", job_id, reason)
                async with background_write():
                    await fail_search(session, job_id, reason)
                status = ScrapeJobStatus.FAILED
            else:
                async with background_write():
                    result = await finish_search(session, job_id, hits)
                status = result.status
                if status == ScrapeJobStatus.FAILED:
                    reason = result.error or "刮削失败"
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 - 未预期异常也要收尾，不中断队列
        logger.exception("刮削任务失败 job=%s", job_id)
        reason = (str(exc) if str(exc) else "刮削失败")[:200]
        try:
            await session.rollback()
            async with background_write():
                await fail_search(session, job_id, reason)
        except Exception:  # noqa: BLE001 - 兜底写失败只记录
            logger.exception("刮削失败落库时出错 job=%s", job_id)
            await _mark_failed(job_id, reason)
        status = ScrapeJobStatus.FAILED
    await _finish_task(session, task_id, status, reason)
    return True


async def _worker_loop() -> None:
    queue = scrape_queue()
    while True:
        job_id = await queue.get()
        try:
            factory = get_session_factory()
            async with factory() as session:
                processed = await _run_job(session, job_id)
                if processed:
                    await asyncio.sleep(0.25)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - 未预期异常也要收尾，不中断队列
            logger.exception("刮削任务失败 job=%s", job_id)
            detail = str(exc)[:200] if str(exc) else "刮削失败"
            await _mark_failed(job_id, detail)
        finally:
            queue.task_done()


def worker_is_running() -> bool:
    return _worker is not None and not _worker.done()


async def _worker_main() -> None:
    """先启动消费循环，再补捞一次：worker 尚未运行时入队的 queued job 不会丢（审查 02-M6）。

    补偿按批 `await queue.join()`，所以必须先有消费者在跑，否则会等自己而死锁。
    """
    loop_task = asyncio.create_task(_worker_loop())
    try:
        await recover_unfinished()
    except asyncio.CancelledError:
        loop_task.cancel()
        await asyncio.gather(loop_task, return_exceptions=True)
        raise
    except Exception:  # noqa: BLE001 - 补偿失败仍要启动 worker 消费内存队列
        logger.exception("刮削队列启动补偿失败")
    await loop_task


def start_scrape_worker() -> None:
    global _worker
    if _worker is None or _worker.done():
        _worker = asyncio.create_task(_worker_main())


async def stop_scrape_worker() -> None:
    global _worker, _queue
    task = _worker
    _worker = None
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    _queue = None


async def recover_unfinished() -> None:
    """把上次没跑完的 queued/running 作业按 id 游标分批补进内存队列。

    只在 worker 启动时（_worker_main）调用一次：main 不再重复调用，否则同一批
    unfinished 会被入队两遍（队列翻倍，空跑终态作业还各睡 0.25s）。

    先取 max_id 固定快照，再按 `id > after_id` 每批读 _RECOVERY_BATCH_SIZE 条；
    每批 put 完 `await queue.join()` 等这一批（以及期间 API 新入队的任务）消费完，
    才读下一批。因此恢复期间队列里至多一批 id，内存 O(batch) 而非 O(N)。
    游标严格递增且 id 不重复，每个启动时 unfinished 的 id 只入队一次、不会漏；
    快照之后新建的 job（id > max_id）交给 API/导入路径直接 enqueue_job，不归本轮补捞。
    """
    factory = get_session_factory()
    async with factory() as session:
        max_id = await ScrapeRepository(session).max_job_id()
    if max_id <= 0:
        return
    queue = scrape_queue()
    after_id = 0
    while True:
        async with factory() as session:
            ids = await ScrapeRepository(session).list_unfinished_ids(
                after_id=after_id, limit=_RECOVERY_BATCH_SIZE, max_id=max_id
            )
        if not ids:
            break
        for job_id in ids:
            queue.put_nowait(job_id)
        after_id = ids[-1]
        # worker 正在消费（_worker_main 先起 _worker_loop）。join 也会等期间 API
        # 新入队的任务，只会推迟下一批，不会死锁；worker 单消费者 FIFO 保证有进展。
        await queue.join()
        if len(ids) < _RECOVERY_BATCH_SIZE or after_id >= max_id:
            break
