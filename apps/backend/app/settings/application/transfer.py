"""设置导入导出。"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import os
from datetime import datetime
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.ingest.excludes import normalize_excludes, set_exclude_globs
from app.library.application.workbench import save_channels
from app.library.domain.models import ResourceType
from app.scrape.application import providers as scrape_providers
from app.settings.application import secrets as secret_store
from app.settings.application.errors import SettingsError
from app.settings.application.schemas import (
    EncryptedSecrets,
    NetworkSettingsOut,
    SECRETS_ENCRYPTION_FORMAT,
    SECRETS_KDF_ITERATIONS,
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
from app.library.application.watch_manager import watch_manager

MIN_SECRETS_PASSPHRASE_LENGTH = 8


def _derive_export_key(passphrase: str, salt: bytes, iterations: int) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations
    )
    return base64.urlsafe_b64encode(kdf.derive(passphrase.encode("utf-8")))


def encrypt_export_secrets(
    secrets: dict[str, str], passphrase: str
) -> EncryptedSecrets:
    """把凭证字典加密成可放进导出文件的信封（口令不参与落盘）。"""
    salt = os.urandom(16)
    key = _derive_export_key(passphrase, salt, SECRETS_KDF_ITERATIONS)
    payload = json.dumps(secrets, ensure_ascii=False, separators=(",", ":"))
    token = Fernet(key).encrypt(payload.encode("utf-8"))
    return EncryptedSecrets(
        format=SECRETS_ENCRYPTION_FORMAT,
        iterations=SECRETS_KDF_ITERATIONS,
        salt=base64.urlsafe_b64encode(salt).decode("ascii"),
        token=token.decode("ascii"),
    )


def decrypt_export_secrets(
    envelope: EncryptedSecrets, passphrase: str
) -> dict[str, str]:
    """解开导出信封；口令错误/文件被改动统一报 400，不区分原因。"""
    try:
        salt = base64.urlsafe_b64decode(envelope.salt.encode("ascii"))
        if len(salt) < 8:
            raise ValueError("salt too short")
        key = _derive_export_key(passphrase, salt, envelope.iterations)
        raw = Fernet(key).decrypt(envelope.token.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
    except (
        InvalidToken,
        ValueError,
        TypeError,
        UnicodeDecodeError,
        binascii.Error,
        json.JSONDecodeError,
    ) as exc:
        raise SettingsError("凭证口令错误或文件已损坏", 400) from exc
    if not isinstance(data, dict) or any(
        not isinstance(key, str) or not isinstance(value, str)
        for key, value in data.items()
    ):
        raise SettingsError("凭证文件内容无效", 400)
    return data


def _current_secrets() -> dict[str, str]:
    """当前生效的凭证（含环境变量值；环境变量值导入时会被拒绝回写）。"""
    secrets: dict[str, str] = {}
    tmdb = secret_store.tmdb_api_key()
    if tmdb:
        secrets["tmdb"] = tmdb
    bangumi = secret_store.bangumi_token()
    if bangumi:
        secrets["bangumi"] = bangumi
    mikan = secret_store.mikan_base_url()
    if mikan and mikan != secret_store.DEFAULT_MIKAN:
        secrets["mikan"] = mikan
    return secrets


async def export_settings(
    session: AsyncSession,
    db_path: Path,
    backend_version: str,
    *,
    include_secrets: bool = False,
    passphrase: str | None = None,
) -> SettingsExport:
    """导出可迁移设置。

    默认**不携带任何凭证**（secrets 恒为空）。只有显式 `include_secrets=True`
    且提供至少 8 位口令时，才把凭证用口令派生密钥（PBKDF2-HMAC-SHA256）+
    Fernet 加密后写入 `secrets_encrypted`；导出文件里不会出现明文凭证。
    """
    from app.settings.application import service as settings_service

    view = await settings_service.get_view(session, db_path, backend_version)
    encrypted: EncryptedSecrets | None = None
    if include_secrets:
        password = passphrase or ""
        if len(password.strip()) < MIN_SECRETS_PASSPHRASE_LENGTH:
            raise SettingsError(
                f"导出凭证需要至少 {MIN_SECRETS_PASSPHRASE_LENGTH} 位口令", 400
            )
        encrypted = encrypt_export_secrets(_current_secrets(), password)
    return SettingsExport(
        exported_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        providers=scrape_providers.enabled_providers(),
        channels=view.consume.channels,
        watch_dirs=view.watch.dirs,
        watch_excludes=view.watch.excludes,
        parse=view.parse,
        network=view.network,
        secrets={},
        secrets_encrypted=encrypted,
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
    # 先解开凭证（在写入任何设置之前）；口令错误不会留下半导入状态。
    requested_secrets: dict[str, str] = {}
    if body.secrets_encrypted is not None:
        password = body.passphrase or ""
        if not password:
            raise SettingsError("此文件的凭证已加密，请输入导出时设置的口令", 400)
        requested_secrets.update(
            decrypt_export_secrets(body.secrets_encrypted, password)
        )
    # 旧版导出文件的明文 secrets 继续兼容；同时出现时以旧字段为准。
    if body.secrets:
        requested_secrets.update(body.secrets)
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
    if requested_secrets:
        if "tmdb" in requested_secrets:
            if env_tmdb_key():
                raise SettingsError("TMDB Key 由环境变量提供，不能导入", 400)
            value = str(requested_secrets.get("tmdb") or "").strip()
            blob = seal_blob({"apiKey": value} if value else {}, db_path, ("apiKey",))
            await repo.put_json(KEY_TMDB, blob)
            remember(KEY_TMDB, {"apiKey": value} if value else {})
        if "bangumi" in requested_secrets:
            if env_bangumi_token():
                raise SettingsError("Bangumi Token 由环境变量提供，不能导入", 400)
            value = str(requested_secrets.get("bangumi") or "").strip()
            blob = seal_blob(
                {"accessToken": value} if value else {}, db_path, ("accessToken",)
            )
            await repo.put_json(KEY_BANGUMI, blob)
            remember(KEY_BANGUMI, {"accessToken": value} if value else {})
        if "mikan" in requested_secrets:
            value = str(requested_secrets.get("mikan") or "").strip().rstrip("/")
            if value:
                settings_service._assert_http_url(value)
            await repo.put_json(KEY_MIKAN, {"baseUrl": value} if value else {})
            remember(KEY_MIKAN, {"baseUrl": value} if value else {})
    return await settings_service.get_view(session, db_path, backend_version)
