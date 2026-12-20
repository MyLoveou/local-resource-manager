"""导入任务 API。"""

import asyncio
from pathlib import Path
from dataclasses import replace

from fastapi import APIRouter, HTTPException

from app.library.application.revise_import import assign_files
from app.library.application.import_rules import load_rules
from app.library.application.importers import importer_for
from app.library.application.import_service import ImportService
from app.library.application.ingest.fingerprint import hash_file
from app.library.application.confirmed_import import (
    ConfirmedImport, ExpiredImportPlan, consume_plan, load_plan, save_plan, source_manifest,
)
from app.library.application.packages.layouts import layout_for
from app.library.application.preview_schemas import (
    ImportPreviewIn, PlanRevision,
    IgnoredFileOut,
    ImportPreviewOut,
    PreviewEpisodeOut,
    PreviewExtraOut,
    PreviewSeasonOut,
)
from app.library.application.schemas import (
    ImportCreate,
    ImportJob,
    ImportJobCreated,
    SourceKind,
)
from app.library.application.import_preview import summarize
from app.library.application.series_title import ai_title_for
from app.library.infrastructure.repositories import ResourceRepository
from app.library.infrastructure.import_job_store import ImportJobState, job_store
from app.shared import tasks
from app.shared.db.db import get_session_factory
from app.shared.fs.file_ops import get_import_storage_mode
from app.shared.log import logger
from app.shared.maintenance import end_write, try_begin_write
from app.library.domain.type_profile import COMIC_ARCHIVE_EXTENSIONS, ingest_kind, is_series_type, profile_for

router = APIRouter(prefix="/imports", tags=["library-imports"])
_import_tasks: set[asyncio.Task[None]] = set()


def _import_finished(task: asyncio.Task[None]) -> None:
    _import_tasks.discard(task)
    end_write()


def validate_import(body: ImportCreate) -> str | None:
    """返回错误文案；合法则 None。"""
    profile = profile_for(body.type)
    if importer_for(body.type) is None or layout_for(body.type) is None or profile is None:
        return "unsupported type"
    storage = body.storage_kind or profile.default_storage
    if storage not in profile.allowed_storage:
        return "unsupported storageKind"
    if profile.ingest_kind == "series" and body.source_kind != SourceKind.DIRECTORY:
        return "series import requires a directory"
    if (
        profile.ingest_kind == "package"
        and body.source_kind != SourceKind.DIRECTORY
        and not (
            profile.allows_file_source
            and body.source_kind == SourceKind.FILE
            and all(Path(p).suffix.lower() in COMIC_ARCHIVE_EXTENSIONS for p in body.paths)
        )
    ):
        return "package import requires a directory"
    if body.source_kind == SourceKind.DIRECTORY:
        if len(body.paths) != 1:
            return "directory import requires exactly one path"
        if not Path(body.paths[0]).is_dir():
            return "path is not a directory"
        return None
    for raw in body.paths:
        if not Path(raw).is_file():
            return "path is not a file"
    return None


def _to_dto(job: ImportJobState) -> ImportJob:
    return ImportJob(
        job_id=job.id,
        task_id=job.task_id,
        cancelable=job.cancel_supported and not job.cancel_requested,
        cancel_requested=job.cancel_requested,
        status=job.status,
        phase=job.phase,
        total=job.total,
        done=job.done,
        percent=job.percent,
        eta_seconds=job.eta_seconds,
        speed_mbps=job.speed_mbps,
        imported=job.imported,
        skipped_duplicate=job.skipped_duplicate,
        skipped_error=job.skipped_error,
        error=job.error,
        message=job.message,
        code=job.code,
        details=list(job.details),
    )


