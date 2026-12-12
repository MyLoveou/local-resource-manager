"""隐私库 · 密码与解锁用例。

密码只保存 scrypt 派生值（settings KV `privacy`），明文不落盘；解锁态由
`privacy_gate` 在进程内维护。
"""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import TYPE_CHECKING

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application.privacy_schemas import PrivacyState
from app.library.application.schemas import ResourceBatchFailedItem, ResourceBatchResult
from app.library.infrastructure import privacy_gate
from app.settings.infrastructure.settings_repo import SettingsRepository

if TYPE_CHECKING:
    from app.library.infrastructure.repositories_resources import ResourceRepository

KEY = "privacy"
MIN_PASSWORD_LENGTH = 6

# 解锁失败对外只有一句话：不区分「尚未设置密码」与「密码错误」。
INVALID_PASSWORD_DETAIL = "password is incorrect"
THROTTLED_DETAIL = "too many attempts, try again later"

# OWASP 推荐的低成本参数：N=2^14, r=8, p=1，单次约 40ms，足够挡住离线爆破。
_SCRYPT = {"n": 16384, "r": 8, "p": 1, "dklen": 32}


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)


def _encode(password: str) -> dict[str, str]:
    salt = os.urandom(16)
    return {
        "salt": salt.hex(),
        "hash": _derive(password, salt).hex(),
        "algo": "scrypt-16384-8-1",
    }


def _matches(password: str, payload: dict) -> bool:
    try:
        salt = bytes.fromhex(str(payload.get("salt", "")))
        expected = bytes.fromhex(str(payload.get("hash", "")))
    except ValueError:
        return False
    if not salt or not expected:
        return False
    return hmac.compare_digest(_derive(password, salt), expected)


async def _load(session: AsyncSession) -> dict:
    return await SettingsRepository(session).get_json(KEY)


def configure_state(configured: bool) -> PrivacyState:
    """组装对外的隐私状态。"""
    return PrivacyState(
        configured=configured,
        unlocked=privacy_gate.is_unlocked(),
        unlocked_until=privacy_gate.unlocked_until(),
        idle_minutes=privacy_gate.DEFAULT_IDLE_MINUTES,
    )


async def state(session: AsyncSession) -> PrivacyState:
    payload = await _load(session)
    return configure_state(bool(payload.get("hash")))


def _throttled() -> HTTPException | None:
    """退避窗口内直接拒绝；返回 429（带 Retry-After），否则 None。"""
    wait = privacy_gate.retry_after()
    if not wait:
        return None
    return HTTPException(
        status_code=429, detail=THROTTLED_DETAIL, headers={"Retry-After": str(wait)}
    )


async def set_password(
    session: AsyncSession, password: str, current_password: str | None = None
) -> PrivacyState:
    """设置或修改隐私密码（首次设置无需旧密码）；成功后立即解锁。"""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=422, detail="password too short")
    throttled = _throttled()
    if throttled is not None:
        raise throttled
    payload = await _load(session)
    if payload.get("hash") and not (current_password and _matches(current_password, payload)):
        privacy_gate.note_failure()
        raise HTTPException(status_code=403, detail="current password is incorrect")
    await SettingsRepository(session).put_json(KEY, _encode(password))
    privacy_gate.unlock()
    privacy_gate.reset_failures()
    return configure_state(True)


async def unlock(session: AsyncSession, password: str) -> PrivacyState:
    """校验密码后解锁。

    未设置密码与密码错误返回同一条 403（不泄露隐私库是否存在）；连续失败
    达到阈值后进入进程内退避，期间直接 429，不做任何密码比较。
    """
    throttled = _throttled()
    if throttled is not None:
        raise throttled
    payload = await _load(session)
    if not payload.get("hash") or not _matches(password, payload):
        privacy_gate.note_failure()
        raise HTTPException(status_code=403, detail=INVALID_PASSWORD_DETAIL)
    privacy_gate.unlock()
    privacy_gate.reset_failures()
    return configure_state(True)


def lock() -> PrivacyState:
    privacy_gate.lock()
    return configure_state(True)


async def require_configured(session: AsyncSession) -> None:
    payload = await _load(session)
    if not payload.get("hash"):
        raise HTTPException(status_code=409, detail="privacy password is not configured")


async def require_unlocked(session: AsyncSession) -> None:
    payload = await _load(session)
    if not payload.get("hash"):
        raise HTTPException(status_code=409, detail="privacy password is not configured")
    if not privacy_gate.is_unlocked():
        raise HTTPException(status_code=403, detail="privacy vault is locked")


async def batch_private(
    resources: "ResourceRepository", ids: list[int], hide: bool
) -> ResourceBatchResult:
    """批量移入 / 移出隐私库：移入只需已配置密码，移出必须处于解锁态。"""
    if hide:
        await require_configured(resources.session)
    else:
        await require_unlocked(resources.session)
    targets = set(await resources.set_private(ids, hide))
    ok = [rid for rid in ids if rid in targets]
    failed = [
        ResourceBatchFailedItem(id=rid, message="resource not found")
        for rid in ids
        if rid not in targets
    ]
    return ResourceBatchResult(ok=ok, failed=failed)
