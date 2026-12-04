"""Read AI activity without giving the task center ownership of AI execution."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.application.jobs import jobs
from app.shared import tasks

_TITLES = {
    "install": "下载图片索引模型",
    "anime-install": "下载动漫标签模型",
    "vlm-pull": "下载视觉模型",
    "index": "建立图片索引",
    "ocr": "图片文字识别",
    "vector": "更新图片向量",
    "caption": "生成图片描述",
    "tags": "生成图片标签",
    "subtitle-index": "更新字幕索引",
}
_BYTE_JOBS = {"install", "anime-install", "vlm-pull"}


async def ai_activity(session: AsyncSession) -> list[dict]:
    rows = (await session.execute(text(
        "SELECT * FROM ai_jobs ORDER BY created_at DESC LIMIT 200"
    ))).mappings().all()
    by_id = {row["id"]: dict(row) for row in rows}
    for job in jobs.recent(100):
        by_id[job.id] = vars(job)
    return [_activity(row) for row in by_id.values()]


def _activity(row: dict) -> dict:
    state = tasks.FAILED if row["status"] == "error" else row["status"]
    done, total = row["done"], row["total"]
    kind = row["kind"]
    return {
        "id": row["id"],
        "kind": f"ai_{kind}",
        "title": _TITLES.get(kind, kind),
        "state": state,
        "done": done,
        "total": total,
        "percent": 100 if state == tasks.DONE else (min(100, done * 100 / total) if total else None),
        "unit": "bytes" if kind in _BYTE_JOBS else "items",
        "failed": row["failed"],
        "message": row["message"] or None,
        "error": row["message"] if state == tasks.FAILED else None,
        "created_at": row["created_at"],
        "finished_at": row["updated_at"] if state not in tasks.ACTIVE_STATES else None,
    }
