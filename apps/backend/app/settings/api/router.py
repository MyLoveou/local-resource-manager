"""设置路由。"""

import asyncio
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.application.jobs import jobs as ai_jobs
from app.library.infrastructure.import_job_store import job_store as import_jobs

from app.settings.application.errors import SettingsError
from app.settings.application.relocate import release_relocation, run_reserved_relocation, relocation_status
from app.settings.application.schemas import (
    ConsumeSettingsPatch,
    NetworkSettingsPatch,
    ParseRulesPatch,
    RelocateRequest,
    RelocateResult,
    RelocateStatusOut,
    RestorePrepareRequest,
    RestorePrepareResult,
    ScrapeSettingsPatch,
    SettingsExport,
    SettingsExportRequest,
    SettingsImport,
    SystemSettingPatch,
    WatchSettingsPatch,
)
from app.settings.application.schemas import ReleaseRelocationRequest
from app.settings.application.service import (
    backup_database,
    backup_library,
    get_view,
    patch_consume,
    patch_network,
    patch_parse,
    patch_scrape,
    patch_watch,
    pathc_system_settings,
)
from app.settings.application.transfer import export_settings, import_settings
from app.settings.application.restore import prepare_restore
from app.shared.config import settings
from app.shared.db.db import get_session
from app.shared.log import logger
from app.shared.maintenance import reserve_relocation
router = APIRouter()
_VERSION = os.environ.get("BACKEND_VERSION", "0.0.0")


def _err(exc: SettingsError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("")
@router.get("/")
async def get_settings(session: AsyncSession = Depends(get_session)):
    return await get_view(session, settings.db_path, _VERSION)

# 更新刮削设置
@router.patch("/scrape")
async def patch_scrape_settings(
    body: ScrapeSettingsPatch,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await patch_scrape(session, body, settings.db_path, _VERSION)
    except SettingsError as exc:
        raise _err(exc) from exc

# 更新消费渠道设置
@router.patch("/consume")
async def patch_consume_settings(
    body: ConsumeSettingsPatch,
    session: AsyncSession = Depends(get_session),
):
    return await patch_consume(session, body, settings.db_path, _VERSION)

# 备份库
@router.post("/backup")
async def post_backup():
    try:
        return await asyncio.to_thread(backup_database, settings.db_path)
    except SettingsError as exc:
        raise _err(exc) from exc


@router.post("/backup/full")
async def post_backup_full(session: AsyncSession = Depends(get_session)):
    try:
        view = await get_view(session, settings.db_path, _VERSION)
        return await asyncio.to_thread(
            backup_library, settings.db_path, Path(view.system.backup_dir)
        )
    except SettingsError as exc:
        raise _err(exc) from exc


@router.post("/restore/prepare", response_model=RestorePrepareResult)
async def post_restore_prepare(body: RestorePrepareRequest):
    try:
        pending = await asyncio.to_thread(
            prepare_restore, settings.db_path, Path(body.path)
        )
        return RestorePrepareResult(path=str(pending), restart_required=True)
    except SettingsError as exc:
        raise _err(exc) from exc

# 更新设置
@router.patch("/system")
async def pathc_settings(body: SystemSettingPatch, session: AsyncSession = Depends(get_session)):
    logger.info('patch_settings: %s', body)
    try:
        return await pathc_system_settings(session, body, settings.db_path, _VERSION)
    except SettingsError as exc:
        # 例：数据库路径不能在线修改、已有资源不能直接换资源库路径。
        # 不捕获会被全局兜底成 500 "internal error"，用户看不到真实原因。
        raise _err(exc) from exc


@router.post("/relocate", response_model=RelocateResult)
async def post_relocate(body: RelocateRequest):
    """迁移数据目录：复制库与资源到空目录并改写路径，重启后生效。"""
    try:
        if ai_jobs.has_active() or import_jobs.is_running():
            raise SettingsError("还有进行中的导入或 AI 任务，请等它们结束后再迁移", 409)
        if not reserve_relocation():
            raise SettingsError("已有后台写入或迁移正在进行，请等它结束", 409)
        return await asyncio.shield(asyncio.to_thread(
            run_reserved_relocation, settings.db_path, body.target_dir, wait_for_switch=True,
        ))
    except SettingsError as exc:
        raise _err(exc) from exc


@router.get("/relocate/status", response_model=RelocateStatusOut)
async def get_relocate_status():
    return RelocateStatusOut(**relocation_status())


@router.post("/relocate/release", status_code=204)
async def post_release_relocation(body: ReleaseRelocationRequest):
    try:
        release_relocation(body.release_token)
    except SettingsError as exc:
        raise _err(exc) from exc

@router.patch("/network")
async def patch_network_settings(
    body: NetworkSettingsPatch,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await patch_network(session, body, settings.db_path, _VERSION)
    except SettingsError as exc:
        raise _err(exc) from exc


@router.get("/export", response_model=SettingsExport)
async def export_settings_file(session: AsyncSession = Depends(get_session)):
    try:
        # 默认导出不含任何凭证；显式导出凭证走下面的 POST（必须带口令，加密落盘）
        return await export_settings(session, settings.db_path, _VERSION)
    except SettingsError as exc:
        raise _err(exc) from exc


@router.post("/export", response_model=SettingsExport)
async def export_settings_with_credentials(
    body: SettingsExportRequest, session: AsyncSession = Depends(get_session)
):
    try:
        return await export_settings(
            session,
            settings.db_path,
            _VERSION,
            include_secrets=True,
            passphrase=body.passphrase,
        )
    except SettingsError as exc:
        raise _err(exc) from exc


@router.post("/import", response_model=dict)
async def import_settings_file(
    body: SettingsImport,
    session: AsyncSession = Depends(get_session),
):
    try:
        view = await import_settings(session, body, settings.db_path, _VERSION)
        return view.model_dump()
    except SettingsError as exc:
        raise _err(exc) from exc


# 更新监视目录
@router.patch("/watch")
async def patch_watch_settings(
    body: WatchSettingsPatch,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await patch_watch(session, body, settings.db_path, _VERSION)
    except SettingsError as exc:
        raise _err(exc) from exc

# 更新视频文件名解析规则
@router.patch("/parse")
async def patch_parse_settings(
    body: ParseRulesPatch,
    session: AsyncSession = Depends(get_session),
):
    try:
        return await patch_parse(session, body, settings.db_path, _VERSION)
    except SettingsError as exc:
        raise _err(exc) from exc
