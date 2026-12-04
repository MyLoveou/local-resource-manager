"""Publish a fully built image index in one short database transaction."""

from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.infrastructure.model_store import MODEL_ID
from app.ai.application.errors import AIServiceError
from app.shared.models import ApiModel


@dataclass(frozen=True)
class IndexTables:
    vectors: str
    attributes: str
    hashes: str


ACTIVE = IndexTables("ai_vectors", "ai_attributes", "ai_hashes")
STAGE = IndexTables("ai_index_stage_vectors", "ai_index_stage_attributes", "ai_index_stage_hashes")


class IndexVersion(ApiModel):
    id: int
    model_id: str
    published_at: str
    restorable: bool
    active: bool


async def clear_stage(session: AsyncSession) -> None:
    for table in (STAGE.vectors, STAGE.attributes, STAGE.hashes):
        await session.execute(text(f"DELETE FROM {table}"))
    await session.commit()


async def _snapshot(session: AsyncSession, job_id: str) -> None:
    version_id = await session.scalar(text(
        "INSERT INTO ai_index_versions (job_id, model_id, complete) VALUES (:job, :model, 1) RETURNING id"
    ), {"job": job_id, "model": MODEL_ID})
    await session.execute(text(
        "INSERT INTO ai_index_version_vectors (version_id, resource_id, dim, vector, source_path, input_key) "
        "SELECT :version, resource_id, dim, vector, source_path, input_key FROM ai_vectors WHERE model_id = :model"
    ), {"version": version_id, "model": MODEL_ID})
    await session.execute(text("""
        INSERT INTO ai_index_version_attributes
        SELECT :version, a.* FROM ai_attributes a JOIN ai_vectors v USING (resource_id)
        WHERE v.model_id = :model AND (
            feature LIKE 'label:%' OR feature IN ('person_count', 'orientation')
            OR (feature = 'caption' AND a.model = 'clip-label'))
    """), {"version": version_id, "model": MODEL_ID})
    await session.execute(text("""
        INSERT INTO ai_index_version_hashes
        SELECT :version, h.* FROM ai_hashes h JOIN ai_vectors v USING (resource_id)
        WHERE v.model_id = :model
    """), {"version": version_id, "model": MODEL_ID})


async def publish_version(session: AsyncSession, job_id: str) -> None:
    has_history = await session.scalar(text("SELECT 1 FROM ai_index_versions WHERE complete = 1 LIMIT 1"))
    has_active = await session.scalar(
        text("SELECT 1 FROM ai_vectors WHERE model_id = :model LIMIT 1"), {"model": MODEL_ID},
    )
    if has_active and not has_history:
        await _snapshot(session, f"{job_id}-baseline")

    affected = (
        "SELECT resource_id FROM ai_vectors WHERE model_id = :model "
        "UNION SELECT resource_id FROM ai_index_stage_vectors"
    )
    await session.execute(text(f"""
        DELETE FROM ai_attributes
        WHERE (feature LIKE 'label:%' OR (feature = 'caption' AND model = 'clip-label')
               OR feature IN ('person_count', 'orientation'))
          AND resource_id IN ({affected})
    """), {"model": MODEL_ID})
    await session.execute(text(f"DELETE FROM ai_hashes WHERE resource_id IN ({affected})"), {"model": MODEL_ID})
    await session.execute(text("""
        DELETE FROM image_ai_results WHERE capability = 'vector'
          AND resource_id IN (SELECT resource_id FROM ai_vectors WHERE model_id = :model)
          AND resource_id NOT IN (SELECT resource_id FROM ai_index_stage_vectors)
    """), {"model": MODEL_ID})
    await session.execute(text("DELETE FROM ai_vectors WHERE model_id = :model"), {"model": MODEL_ID})
    await session.execute(text("""
        INSERT OR REPLACE INTO ai_vectors (resource_id, model_id, dim, vector, source_path, updated_at, input_key)
        SELECT s.resource_id, s.model_id, s.dim, s.vector, s.source_path, s.updated_at, s.input_key
        FROM ai_index_stage_vectors s JOIN resources r ON r.id = s.resource_id
        WHERE r.status = 'active' AND r.type = 'image'
    """))
    await session.execute(text("""
        INSERT OR REPLACE INTO ai_attributes
        SELECT a.* FROM ai_index_stage_attributes a JOIN ai_vectors v USING (resource_id)
        WHERE v.model_id = :model
    """), {"model": MODEL_ID})
    await session.execute(text("""
        INSERT OR REPLACE INTO ai_hashes
        SELECT a.* FROM ai_index_stage_hashes a JOIN ai_vectors v USING (resource_id)
        WHERE v.model_id = :model
    """), {"model": MODEL_ID})
    await session.execute(text("""
        INSERT INTO image_ai_results (resource_id, capability, status, model_id, updated_at, input_key, attempt_key)
        SELECT resource_id, 'vector', 'ready', model_id, updated_at, input_key, input_key
        FROM ai_vectors WHERE model_id = :model
        ON CONFLICT(resource_id, capability) DO UPDATE SET
          status = excluded.status, model_id = excluded.model_id, error = NULL,
          updated_at = excluded.updated_at, input_key = excluded.input_key, attempt_key = excluded.attempt_key
    """), {"model": MODEL_ID})
    await _snapshot(session, job_id)
    previous = "SELECT id FROM ai_index_versions ORDER BY id DESC LIMIT 2"
    for table in ("ai_index_version_vectors", "ai_index_version_attributes", "ai_index_version_hashes"):
        await session.execute(text(f"DELETE FROM {table} WHERE version_id NOT IN ({previous})"))
    await session.execute(text(f"DELETE FROM ai_index_versions WHERE id NOT IN ({previous})"))
    await clear_stage(session)


async def list_versions(session: AsyncSession) -> list[IndexVersion]:
    rows = (await session.execute(text("""
        SELECT id, model_id, published_at, complete AS restorable,
               id = (SELECT max(id) FROM ai_index_versions) AS active
        FROM ai_index_versions ORDER BY id DESC
    """))).mappings()
    return [IndexVersion(**row) for row in rows]


async def restore_version(session: AsyncSession, version_id: int, job_id: str) -> None:
    version = await session.scalar(
        text("SELECT id FROM ai_index_versions WHERE id = :id AND model_id = :model AND complete = 1"),
        {"id": version_id, "model": MODEL_ID},
    )
    if version is None:
        raise AIServiceError("该索引快照缺少完整数据，无法切换", 409)
    await clear_stage(session)
    await session.execute(text("""
        INSERT INTO ai_index_stage_vectors
        SELECT resource_id, :model, dim, vector, source_path, datetime('now'), input_key
        FROM ai_index_version_vectors WHERE version_id = :id
    """), {"id": version, "model": MODEL_ID})
    await session.execute(text("""
        INSERT INTO ai_index_stage_attributes
        SELECT resource_id, feature, value_json, value_num, value_text, confidence, model, updated_at
        FROM ai_index_version_attributes WHERE version_id = :id
    """), {"id": version})
    await session.execute(text("""
        INSERT INTO ai_index_stage_hashes
        SELECT resource_id, dhash, updated_at FROM ai_index_version_hashes WHERE version_id = :id
    """), {"id": version})
    await publish_version(session, job_id)
