"""同一集的版本管理：默认文件仍在 episodes.file_id，备选存 episode_files。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.media_paths import file_content_url
from app.shared.db.db import get_session
from app.shared.models import ApiModel
from app.shared.runtime_paths import resolve_library_path_text

router = APIRouter(tags=["library-episode-files"])


class EpisodeFileVersion(ApiModel):
    file_id: int
    name: str
    path: str
    size: int | None = None
    format: str | None = None
    label: str | None = None
    is_default: bool = False
    url: str | None = None


class AddVersion(ApiModel):
    file_id: int = Field(gt=0)
    label: str | None = Field(default=None, max_length=60)


async def _episode(session: AsyncSession, rid: int, eid: int) -> dict:
    row = (
        await session.execute(
            text(
                """SELECT e.id, e.file_id FROM episodes e
                JOIN seasons s ON s.id=e.season_id
                WHERE e.id=:eid AND s.resource_id=:rid"""
            ),
            {"eid": eid, "rid": rid},
        )
    ).first()
    if row is None:
        raise HTTPException(404, "剧集不存在")
    return {"id": int(row[0]), "file_id": int(row[1])}


def _version(row, rid: int, default: bool = False) -> EpisodeFileVersion:
    path = resolve_library_path_text(row.path)
    return EpisodeFileVersion(
        file_id=int(row.file_id),
        name=Path(path).name,
        path=path,
        size=row.size,
        format=row.format,
        label=row.label,
        is_default=default,
        url=file_content_url(rid, int(row.file_id)),
    )


async def _versions(session: AsyncSession, rid: int, episode: dict) -> list[EpisodeFileVersion]:
    primary = (
        await session.execute(
            text(
                """SELECT f.id AS file_id, f.path, f.size, f.format, NULL AS label
                FROM files f WHERE f.id=:fid"""
            ),
            {"fid": episode["file_id"]},
        )
    ).first()
    out: list[EpisodeFileVersion] = []
    if primary is not None:
        out.append(_version(primary, rid, default=True))
    rows = (
        await session.execute(
            text(
                """SELECT f.id AS file_id, f.path, f.size, f.format, ef.label
                FROM episode_files ef JOIN files f ON f.id=ef.file_id
                WHERE ef.episode_id=:eid ORDER BY ef.position, ef.id"""
            ),
            {"eid": episode["id"]},
        )
    ).all()
    out.extend(_version(row, rid) for row in rows)
    return out


@router.get("/resources/{rid}/episodes/{eid}/files", response_model=list[EpisodeFileVersion])
async def list_episode_files(
    rid: int, eid: int, session: AsyncSession = Depends(get_session)
) -> list[EpisodeFileVersion]:
    episode = await _episode(session, rid, eid)
    return await _versions(session, rid, episode)


@router.post("/resources/{rid}/episodes/{eid}/files", status_code=201)
async def add_episode_file(
    rid: int,
    eid: int,
    body: AddVersion,
    session: AsyncSession = Depends(get_session),
) -> list[EpisodeFileVersion]:
    episode = await _episode(session, rid, eid)
    if body.file_id == episode["file_id"]:
        raise HTTPException(409, "该文件已是默认版本")
    exists = await session.scalar(
        text("SELECT 1 FROM files WHERE id=:fid AND resource_id=:rid"),
        {"fid": body.file_id, "rid": rid},
    )
    if not exists:
        raise HTTPException(404, "文件不存在")
    if await session.scalar(text("SELECT 1 FROM episodes WHERE file_id=:fid"), {"fid": body.file_id}):
        raise HTTPException(409, "该文件已属于其他剧集")
    if await session.scalar(
        text("SELECT 1 FROM episode_files WHERE episode_id=:eid AND file_id=:fid"),
        {"eid": eid, "fid": body.file_id},
    ):
        raise HTTPException(409, "该版本已存在")
    position = (
        await session.scalar(
            text("SELECT COALESCE(MAX(position), -1) + 1 FROM episode_files WHERE episode_id=:eid"),
            {"eid": eid},
        )
    ) or 0
    await session.execute(
        text(
            """INSERT INTO episode_files (episode_id, file_id, label, position, created_at)
            VALUES (:eid, :fid, :label, :position, datetime('now'))"""
        ),
        {
            "eid": eid,
            "fid": body.file_id,
            "label": body.label.strip() if body.label and body.label.strip() else None,
            "position": position,
        },
    )
    await session.commit()
    return await _versions(session, rid, episode)


@router.delete("/resources/{rid}/episodes/{eid}/files/{fid}")
async def remove_episode_file(
    rid: int, eid: int, fid: int, session: AsyncSession = Depends(get_session)
) -> list[EpisodeFileVersion]:
    episode = await _episode(session, rid, eid)
    if fid == episode["file_id"]:
        raise HTTPException(409, "默认版本不能移除，请先切换默认")
    result = await session.execute(
        text("DELETE FROM episode_files WHERE episode_id=:eid AND file_id=:fid"),
        {"eid": eid, "fid": fid},
    )
    if result.rowcount == 0:
        raise HTTPException(404, "版本不存在")
    await session.commit()
    return await _versions(session, rid, episode)


@router.post("/resources/{rid}/episodes/{eid}/files/{fid}/default")
async def set_default_episode_file(
    rid: int, eid: int, fid: int, session: AsyncSession = Depends(get_session)
) -> list[EpisodeFileVersion]:
    episode = await _episode(session, rid, eid)
    if fid == episode["file_id"]:
        return await _versions(session, rid, episode)
    alternate = (
        await session.execute(
            text(
                "SELECT position, label FROM episode_files WHERE episode_id=:eid AND file_id=:fid"
            ),
            {"eid": eid, "fid": fid},
        )
    ).first()
    if alternate is None:
        raise HTTPException(404, "版本不存在")
    await session.execute(
        text("DELETE FROM episode_files WHERE episode_id=:eid AND file_id=:fid"),
        {"eid": eid, "fid": fid},
    )
    if not await session.scalar(
        text("SELECT 1 FROM episode_files WHERE episode_id=:eid AND file_id=:old"),
        {"eid": eid, "old": episode["file_id"]},
    ):
        await session.execute(
            text(
                """INSERT INTO episode_files (episode_id, file_id, label, position, created_at)
                VALUES (:eid, :fid, :label, :position, datetime('now'))"""
            ),
            {
                "eid": eid,
                "fid": episode["file_id"],
                "label": "旧主版本",
                "position": int(alternate.position),
            },
        )
    await session.execute(
        text("UPDATE episodes SET file_id=:fid WHERE id=:eid"), {"fid": fid, "eid": eid}
    )
    await session.commit()
    episode["file_id"] = fid
    return await _versions(session, rid, episode)
