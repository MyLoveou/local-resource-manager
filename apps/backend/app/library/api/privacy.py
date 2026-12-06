"""隐私库 API：状态、密码、解锁/锁定。

隐私资源仍然是普通 `resources` 行（`private=1`），不复制文件：锁定态下
所有浏览接口都过滤掉它们，解锁后它们回到原库原本的位置；隐私库内的列表
复用 GET /library/resources?private=true（该参数要求解锁态）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application import privacy as privacy_service
from app.library.application.privacy_schemas import (
    PrivacyPasswordIn,
    PrivacyState,
    PrivacyUnlockIn,
)
from app.shared.db.db import get_session

router = APIRouter(prefix="/privacy", tags=["library-privacy"])


@router.get("", response_model=PrivacyState)
async def get_privacy_state(session: AsyncSession = Depends(get_session)) -> PrivacyState:
    """隐私库状态：是否已设置密码、当前是否解锁、空闲超时分钟数。"""
    return await privacy_service.state(session)


@router.post("/password", response_model=PrivacyState)
async def set_privacy_password(
    body: PrivacyPasswordIn,
    session: AsyncSession = Depends(get_session),
) -> PrivacyState:
    """首次设置或修改隐私密码（修改需提供旧密码），成功后立即解锁。"""
    return await privacy_service.set_password(session, body.password, body.current_password)


@router.post("/unlock", response_model=PrivacyState)
async def unlock_privacy(
    body: PrivacyUnlockIn,
    session: AsyncSession = Depends(get_session),
) -> PrivacyState:
    """校验密码后解锁：隐藏内容重新出现在原库中。"""
    return await privacy_service.unlock(session, body.password)


@router.post("/lock", response_model=PrivacyState)
async def lock_privacy(session: AsyncSession = Depends(get_session)) -> PrivacyState:
    """立即锁定，隐藏内容从各库中消失。"""
    await privacy_service.require_configured(session)
    return privacy_service.lock()
