"""PDF 文字识别任务：后台识别、进度落库、按文件 sha256 复用结果。

设计约束（来自审查 F-02）：请求线程不能等 OCR。这里只复用现有能力：
- 统一任务表 `app.shared.tasks`（queued/running/done/failed + done/total/percent）；
- 既有 `novel_ocr_cache` 表（同一文件 + 同一参数只识别一次）；
- 前端通过 `GET /library/novel/ocr/tasks/{id}` 轮询。

不另建调度器：请求只建任务行并 `asyncio.create_task` 起一个后台协程，进程重启后
任务表里的 running 会被统一标成 interrupted（`app.shared.tasks.recover_on_startup`）。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import tasks
from app.shared.db.db import get_session_factory
from app.shared.log import logger

KIND_OCR_TEXT = tasks.KIND_OCR_TEXT
# 手动「提取文本」使用内置 RapidOCR；自动阅读路径沿用历史 engine 名 pdf-image
# （同一 RapidOCR 实现，只是页数上限与缓存参数组合不同）。
ENGINE_RAPIDOCR = 'rapidocr'
ENGINE_PDF_IMAGE = 'pdf-image'
# 旧版本手动任务/参数里记的是 tesseract；只用于兼容读取旧任务，不再有 Tesseract 实现。
LEGACY_ENGINE_TESSERACT = 'tesseract'
PDF_OCR_MAX_PAGES = 200
# pdf-image 引擎在缓存表里用固定参数占位，避免与手动识别的语言/psm 组合撞键
PDF_IMAGE_CACHE_LANGUAGE = 'pdf-image'
PROGRESS_INTERVAL_SECONDS = 0.4
MAX_PARTIAL_RESULTS = 16

Engine = Callable[[Path, dict[str, Any], Callable[[int, int], None]], 'OcrOutcome']

_background: set[asyncio.Task] = set()
# 部分页失败的结果不进缓存，只在内存里留给本次会话查询
_partial: dict[str, dict[str, Any]] = {}
# 本进程刚算出来的完整结果：读回时不算「缓存命中」
_computed: dict[str, dict[str, Any]] = {}


@dataclass
class OcrOutcome:
    pages: list[str]
    total_pages: int
    truncated: bool
    failed_pages: list[int] = field(default_factory=list)

    @property
    def text(self) -> str:
        return '\n\n'.join(page for page in self.pages if page)


class _PageProgress:
    """工作线程写、监控协程读；不跨线程碰 SQLAlchemy 会话。"""

    def __init__(self) -> None:
        self.done = 0
        self.total = 0

    def update(self, done: int, total: int) -> None:
        self.done = done
        self.total = total


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def cache_params(engine: str, params: dict[str, Any]) -> tuple[str, int, int]:
    """缓存表主键里的 (language, psm, max_pages)。"""
    if engine == ENGINE_PDF_IMAGE:
        return (
            PDF_IMAGE_CACHE_LANGUAGE,
            0,
            int(params.get('max_pages') or PDF_OCR_MAX_PAGES),
        )
    return (
        str(params['language']),
        int(params.get('psm', 3)),
        int(params.get('max_pages') or 50),
    )


def _dedupe_key(resource_id: int, sha: str, engine: str, params: dict[str, Any]) -> str:
    language, psm, max_pages = cache_params(engine, params)
    return f'ocr:{resource_id}:{sha}:{engine}:{language}:{psm}:{max_pages}'


def _run_rapidocr(path: Path, params: dict[str, Any], progress: Callable[[int, int], None]) -> OcrOutcome:
    from app.library.application.ocr import run_text_ocr

    result = run_text_ocr(
        path,
        str(params['language']),
        int(params.get('psm', 3)),
        int(params.get('max_pages') or 50),
        progress,
    )
    return OcrOutcome(
        pages=[str(page) for page in result['pages']],  # type: ignore[index]
        total_pages=int(result['total_pages']),  # type: ignore[arg-type]
        truncated=bool(result['truncated']),
        failed_pages=[int(index) for index in (result.get('failed_pages') or [])],  # type: ignore[union-attr]
    )


def _run_pdf_image(path: Path, params: dict[str, Any], progress: Callable[[int, int], None]) -> OcrOutcome:
    from app.library.application.pdf_ocr import ocr_pdf_detailed

    result = ocr_pdf_detailed(
        path, int(params.get('max_pages') or PDF_OCR_MAX_PAGES), progress
    )
    return OcrOutcome(
        pages=result.pages,
        total_pages=result.total_pages,
        truncated=result.truncated,
        failed_pages=result.failed_pages,
    )


def _engine(engine: str) -> Engine:
    if engine == ENGINE_PDF_IMAGE:
        return _run_pdf_image
    if engine in (ENGINE_RAPIDOCR, LEGACY_ENGINE_TESSERACT):
        return _run_rapidocr
    raise ValueError(f'未知 OCR 引擎：{engine}')


async def cached_result(
    session: AsyncSession,
    resource_id: int,
    sha: str,
    engine: str,
    params: dict[str, Any],
) -> OcrOutcome | None:
    if not sha:
        return None
    language, psm, max_pages = cache_params(engine, params)
    row = (
        await session.execute(
            text(
                'SELECT pages_json, total_pages, truncated FROM novel_ocr_cache '
                'WHERE resource_id = :rid AND sha256 = :sha AND language = :language '
                'AND psm = :psm AND max_pages = :max_pages'
            ),
            {
                'rid': resource_id,
                'sha': sha,
                'language': language,
                'psm': psm,
                'max_pages': max_pages,
            },
        )
    ).first()
    if row is None:
        return None
    return OcrOutcome(
        pages=[str(item) for item in json.loads(str(row[0] or '[]'))],
        total_pages=int(row[1]),
        truncated=bool(row[2]),
    )


async def _write_cache(
    session: AsyncSession,
    resource_id: int,
    sha: str,
    engine: str,
    params: dict[str, Any],
    outcome: OcrOutcome,
) -> None:
    language, psm, max_pages = cache_params(engine, params)
    await session.execute(
        text(
            'INSERT OR REPLACE INTO novel_ocr_cache '
            '(resource_id, sha256, language, psm, max_pages, text, pages_json, total_pages, truncated) '
            'VALUES (:rid, :sha, :language, :psm, :max_pages, :text, :pages_json, :total_pages, :truncated)'
        ),
        {
            'rid': resource_id,
            'sha': sha,
            'language': language,
            'psm': psm,
            'max_pages': max_pages,
            'text': outcome.text,
            'pages_json': json.dumps(outcome.pages, ensure_ascii=False),
            'total_pages': outcome.total_pages,
            'truncated': 1 if outcome.truncated else 0,
        },
    )
    await session.commit()


def _result_payload(outcome: OcrOutcome, *, failed_pages: list[int] | None = None) -> dict[str, Any]:
    return {
        'pages': outcome.pages,
        'text': outcome.text,
        'total_pages': outcome.total_pages,
        'truncated': outcome.truncated,
        'failed_pages': outcome.failed_pages if failed_pages is None else failed_pages,
    }


def _failed_pages_reason(outcome: OcrOutcome) -> str:
    head = ', '.join(str(index + 1) for index in outcome.failed_pages[:10])
    suffix = '…' if len(outcome.failed_pages) > 10 else ''
    return f'部分页识别失败：{len(outcome.failed_pages)}/{outcome.total_pages} 页（第 {head}{suffix} 页）'


def _remember(task_id: str, outcome: OcrOutcome) -> None:
    while len(_partial) >= MAX_PARTIAL_RESULTS:
        _partial.pop(next(iter(_partial)))
    _partial[task_id] = _result_payload(outcome)


def _remember_computed(task_id: str, outcome: OcrOutcome) -> None:
    while len(_computed) >= MAX_PARTIAL_RESULTS:
        _computed.pop(next(iter(_computed)))
    _computed[task_id] = _result_payload(outcome)


async def ensure_job(
    session: AsyncSession,
    *,
    resource_id: int,
    path: Path,
    sha: str,
    engine: str,
    params: dict[str, Any],
    title: str,
    start: bool = True,
) -> dict[str, Any]:
    """命中缓存直接返回结果；否则建任务（同参数已有活动任务就复用）并起后台协程。"""
    cached = await cached_result(session, resource_id, sha, engine, params)
    if cached is not None and not cached.failed_pages:
        return {
            'task_id': None,
            'engine': engine,
            'state': tasks.DONE,
            'done': cached.total_pages,
            'total': cached.total_pages,
            'percent': 100.0,
            'cached': True,
            'retryable': False,
            'error': None,
            **_result_payload(cached, failed_pages=[]),
        }
    dedupe = _dedupe_key(resource_id, sha, engine, params)
    payload = {
        'engine': engine,
        'sha': sha,
        'path': str(path),
        'params': params,
    }
    for _ in range(2):
        task_id = await tasks.create(
            session,
            kind=KIND_OCR_TEXT,
            title=title,
            resource_id=resource_id,
            dedupe_key=dedupe,
            payload=payload,
        )
        if task_id is not None:
            if start:
                _spawn(task_id)
            return {
                'task_id': task_id,
                'engine': engine,
                'state': tasks.QUEUED,
                'done': 0,
                'total': 0,
                'percent': 0.0,
                'cached': False,
                'retryable': False,
                'error': None,
                'pages': None,
                'text': None,
                'total_pages': 0,
                'truncated': False,
                'failed_pages': [],
            }
        active = (
            await session.execute(
                text(
                    'SELECT id, state, done, total FROM tasks WHERE kind = :kind '
                    "AND dedupe_key = :key AND state IN ('queued', 'running') LIMIT 1"
                ),
                {'kind': KIND_OCR_TEXT, 'key': dedupe},
            )
        ).first()
        if active is not None:
            total = int(active[3] or 0)
            done = int(active[2] or 0)
            return {
                'task_id': str(active[0]),
                'engine': engine,
                'state': str(active[1]),
                'done': done,
                'total': total,
                'percent': round(done * 100 / total, 1) if total else 0.0,
                'cached': False,
                'retryable': False,
                'error': None,
                'pages': None,
                'text': None,
                'total_pages': total,
                'truncated': False,
                'failed_pages': [],
            }
    raise RuntimeError('无法创建 OCR 任务')


def _spawn(task_id: str) -> None:
    job = asyncio.create_task(run_job(task_id))
    _background.add(job)
    job.add_done_callback(_background.discard)


async def run_job(task_id: str) -> None:
    """跑一次 OCR；供请求路径 create_task 与测试直接 await。"""
    factory = get_session_factory()
    async with factory() as session:
        row = (
            await session.execute(
                text('SELECT * FROM tasks WHERE id = :id'), {'id': task_id}
            )
        ).mappings().first()
    if row is None:
        return
    payload = json.loads(row['payload'] or '{}')
    engine = str(payload.get('engine') or ENGINE_RAPIDOCR)
    params = dict(payload.get('params') or {})
    path = Path(str(payload.get('path') or ''))
    sha = str(payload.get('sha') or '')
    resource_id = int(row['resource_id'] or 0)
    async with factory() as session:
        await tasks.start(session, task_id)
    progress = _PageProgress()
    monitor = asyncio.create_task(_mirror_progress(task_id, progress))
    try:
        outcome = await asyncio.to_thread(_engine(engine), path, params, progress.update)
    except Exception as exc:  # noqa: BLE001 - 失败原因要落库给前端看
        monitor.cancel()
        _partial.pop(task_id, None)
        logger.warning('OCR 任务失败 %s: %s', task_id, exc)
        async with factory() as session:
            await tasks.fail(session, task_id, f'{type(exc).__name__}: {exc}')
        return
    monitor.cancel()
    if outcome.failed_pages:
        _remember(task_id, outcome)
    else:
        _remember_computed(task_id, outcome)
    async with factory() as session:
        await tasks.progress(
            session,
            task_id,
            done=outcome.total_pages,
            total=outcome.total_pages,
            percent=100.0,
        )
        if not outcome.failed_pages:
            await _write_cache(session, resource_id, sha, engine, params, outcome)
        else:
            # 部分页失败的结果只在内存里给本次会话看；原因必须落库，
            # 否则进程重启后前端只看到一个「done 但没有正文」的任务。
            await tasks.note_error(session, task_id, _failed_pages_reason(outcome))
        await tasks.finish(session, task_id)


async def _mirror_progress(task_id: str, progress: _PageProgress) -> None:
    factory = get_session_factory()
    last: tuple[int, int] | None = None
    while True:
        await asyncio.sleep(PROGRESS_INTERVAL_SECONDS)
        current = (progress.done, progress.total)
        if current == last or current[1] <= 0:
            continue
        last = current
        try:
            async with factory() as session:
                await tasks.progress(
                    session,
                    task_id,
                    done=current[0],
                    total=current[1],
                    percent=round(current[0] * 100 / current[1], 1),
                )
        except Exception:  # noqa: BLE001 - 进度写失败不打断识别
            logger.debug('OCR 进度写入失败 task=%s', task_id)


async def retry_job(session: AsyncSession, task_id: str, *, start: bool = True) -> dict[str, Any] | None:
    """失败/中断的任务可重试；重试前清掉内存里的部分结果。"""
    if not await tasks.requeue(session, task_id, KIND_OCR_TEXT):
        return None
    _partial.pop(task_id, None)
    _computed.pop(task_id, None)
    if start:
        _spawn(task_id)
    return await job_state(session, task_id)


async def job_state(session: AsyncSession, task_id: str) -> dict[str, Any] | None:
    row = (
        await session.execute(
            text('SELECT * FROM tasks WHERE id = :id AND kind = :kind'),
            {'id': task_id, 'kind': KIND_OCR_TEXT},
        )
    ).mappings().first()
    if row is None:
        return None
    state = str(row['state'])
    payload = json.loads(row['payload'] or '{}')
    engine = str(payload.get('engine') or ENGINE_RAPIDOCR)
    params = dict(payload.get('params') or {})
    done = int(row['done'] or 0)
    total = int(row['total'] or 0)
    # 重启后内存里的部分结果没了，但 error 还在——有 error 就说明这次结果不完整，
    # 用户仍可以重试。判据与 tasks.requeue / tasks_api._to_out 同源，避免「有重试按钮却回 409」。
    retryable = tasks.is_retryable(state, row['error'], kind=KIND_OCR_TEXT)
    out: dict[str, Any] = {
        'task_id': task_id,
        'engine': engine,
        'state': state,
        'done': done,
        'total': total,
        'percent': float(row['percent'] or 0),
        'error': row['error'],
        'pages': None,
        'text': None,
        'total_pages': total,
        'truncated': False,
        'failed_pages': [],
        'cached': False,
        'retryable': retryable,
    }
    if state != tasks.DONE:
        return out
    partial = _partial.get(task_id)
    if partial is not None:
        out.update(partial)
        out['retryable'] = bool(partial.get('failed_pages'))
        return out
    computed = _computed.get(task_id)
    if computed is not None:
        out.update(computed)
        return out
    cached = await cached_result(
        session, int(row['resource_id'] or 0), str(payload.get('sha') or ''), engine, params
    )
    if cached is not None:
        out.update(_result_payload(cached, failed_pages=[]))
        out['cached'] = True
    return out


def reset_for_tests() -> None:
    """单测用：清掉内存里的部分结果与后台任务引用。"""
    _partial.clear()
    _computed.clear()
    _background.clear()