async def _execute(job: ImportJobState, body: ImportCreate, confirmed: ConfirmedImport | None = None) -> None:
    task_id: str | None = None
    failure: str | None = None
    cancelled = False
    try:
        job_store.mark_running(job)
        factory = get_session_factory()
        title = Path(body.paths[0]).name if body.paths else "导入"
        async with factory() as session:
            task_id = job.task_id or await tasks.create(
                session,
                kind=tasks.KIND_IMPORT,
                title=f"导入 · {title}",
                dedupe_key=f"import:{body.paths[0] if body.paths else ''}",
                total=0,
                payload=body.model_dump(mode="json", by_alias=True),
            )
            if task_id is None:
                raise RuntimeError("无法登记导入任务，请检查任务列表后重试")
            job.task_id = task_id
            job.cancel_supported = ingest_kind(body.type) == "file"
            await tasks.start(session, task_id)
        service = ImportService(
            session_factory=factory, storage_mode=get_import_storage_mode()
        )
        monitor = asyncio.create_task(_mirror_progress(job, task_id, factory))
        try:
            await service.run(
                job, body.type, body.source_kind.value, body.paths,
                storage_kind=body.storage_kind.value if body.storage_kind else None,
                timeline_visible=body.timeline_visible,
                map_visible=body.map_visible,
                category_ids=body.category_ids,
                tag_names=body.tag_names,
                **({'confirmed': confirmed} if confirmed else {}),
            )
            cancelled = job.cancel_requested
        finally:
            job.cancel_supported = False
            monitor.cancel()
            await asyncio.gather(monitor, return_exceptions=True)
    except asyncio.CancelledError:
        cancelled = True
        failure = "cancelled"
        raise
    except Exception as exc:
        failure = str(exc) or type(exc).__name__
        logger.exception("导入任务失败 job=%s", job.id)
    finally:
        await job_store.finish(job, failed=failure, cancelled=cancelled)
        if task_id is not None:
            try:
                async with factory() as session:
                    if cancelled:
                        await tasks.cancel(session, task_id)
                    elif failure is not None:
                        await tasks.fail(session, task_id, failure)
                    else:
                        await tasks.finish(session, task_id)
            except Exception:
                logger.exception("导入任务状态同步失败 job=%s task=%s", job.id, task_id)


async def _mirror_progress(job: ImportJobState, task_id: str | None, factory) -> None:
    """把内存里的导入进度同步到 tasks 表，首页才能看到。"""
    if task_id is None:
        return
    while True:
        try:
            async with factory() as session:
                await tasks.progress(
                    session,
                    task_id,
                    done=job.done,
                    total=job.total,
                    percent=job.percent,
                )
        except Exception:  # noqa: BLE001 - 记账失败不影响导入
            pass
        await asyncio.sleep(1.0)


@router.post("/preview", response_model=ImportPreviewOut)
async def preview_import(body: ImportPreviewIn) -> ImportPreviewOut:
    """预览系列结构，保存已展示的标题、归档和源文件快照。"""
    root = Path(body.path).resolve()
    if not root.is_dir():
        raise HTTPException(status_code=400, detail="path is not a directory")
    importer = importer_for(body.type)
    if not is_series_type(body.type) or importer is None:
        raise HTTPException(status_code=400, detail="series preview requires a series resource type")
    manifest = await asyncio.to_thread(source_manifest, root)
    videos = sorted(await asyncio.to_thread(importer.collect, SourceKind.DIRECTORY.value, [root]))
    if not videos:
        return ImportPreviewOut(ok=False, code="no_videos", message="目录里没有视频文件")
    factory = get_session_factory()
    async with factory() as session:
        resources = ResourceRepository(session)
        rules = await load_rules(session)
        matches = await asyncio.to_thread(rules.classify_reasons, videos, root)
        explained = await ImportService(session_factory=factory).plan_series(resources, root, [p for p in videos if p not in matches])
        if matches:
            explained = replace(explained, details=(*explained.details, *(f'{p.relative_to(root)} · {match.label}' for p, match in matches.items())))
        title = await ai_title_for(root, resources)
        plan = ConfirmedImport(str(root), body.type.value, title, explained, manifest, {},
                               tuple(path.relative_to(root).as_posix() for path in videos))
        return await _save_preview(session, resources, plan)


@router.post("/preview/{draft_id}", response_model=ImportPreviewOut)
async def revise_import(draft_id: str, body: PlanRevision) -> ImportPreviewOut:
    factory = get_session_factory()
    async with factory() as session:
        plan = await load_plan(session, draft_id)
        if plan is None or not plan.source_files:
            raise HTTPException(409, detail="预览已过期，请重新选择目录")
        if changed := await asyncio.to_thread(plan.changed_files):
            return ImportPreviewOut(ok=False, code='plan_source_changed', message='导入源已变化，请重新预览', details=changed)
        try:
            explained = assign_files(plan, body.files)
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        return await _save_preview(session, ResourceRepository(session), replace(plan, explained=explained), replaces=draft_id)


