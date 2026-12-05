"""追更提醒：已开始看、但还没看完的系列。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.db import get_session

router = APIRouter(tags=["library-following"])

SERIES_TYPES = ("anime", "av")


@router.get("/following")
async def following(session: AsyncSession = Depends(get_session)):
    """返回开始观看且仍有未看集的系列，按最近观看时间倒序。"""
    rows = (
        await session.execute(
            text(
                """SELECT r.id, r.title, r.type,
                    COUNT(e.id) AS total,
                    SUM(CASE WHEN p.completed = 1 THEN 1 ELSE 0 END) AS watched,
                    MAX(p.updated_at) AS last_watched
                FROM resources r
                JOIN seasons s ON s.resource_id = r.id
                JOIN episodes e ON e.season_id = s.id AND e.status = 'active'
                LEFT JOIN playback_progress p ON p.file_id = e.file_id
                WHERE r.status = 'active' AND r.type IN ('anime', 'av')
                GROUP BY r.id
                HAVING watched > 0 AND watched < total
                ORDER BY last_watched DESC
                LIMIT 100"""
            )
        )
    ).all()
    items = []
    for row in rows:
        next_row = (
            await session.execute(
                text(
                    """SELECT s.season_number, e.episode_number, e.title
                    FROM seasons s JOIN episodes e ON e.season_id = s.id
                    LEFT JOIN playback_progress p ON p.file_id = e.file_id
                    WHERE s.resource_id = :rid AND e.status = 'active'
                      AND COALESCE(p.completed, 0) = 0
                    ORDER BY s.season_number, e.episode_number LIMIT 1"""
                ),
                {"rid": row.id},
            )
        ).first()
        items.append(
            {
                "resourceId": row.id,
                "title": row.title,
                "type": row.type,
                "total": int(row.total or 0),
                "watched": int(row.watched or 0),
                "remaining": int(row.total or 0) - int(row.watched or 0),
                "lastWatched": row.last_watched,
                "nextLabel": (
                    f"S{int(next_row.season_number):02d}E{int(next_row.episode_number):02d}"
                    if next_row
                    else ""
                ),
                "nextTitle": next_row.title if next_row else None,
            }
        )
    return {"items": items}
