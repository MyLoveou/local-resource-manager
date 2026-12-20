"""游戏会话：启动记录、进程心跳与时长统计。

进程识别用 psutil：启动文件本身或同目录下的进程视为在运行。
识别不到时给 90 秒宽限，避免刚启动的加载器切换被误判为结束。
后端每 20 秒轮询一次未结束会话，因此关闭详情面板也能自动记录时长。
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.orm import FileRow, GameSessionRow, ResourceRow
from app.shared.db.db import get_session
from app.shared.log import logger
from app.shared.models import ApiModel

router = APIRouter(tags=["game-sessions"])

_GRACE = timedelta(seconds=90)
_STALE = timedelta(minutes=30)
_POLL_SECONDS = 20


class GameSessionOut(ApiModel):
    id: int
    resource_id: int
    started_at: str
    ended_at: str | None = None
    duration_seconds: int = 0
    current_seconds: int = 0
    active: bool = False
    source: str = "manual"


class GameStatsOut(ApiModel):
    total_seconds: int
    session_count: int
    last_played_at: str | None = None
    last_ended_at: str | None = None
    current_seconds: int = 0
    active: bool = False
    sessions: list[GameSessionOut] = Field(default_factory=list)


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _parse(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _is_active(row: GameSessionRow, now: datetime) -> bool:
    return row.ended_at is None and now - _parse(row.last_seen_at) <= timedelta(minutes=2)


def _current_seconds(row: GameSessionRow, now: datetime) -> int:
    if not _is_active(row, now):
        return 0
    return max(0, int((now - _parse(row.started_at)).total_seconds()))


def _out(row: GameSessionRow, now: datetime) -> GameSessionOut:
    return GameSessionOut(
        id=row.id,
        resource_id=row.resource_id,
        started_at=row.started_at,
        ended_at=row.ended_at,
        duration_seconds=row.duration_seconds,
        current_seconds=_current_seconds(row, now),
        active=_is_active(row, now),
        source=row.source,
    )


async def _game_row(db: AsyncSession, resource_id: int) -> ResourceRow:
    row = await db.get(ResourceRow, resource_id)
    if row is None or row.status != "active":
        raise HTTPException(status_code=404, detail="游戏不存在")
    if row.type != "game":
        raise HTTPException(status_code=422, detail="该资源不是游戏")
    return row


async def _launch_path(db: AsyncSession, resource_id: int) -> Path | None:
    rows = (
        await db.execute(
            select(FileRow).where(FileRow.resource_id == resource_id).order_by(FileRow.id)
        )
    ).scalars()
    files = list(rows)
    launch = next((file for file in files if file.role == "launch"), None)
    primary = next((file for file in files if file.role == "primary"), None)
    chosen = launch or primary
    return Path(chosen.path) if chosen and chosen.path else None


def _process_running(path: Path | None) -> bool:
    if path is None or not path.exists():
        return False
    try:
        import psutil
    except ImportError:  # 打包缺依赖时宁可保持会话，不误删时长
        return True
    target = path.resolve()
    root = target if target.is_dir() else target.parent
    target_text = str(target).lower()
    root_text = str(root).lower()
    for proc in psutil.process_iter(["exe", "cwd"]):
        info = proc.info
        exe = (info.get("exe") or "").lower()
        cwd = (info.get("cwd") or "").lower()
        if exe and exe == target_text:
            return True
        if root != target and (exe.startswith(root_text + "\\") or cwd == root_text):
            return True
        if target.is_dir() and (exe.startswith(root_text + "\\") or cwd.startswith(root_text)):
            return True
    return False


async def _close(db: AsyncSession, row: GameSessionRow, at: datetime, *, manual: bool) -> None:
    end = at if manual else min(at, _parse(row.last_seen_at))
    started = _parse(row.started_at)
    row.ended_at = _iso(end)
    row.duration_seconds = max(0, int((end - started).total_seconds()))
    await db.commit()


async def _open_session(db: AsyncSession, resource_id: int) -> GameSessionRow | None:
    return (
        await db.execute(
            select(GameSessionRow)
            .where(
                GameSessionRow.resource_id == resource_id,
                GameSessionRow.ended_at.is_(None),
            )
            .order_by(GameSessionRow.started_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def has_active_session(db: AsyncSession, resource_id: int) -> bool:
    """游戏正在运行时禁止覆盖存档，避免把正在写入的文件替换掉。"""
    row = await _open_session(db, resource_id)
    if row is None:
        return False
    if await _close_stale(db, row, _now()):
        return False
    return row.ended_at is None


async def _close_stale(db: AsyncSession, row: GameSessionRow, now: datetime) -> bool:
    if row.ended_at is not None:
        return False
    last = _parse(row.last_seen_at)
    limit = _GRACE if now - last <= _STALE else timedelta(0)
    if now - last > limit:
        await _close(db, row, last, manual=False)
        return True
    return False


async def active_resource_ids(db: AsyncSession) -> list[int]:
    """当前有开放会话的游戏资源 id（自动备份定时触发用）。"""
    rows = (
        await db.execute(
            select(GameSessionRow.resource_id)
            .where(GameSessionRow.ended_at.is_(None))
            .distinct()
        )
    ).scalars()
    return [int(item) for item in rows]


async def poll_once(
    db: AsyncSession,
    now: datetime | None = None,
    *,
    on_closed: Callable[[int], Awaitable[None]] | None = None,
) -> int:
    """检查所有未结束会话；返回本轮自动结束的数量。on_closed 在关闭提交后回调资源 id。"""
    now = now or _now()
    rows = list(
        (await db.execute(select(GameSessionRow).where(GameSessionRow.ended_at.is_(None)))).scalars()
    )
    closed = 0
    for row in rows:
        if row.source == "manual":
            row.last_seen_at = _iso(now)
            await db.commit()
            continue
        path = await _launch_path(db, row.resource_id)
        running = await asyncio.to_thread(_process_running, path)
        if running:
            row.last_seen_at = _iso(now)
            await db.commit()
            continue
        if now - _parse(row.last_seen_at) > _GRACE:
            resource_id = int(row.resource_id)
            await _close(db, row, _parse(row.last_seen_at), manual=False)
            closed += 1
            if on_closed is not None:
                await on_closed(resource_id)
    return closed


async def _detect_external(db: AsyncSession, now: datetime) -> int:
    """Detect games started outside the app and open a session for them."""
    rows = list(
        (
            await db.execute(
                select(ResourceRow.id).where(
                    ResourceRow.type == "game", ResourceRow.status == "active"
                )
            )
        ).all()
    )
    started = 0
    for (resource_id,) in rows:
        if await _open_session(db, int(resource_id)) is not None:
            continue
        path = await _launch_path(db, int(resource_id))
        if not await asyncio.to_thread(_process_running, path):
            continue
        db.add(
            GameSessionRow(
                resource_id=int(resource_id),
                started_at=_iso(now),
                last_seen_at=_iso(now),
                ended_at=None,
                duration_seconds=0,
                source="launch",
            )
        )
        try:
            await db.commit()
        except IntegrityError:
            # 并发路径（例如用户同时点了开始）已经插入了开放会话；部分唯一索引
            # 拦下第二条（审查 02-M5）。回滚后跳过即可，下一轮会复用它。
            await db.rollback()
            continue
        started += 1
    return started


async def monitor_tick(factory, now: datetime | None = None) -> None:
    """单轮：外部启动检测 + 会话轮询 + 退出后/定时自动备份触发（测试可直接调用）。"""
    moment = now or _now()
    closed: list[int] = []

    async def _remember(resource_id: int) -> None:
        closed.append(resource_id)

    async with factory() as db:
        await _detect_external(db, moment)
        await poll_once(db, moment, on_closed=_remember)
    from app.library.api import game_auto_backup

    if closed:
        await game_auto_backup.auto_backup_after_exit(factory, closed)
    await game_auto_backup.auto_backup_interval_tick(factory, now=moment.timestamp())


async def monitor_loop(factory) -> None:
    """后台轮询未结束会话，让时长不依赖详情面板是否打开。"""
    while True:
        await asyncio.sleep(_POLL_SECONDS)
        try:
            await monitor_tick(factory)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("游戏会话轮询失败")


@router.get("/resources/{rid}/game-sessions", response_model=GameStatsOut)
async def game_stats(rid: int, db: AsyncSession = Depends(get_session)) -> GameStatsOut:
    await _game_row(db, rid)
    now = _now()
    rows = list(
        (
            await db.execute(
                select(GameSessionRow)
                .where(GameSessionRow.resource_id == rid)
                .order_by(GameSessionRow.started_at.desc())
                .limit(30)
            )
        ).scalars()
    )
    for row in rows:
        await _close_stale(db, row, now)
    total = sum(row.duration_seconds for row in rows)
    active_rows = [row for row in rows if _is_active(row, now)]
    current = _current_seconds(active_rows[0], now) if active_rows else 0
    last_ended = next((row.ended_at for row in rows if row.ended_at), None)
    return GameStatsOut(
        total_seconds=total,
        session_count=len(rows),
        last_played_at=rows[0].started_at if rows else None,
        last_ended_at=last_ended,
        current_seconds=current,
        active=bool(active_rows),
        sessions=[_out(row, now) for row in rows],
    )


@router.post("/resources/{rid}/game-sessions", response_model=GameSessionOut)
async def start_game(
    rid: int,
    db: AsyncSession = Depends(get_session),
    source: str = "manual",
) -> GameSessionOut:
    if source not in {"manual", "launch"}:
        source = "manual"
    await _game_row(db, rid)
    now = _now()
    for _ in range(3):
        existing = await _open_session(db, rid)
        if existing is not None:
            if not await _close_stale(db, existing, now):
                existing.last_seen_at = _iso(now)
                await db.commit()
                return _out(existing, now)
        row = GameSessionRow(
            resource_id=rid,
            started_at=_iso(now),
            last_seen_at=_iso(now),
            source=source,
        )
        db.add(row)
        try:
            await db.commit()
        except IntegrityError:
            # 并发「开始游戏」抢先插入了同一资源的开放会话（M5 部分唯一索引）；
            # 回滚后回退到复用分支，绝不留下第二条开放会话。
            await db.rollback()
            continue
        await db.refresh(row)
        return _out(row, now)
    existing = await _open_session(db, rid)
    if existing is not None:
        existing.last_seen_at = _iso(now)
        await db.commit()
        return _out(existing, now)
    raise HTTPException(status_code=409, detail="开始游戏失败，请重试")


@router.post("/resources/{rid}/game-sessions/heartbeat", response_model=GameSessionOut)
async def heartbeat(rid: int, db: AsyncSession = Depends(get_session)) -> GameSessionOut:
    await _game_row(db, rid)
    now = _now()
    row = await _open_session(db, rid)
    if row is None:
        raise HTTPException(status_code=404, detail="当前没有进行中的游戏会话")
    if row.source == "manual":
        row.last_seen_at = _iso(now)
        await db.commit()
        return _out(row, now)
    path = await _launch_path(db, rid)
    running = await asyncio.to_thread(_process_running, path)
    if running:
        row.last_seen_at = _iso(now)
        await db.commit()
        return _out(row, now)
    if now - _parse(row.last_seen_at) > _GRACE:
        await _close(db, row, _parse(row.last_seen_at), manual=False)
    return _out(row, now)


@router.post("/resources/{rid}/game-sessions/stop", response_model=GameSessionOut)
async def stop_game(rid: int, db: AsyncSession = Depends(get_session)) -> GameSessionOut:
    await _game_row(db, rid)
    now = _now()
    row = await _open_session(db, rid)
    if row is None:
        raise HTTPException(status_code=404, detail="当前没有进行中的游戏会话")
    row.last_seen_at = _iso(now)
    await _close(db, row, now, manual=True)
    return _out(row, now)
