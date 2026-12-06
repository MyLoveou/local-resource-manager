"""设置导入导出。"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.ingest.excludes import normalize_excludes, set_exclude_globs
from app.library.application.workbench import save_channels
from app.library.domain.models import ResourceType
from app.scrape.application import providers as scrape_providers
from app.settings.application import secrets as secret_store
from app.settings.application.errors import SettingsError
from app.settings.application.schemas import (
    NetworkSettingsOut,
    SettingsExport,
    SettingsImport,
    SettingsView,
)
from app.settings.application.secrets import (
    env_bangumi_token,
    env_tmdb_key,
    remember,
)
from app.settings.application.watch_dirs import normalize_watch_dirs
from app.settings.domain.constants import (
    KEY_BANGUMI,
    KEY_MIKAN,
    KEY_NETWORK,
    KEY_SCRAPE_PROVIDERS,
    KEY_TMDB,
    KEY_WATCH,
)
from app.settings.infrastructure.settings_repo import SettingsRepository
from app.shared.secret_box import seal_blob
from app.shared.utils.watch_manager import watch_manager


async def export_settings(
    session: AsyncSession, db_path: Path, backend_version: str
) -> SettingsExport:
    """导出可迁移设置；凭证按当前生效值导出（环境变量值不会被回写）。"""
    from app.settings.application import service as settings_service

    view = await settings_service.get_view(session, db_path, backend_version)
    secrets: dict[str, str] = {}
    if secret_store.tmdb_api_key():
        secrets["tmdb"] = secret_store.tmdb_api_key()
    if secret_store.bangumi_token():
        secrets["bangumi"] = secret_store.bangumi_token()
    mikan = secret_store.mikan_base_url()
    if mikan and mikan != secret_store.DEFAULT_MIKAN:
        secrets["mikan"] = mikan
    return SettingsExport(
        exported_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        providers=scrape_providers.enabled_providers(),
        channels=view.consume.channels,
        watch_dirs=view.watch.dirs,
        watch_excludes=view.watch.excludes,
        parse=view.parse,
        network=view.network,
        secrets=secrets,
    )


async def import_settings(
    session: AsyncSession,
    body: SettingsImport,
    db_path: Path,
    backend_version: str,
) -> SettingsView:
    """合并导入设置；不删除未提交的项，凭证重新加密落盘。"""
    from app.settings.application import service as settings_service

    if body.version != 1:
        raise SettingsError("不支持的设置文件版本", 400)
    repo = SettingsRepository(session)
    if body.providers is not None:
        flags = scrape_providers.enabled_providers()
        for key, value in body.providers.items():
            if key in flags and isinstance(value, bool):
                flags[key] = value
        await repo.put_json(KEY_SCRAPE_PROVIDERS, flags)
        scrape_providers.configure(flags)
    if body.channels is not None:
        payload = {key: value.model_dump() for key, value in body.channels.items()}
        await save_channels(session, payload)
    if body.watch_dirs is not None or body.watch_excludes is not None:
        if settings_service.env_watch_dirs():
            raise SettingsError("监视目录由环境变量提供，不能导入", 400)
        current = await repo.get_json(KEY_WATCH)
        dirs = (
            normalize_watch_dirs(body.watch_dirs)
            if body.watch_dirs is not None
            else normalize_watch_dirs(current.get("dirs") or {})
        )
        excludes = (
            normalize_excludes(body.watch_excludes)
            if body.watch_excludes is not None
            else normalize_excludes(current.get("excludes") or [])
        )
        await repo.put_json(KEY_WATCH, {"dirs": dirs, "excludes": excludes})
        set_exclude_globs(excludes)
        applied = {ResourceType(key): values for key, values in dirs.items()}
        await asyncio.to_thread(watch_manager.apply, applied)
    if body.network is not None:
        current_network = await settings_service.load_network(session)
        merged_network = current_network.model_dump()
        for key, value in body.network.model_dump(exclude_unset=True).items():
            if value is not None:
                merged_network[key] = value
        network = NetworkSettingsOut(**merged_network)
        await repo.put_json(KEY_NETWORK, network.model_dump())
        settings_service.apply_network(network)
    if body.parse is not None:
        await settings_service.patch_parse(session, body.parse, db_path, backend_version)
    if body.secrets:
        if "tmdb" in body.secrets:
            if env_tmdb_key():
                raise SettingsError("TMDB Key 由环境变量提供，不能导入", 400)
            value = str(body.secrets.get("tmdb") or "").strip()
            blob = seal_blob({"apiKey": value} if value else {}, db_path, ("apiKey",))
            await repo.put_json(KEY_TMDB, blob)
            remember(KEY_TMDB, {"apiKey": value} if value else {})
        if "bangumi" in body.secrets:
            if env_bangumi_token():
                raise SettingsError("Bangumi Token 由环境变量提供，不能导入", 400)
            value = str(body.secrets.get("bangumi") or "").strip()
            blob = seal_blob(
                {"accessToken": value} if value else {}, db_path, ("accessToken",)
            )
            await repo.put_json(KEY_BANGUMI, blob)
            remember(KEY_BANGUMI, {"accessToken": value} if value else {})
        if "mikan" in body.secrets:
            value = str(body.secrets.get("mikan") or "").strip().rstrip("/")
            if value:
                settings_service._assert_http_url(value)
            await repo.put_json(KEY_MIKAN, {"baseUrl": value} if value else {})
            remember(KEY_MIKAN, {"baseUrl": value} if value else {})
    return await settings_service.get_view(session, db_path, backend_version)