async def _save_preview(session, resources, plan: ConfirmedImport, *, replaces: str | None = None) -> ImportPreviewOut:
    explained = plan.explained
    root = Path(plan.root)
    duplicates = []
    seen = {}
    digests = {}
    for item in explained.items:
        name = item.src.relative_to(root).as_posix()
        try:
            digest, _ = await asyncio.to_thread(hash_file, item.src)
        except OSError:
            raise HTTPException(409, detail=f"无法读取文件，请重新预览：{name}") from None
        digests[name] = digest
        if digest in seen:
            duplicates.extend((seen[digest], name))
        elif await resources.file_exists_by_sha256(digest):
            duplicates.append(name)
        seen[digest] = name
    if changed := await asyncio.to_thread(plan.changed_files):
        return ImportPreviewOut(ok=False, code='plan_source_changed', message='导入源已变化，请重新预览', details=changed)
    rules = await load_rules(session)
    source_root = Path(plan.root)
    matches = await asyncio.to_thread(
        rules.classify_reasons, [source_root / file for file in plan.source_files], source_root
    )
    ignored = [
        IgnoredFileOut(file=file, reason=matches[source_root / file].code)
        for file in plan.source_files
        if source_root / file in matches
    ]
    confirmable = explained.ok and not duplicates
    await session.rollback()
    try:
        draft_id = await save_plan(session, replace(plan, digests=digests, confirmable=confirmable), replaces=replaces)
    except ExpiredImportPlan as exc:
        raise HTTPException(409, detail=str(exc)) from exc
    summary = summarize(list(explained.items), root)
    return ImportPreviewOut(
        ok=explained.ok and not duplicates,
        plan_id=draft_id if confirmable else None,
        draft_id=draft_id,
        source_files=list(plan.source_files),
        title=plan.title,
        duplicates=list(dict.fromkeys(duplicates)),
        code='plan_duplicate' if duplicates else explained.code,
        message='发现重复文件，无法按此计划导入' if duplicates else explained.message,
        details=list(explained.details),
        ignored=ignored,
        total_files=summary.total_files,
        seasons=[
            PreviewSeasonOut(
                season=season,
                episodes=[
                    PreviewEpisodeOut(
                        season=item.season, episode=item.episode, title=item.title, file=item.file
                    )
                    for item in episodes
                ],
            )
            for season, episodes in summary.seasons.items()
        ],
        extras=[PreviewExtraOut(title=item.title, file=item.file) for item in summary.extras],
    )

@router.post("", response_model=ImportJobCreated, status_code=202)
async def create_import(body: ImportCreate) -> ImportJobCreated:
    """创建导入任务（异步复制入库）。"""
    return await submit_import(body)


async def submit_import(body: ImportCreate, *, retry_task_id: str | None = None) -> ImportJobCreated:
    confirmed = None
    if body.plan_id:
        factory = get_session_factory()
        async with factory() as session:
            confirmed = await load_plan(session, body.plan_id)
        if confirmed is None:
            raise HTTPException(409, detail={'code': 'plan_expired', 'message': '导入计划已使用或过期，请重新预览'})
        if not confirmed.confirmable:
            raise HTTPException(409, detail='导入计划含未解决的冲突，请先调整文件归属')
        if (body.type.value != confirmed.resource_type or body.source_kind != SourceKind.DIRECTORY
            or len(body.paths) != 1 or Path(body.paths[0]).resolve() != Path(confirmed.root)):
            raise HTTPException(400, detail='提交内容与导入计划不匹配')
        if changed := await asyncio.to_thread(confirmed.changed_files):
            raise HTTPException(409, detail={'code': 'plan_source_changed', 'message': '导入源已变化，请重新预览', 'files': changed})
    error = validate_import(body)
    if error:
        raise HTTPException(status_code=400, detail=error)
    if is_series_type(body.type) and confirmed is None:
        raise HTTPException(409, detail={'code': 'plan_required', 'message': '请先预览并确认导入计划'})
    job = await job_store.create_if_idle()
    if job is None:
        raise HTTPException(status_code=409, detail="import already running")
    if not try_begin_write():
        await job_store.finish(job, failed='数据目录正在迁移')
        raise HTTPException(409, detail="数据目录迁移期间无法开始导入")
    try:
        if retry_task_id is not None:
            factory = get_session_factory()
            async with factory() as session:
                if not await tasks.requeue_import(session, retry_task_id):
                    raise HTTPException(409, detail='导入任务状态已变化')
            job.task_id = retry_task_id
        if body.plan_id:
            async with factory() as session:
                consumed = await consume_plan(session, body.plan_id)
            if not consumed:
                raise HTTPException(409, detail={'code': 'plan_expired', 'message': '导入计划已使用或过期，请重新预览'})
        task = asyncio.create_task(_execute(job, body, confirmed))
    except BaseException:
        end_write()
        await job_store.finish(job, failed='导入任务未提交')
        raise
    _import_tasks.add(task)
    task.add_done_callback(_import_finished)
    return ImportJobCreated(job_id=job.id)


@router.get("/{job_id}", response_model=ImportJob)
async def get_import_job(job_id: str) -> ImportJob:
    """导入进度。"""
    job = job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return _to_dto(job)
