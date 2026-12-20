"""Index existing subtitle tracks and return exact playback locations."""

import asyncio
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.image_source import source_revision
from app.ai.application.jobs import Job, jobs
from app.ai.infrastructure.subtitle_text import FORMATS, read_subtitle
from app.library.domain.models import ResourceType
from app.shared.db.db import get_session_factory
from app.shared.models import ApiModel
from app.shared.runtime_paths import resolve_library_path

_PROCESSOR = "subtitle-text-v1"


class SubtitleHit(ApiModel):
    resource_id: int
    resource_type: ResourceType
    file_id: int
    track_id: int
    ordinal: int
    title: str
    track_title: str | None
    start_ms: int
    end_ms: int
    excerpt: str


async def run_subtitle_index(job: Job) -> None:
    factory = get_session_factory()
    async with factory() as session:
        rows = (await session.execute(text("""
            SELECT t.id, f.path, s.input_key, s.error FROM subtitle_tracks t
            JOIN resources r ON r.id = t.resource_id AND r.status = 'active'
            JOIN files f ON f.id = t.file_id LEFT JOIN ai_subtitle_sources s ON s.track_id = t.id
            ORDER BY t.id
        """))).all()

    def pending():
        output = []
        for track_id, raw_path, indexed, error in rows:
            path = resolve_library_path(raw_path)
            if path.suffix.lower() not in FORMATS:
                continue
            revision = source_revision(path)
            key = f"{_PROCESSOR}:{revision}"
            if key != indexed or error:
                output.append((track_id, path, revision, key))
        return output

    selected = await asyncio.to_thread(pending)
    jobs.update(job, total=len(selected), message="更新字幕索引")
    for number, (track_id, path, revision, key) in enumerate(selected, 1):
        error = None
        try:
            segments = await asyncio.to_thread(read_subtitle, path)
            if revision != source_revision(path):
                raise ValueError("字幕在索引期间发生变化")
        except (OSError, ValueError) as exc:
            error = str(exc)
            segments = []
        async with factory() as session:
            await session.execute(text("""
                INSERT INTO ai_subtitle_sources (track_id, input_key, error)
                SELECT id, :key, :error FROM subtitle_tracks WHERE id = :track
                ON CONFLICT(track_id) DO UPDATE SET input_key = excluded.input_key, error = excluded.error
            """), {"track": track_id, "key": key, "error": error})
            await session.execute(
                text("DELETE FROM ai_subtitle_segments WHERE track_id = :track"),
                {"track": track_id},
            )
            if segments:
                await session.execute(text("""
                    INSERT INTO ai_subtitle_segments (track_id, ordinal, start_ms, end_ms, body)
                    SELECT track_id, :ordinal, :start, :end, :body
                    FROM ai_subtitle_sources WHERE track_id = :track
                """), [
                    {"track": track_id, "ordinal": i, "start": start, "end": end, "body": body}
                    for i, (start, end, body) in enumerate(segments)
                ])
            await session.commit()
        jobs.update(job, done=number, failed=job.failed + int(error is not None))
    jobs.update(job, message=f"字幕索引完成，更新 {job.done} 条字幕轨，失败 {job.failed} 条")


async def find_subtitles(session: AsyncSession, query: str, limit: int) -> list[SubtitleHit]:
    query = query.strip()
    if not query:
        return []
    rows = (await session.execute(text("""
        WITH hits AS (SELECT r.id AS resource_id, r.type AS resource_type, r.title, t.title AS track_title,
               t.id AS track_id, s.ordinal, s.start_ms, s.end_ms, s.body AS excerpt,
               COALESCE(e.file_id, (
                   SELECT id FROM files WHERE resource_id = r.id AND role = 'primary' ORDER BY id LIMIT 1
               )) AS file_id
        FROM ai_subtitle_segments s JOIN subtitle_tracks t ON t.id = s.track_id
        JOIN resources r ON r.id = t.resource_id
        LEFT JOIN episodes e ON e.id = t.episode_id
        WHERE r.status = 'active' AND r.type IN ('video', 'anime', 'av')
          AND instr(lower(s.body), lower(:query)) > 0)
        SELECT * FROM hits WHERE file_id IS NOT NULL
        ORDER BY length(excerpt), resource_id, start_ms LIMIT :limit
    """), {"query": query, "limit": limit})).mappings()
    return [SubtitleHit(**row) for row in rows if row["file_id"] is not None]
