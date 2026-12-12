"""小说 OCR：引擎探测 + 后台识别任务（请求不再等待识别）。

- `POST /novel/ocr`：命中缓存直接返回全文；否则建 `ocr_text` 任务并立即返回 task_id。
- `GET /novel/ocr/tasks/{task_id}`：三态/进度/结果查询（前端轮询）。
- `POST /novel/ocr/tasks/{task_id}/retry`：失败/中断后重试。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.ocr import (
    MAX_PAGES,
    SUPPORTED_LANGUAGES,
    available_languages,
    tesseract_path,
)
from app.library.application.ocr_jobs import (
    ENGINE_TESSERACT,
    ensure_job,
    job_state,
    retry_job,
)
from app.shared.db.db import get_session
from app.shared.models import StrictApiModel

router = APIRouter(prefix='/novel/ocr', tags=['library'])

DOWNLOAD_URL = 'https://github.com/UB-Mannheim/tesseract/wiki'


class OcrEngine(StrictApiModel):
    installed: bool
    version: str | None = None
    path: str | None = None
    languages: list[str] = []
    download_url: str = DOWNLOAD_URL


@router.get('/engine')
async def get_ocr_engine() -> OcrEngine:
    path = shutil.which('tesseract')
    if path is None:
        return OcrEngine(installed=False)
    version: str | None = None
    try:
        result = subprocess.run(
            [path, '--version'], capture_output=True, text=True, timeout=5, check=False
        )
        first = (result.stdout or result.stderr or '').splitlines()
        if first:
            version = first[0].strip()
    except (OSError, subprocess.SubprocessError):
        version = None
    languages: list[str] = []
    try:
        result = subprocess.run(
            [path, '--list-langs'], capture_output=True, text=True, timeout=5, check=False
        )
        lines = (result.stdout or '').splitlines()
        languages = [line.strip() for line in lines[1:] if line.strip()]
    except (OSError, subprocess.SubprocessError):
        languages = []
    return OcrEngine(installed=True, version=version, path=path, languages=languages)


class OcrRequest(StrictApiModel):
    resource_id: int = Field(ge=1)
    language: str = 'chi_sim'
    psm: int = Field(default=3, ge=1, le=13)
    max_pages: int = Field(default=MAX_PAGES, ge=1, le=MAX_PAGES)


class OcrPage(StrictApiModel):
    index: int
    text: str


class OcrResult(StrictApiModel):
    pages: list[OcrPage]
    total_pages: int
    truncated: bool
    text: str
    cached: bool = False


class OcrStarted(StrictApiModel):
    """识别已排队：前端拿 task_id 轮询进度。"""

    task_id: str
    state: str
    engine: str
    cached: bool = False


class OcrTaskOut(StrictApiModel):
    task_id: str
    engine: str
    state: str
    done: int = 0
    total: int = 0
    percent: float = 0.0
    error: str | None = None
    pages: list[OcrPage] | None = None
    text: str | None = None
    total_pages: int = 0
    truncated: bool = False
    failed_pages: list[int] = []
    cached: bool = False
    retryable: bool = False


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


async def _primary_file(rid: int, session: AsyncSession) -> tuple[Path, str]:
    row = (
        await session.execute(
            text(
                'SELECT r.type, f.path, f.sha256 FROM resources r '
                "JOIN files f ON f.resource_id = r.id AND f.role = 'primary' "
                "WHERE r.id = :rid AND r.status = 'active' LIMIT 1"
            ),
            {'rid': rid},
        )
    ).first()
    if row is None:
        raise HTTPException(404, '小说不存在或没有主文件')
    if row.type != 'novel':
        raise HTTPException(422, '该资源不是小说')
    path = Path(row.path)
    if not path.is_file():
        raise HTTPException(404, '小说文件不存在')
    sha = str(row.sha256 or '') or await asyncio.to_thread(_sha256, path)
    return path, sha


async def _cached_result(
    session: AsyncSession,
    rid: int,
    sha: str,
    language: str,
    psm: int,
    max_pages: int,
) -> OcrResult | None:
    row = (
        await session.execute(
            text(
                'SELECT pages_json, total_pages, truncated, text FROM novel_ocr_cache '
                'WHERE resource_id = :rid AND sha256 = :sha AND language = :language '
                'AND psm = :psm AND max_pages = :max_pages'
            ),
            {
                'rid': rid,
                'sha': sha,
                'language': language,
                'psm': psm,
                'max_pages': max_pages,
            },
        )
    ).first()
    if row is None:
        return None
    pages = json.loads(str(row[0] or '[]'))
    return OcrResult(
        pages=[OcrPage(index=index, text=str(item)) for index, item in enumerate(pages)],
        total_pages=int(row[1]),
        truncated=bool(row[2]),
        text=str(row[3]),
        cached=True,
    )


@router.post('')
async def ocr_novel(
    payload: OcrRequest, session: AsyncSession = Depends(get_session)
) -> OcrResult | OcrStarted:
    if payload.language not in SUPPORTED_LANGUAGES:
        raise HTTPException(422, f'不支持的语言：{payload.language}')
    path, sha = await _primary_file(payload.resource_id, session)
    cached = await _cached_result(
        session, payload.resource_id, sha, payload.language, payload.psm, payload.max_pages
    )
    if cached is not None:
        return cached
    # 依赖未安装/未启用时保持既有降级：直接 422，而不是建一个注定失败的任务
    if tesseract_path() is None:
        raise HTTPException(422, '未检测到 Tesseract，请先安装并加入 PATH')
    available = await asyncio.to_thread(available_languages)
    if payload.language not in available:
        raise HTTPException(422, f'Tesseract 未安装语言包：{payload.language}')
    job = await ensure_job(
        session,
        resource_id=payload.resource_id,
        path=path,
        sha=sha,
        engine=ENGINE_TESSERACT,
        params={
            'language': payload.language,
            'psm': payload.psm,
            'max_pages': payload.max_pages,
        },
        title=f'识别小说：{path.name}',
    )
    if job.get('state') == 'done':
        # 并发请求刚好完成：直接给结果，前端无需再轮询
        return OcrResult(
            pages=[
                OcrPage(index=index, text=str(item))
                for index, item in enumerate(job.get('pages') or [])
            ],
            total_pages=int(job.get('total_pages') or 0),
            truncated=bool(job.get('truncated')),
            text=str(job.get('text') or ''),
            cached=bool(job.get('cached')),
        )
    return OcrStarted(
        task_id=str(job['task_id']),
        state=str(job['state']),
        engine=str(job['engine']),
        cached=bool(job.get('cached')),
    )


def _task_out(task: dict) -> OcrTaskOut:
    return OcrTaskOut(
        task_id=str(task['task_id']),
        engine=str(task.get('engine') or ENGINE_TESSERACT),
        state=str(task.get('state') or 'queued'),
        done=int(task.get('done') or 0),
        total=int(task.get('total') or 0),
        percent=float(task.get('percent') or 0.0),
        error=task.get('error'),
        pages=(
            [
                OcrPage(index=index, text=str(item))
                for index, item in enumerate(task.get('pages') or [])
            ]
            if task.get('pages') is not None
            else None
        ),
        text=task.get('text'),
        total_pages=int(task.get('total_pages') or 0),
        truncated=bool(task.get('truncated')),
        failed_pages=[int(index) for index in (task.get('failed_pages') or [])],
        cached=bool(task.get('cached')),
        retryable=bool(task.get('retryable')),
    )


@router.get('/tasks/{task_id}')
async def get_ocr_task(
    task_id: str, session: AsyncSession = Depends(get_session)
) -> OcrTaskOut:
    task = await job_state(session, task_id)
    if task is None:
        raise HTTPException(404, '识别任务不存在')
    return _task_out(task)


@router.post('/tasks/{task_id}/retry')
async def retry_ocr_task(
    task_id: str, session: AsyncSession = Depends(get_session)
) -> OcrTaskOut:
    task = await retry_job(session, task_id)
    if task is None:
        raise HTTPException(409, '任务不可重试（可能仍在运行或已完成）')
    return _task_out(task)
