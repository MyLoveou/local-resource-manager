"""auto_index/auto_ocr 的扫描水位。

背景：`_auto_index_loop` 每 `auto_index_interval` 秒（默认 30s）无条件跑
`has_pending_vectors`/`pending_ocr`，两者都会 `image_paths()` 全表 join + 逐图
`Path.stat()` + `sha256(json)`（`image_source.source_revision`）。库越大越贵，
而绝大多数轮次其实没有任何变化。

做法：把"库有没有变化"压成一个便宜的聚合签名（files 行数/最大 id/总大小 +
AI 结果行数/最大 updated_at + 向量数）。签名没变且距上次扫描不超过
`auto_index_full_scan_interval` 时直接跳过整轮扫描；签名变化或超时才做一次
真正的增量比对（仍然只对变化过的行做 stat/hash 之外的工作——pending_inputs
本身按 input_key 过滤）。
"""
from __future__ import annotations

import hashlib
import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

SCAN_KEY = "auto_index"

# 只用索引/聚合，不逐行 stat：files 是 rowid 表，COUNT/SUM(size) 是全表顺序读；
# image_ai_results 有 (resource_id, capability) 主键，COUNT/MAX(updated_at) 同量级。
_SIGNATURE_SQL = text("""
    SELECT
      (SELECT COUNT(*) FROM files WHERE role = 'primary'),
      (SELECT COALESCE(MAX(id), 0) FROM files),
      (SELECT COALESCE(SUM(size), 0) FROM files WHERE role = 'primary'),
      (SELECT COUNT(*) FROM image_ai_results),
      (SELECT COALESCE(MAX(updated_at), '') FROM image_ai_results),
      (SELECT COUNT(*) FROM ai_vectors)
""")


async def library_signature(session: AsyncSession) -> str:
    """库的便宜签名：任何导入/删除/索引完成都会改变它。"""
    row = (await session.execute(_SIGNATURE_SQL)).one()
    payload = "|".join(str(value) for value in row)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def load_scan_state(session: AsyncSession) -> tuple[str | None, float]:
    row = (
        await session.execute(
            text("SELECT value, scanned_at FROM ai_scan_state WHERE name = :name"),
            {"name": SCAN_KEY},
        )
    ).first()
    if row is None:
        return None, 0.0
    return str(row[0]), float(row[1])


async def mark_scanned(
    session: AsyncSession, signature: str, *, now: float | None = None
) -> None:
    await session.execute(
        text(
            """
            INSERT INTO ai_scan_state (name, value, scanned_at)
            VALUES (:name, :value, :scanned_at)
            ON CONFLICT(name) DO UPDATE SET
              value = excluded.value,
              scanned_at = excluded.scanned_at
            """
        ),
        {
            "name": SCAN_KEY,
            "value": signature,
            "scanned_at": time.time() if now is None else now,
        },
    )
    await session.commit()


async def scan_needed(
    session: AsyncSession,
    *,
    now: float | None = None,
    max_age: float | None = None,
) -> tuple[bool, str]:
    """返回 `(是否需要扫描, 当前签名)`。

    需要扫描的条件：没有水位（首次启动）／签名变化／距上次扫描超过 `max_age`。
    `max_age` 默认取 `settings.auto_index_full_scan_interval`（兜底对账，防止
    外挂工具原地改文件而 files 表没有任何变化时永远不重新比对）。
    """
    if max_age is None:
        from app.shared.config import settings

        max_age = settings.auto_index_full_scan_interval
    signature = await library_signature(session)
    stored, scanned_at = await load_scan_state(session)
    current = time.time() if now is None else now
    if stored is None:
        return True, signature
    if stored != signature:
        return True, signature
    if max_age > 0 and current - scanned_at >= max_age:
        return True, signature
    return False, signature
