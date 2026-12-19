"""AIService 状态与建议 mixin：模型状态、任务列表、标注建议。"""
from __future__ import annotations

from sqlalchemy import distinct, func, select, text

from app.ai.application.schemas import (
    AIJob,
    AIModelInfo,
    AIStatus,
    AIVLMModelInfo,
)
from app.ai.infrastructure import anime_tagger
from app.ai.infrastructure.caption_provider import caption_provider
from app.ai.infrastructure.model_store import (
    MODEL_DIM,
    MODEL_ID,
    MODEL_NAME,
    installed_size,
    is_installed,
)
from app.ai.infrastructure.runtime import runtime
from app.library.domain.models import ResourceStatus, ResourceType
from app.library.infrastructure.media_paths import resource_thumb_url
from app.library.infrastructure.orm import FileRow, ResourceRow


def _model_info() -> AIModelInfo:
    return AIModelInfo(
        id=MODEL_ID,
        name=MODEL_NAME,
        installed=is_installed(),
        dim=MODEL_DIM,
        size_bytes=installed_size(),
    )


class StatusMixin:
    """模型/索引状态、AI 任务列表、标签与角色建议。"""

    async def status(self) -> AIStatus:
        total = await self.session.scalar(
            select(func.count(distinct(ResourceRow.id)))
            .select_from(ResourceRow)
            .join(FileRow, FileRow.resource_id == ResourceRow.id)
            .where(
                ResourceRow.type == ResourceType.IMAGE.value,
                ResourceRow.status == ResourceStatus.ACTIVE.value,
                FileRow.role == "primary",
            )
        )
        indexed = await self.session.scalar(
            text("SELECT COUNT(*) FROM ai_vectors WHERE model_id = :model"),
            {"model": MODEL_ID},
        )
        updated = await self.session.scalar(
            text("SELECT MAX(updated_at) FROM ai_vectors WHERE model_id = :model"),
            {"model": MODEL_ID},
        )
        person_count_indexed = await self.session.scalar(
            text("SELECT COUNT(*) FROM ai_attributes WHERE feature = 'person_count'")
        )
        caption_indexed = await self.session.scalar(
            text("SELECT COUNT(*) FROM ai_documents")
        )
        stored_model = await self.session.scalar(
            text("SELECT value FROM ai_preferences WHERE key = 'vlm_model'")
        )
        if stored_model:
            caption_provider.model = str(stored_model)
        vlm_runtime_ready = await caption_provider.runtime_available()
        details = (
            await caption_provider.list_model_details() if vlm_runtime_ready else []
        )
        ready = await caption_provider.available()
        return AIStatus(
            dependency_ready=runtime.dependency_ready(),
            model=_model_info(),
            indexed=int(indexed or 0),
            total=int(total or 0),
            person_count_indexed=int(person_count_indexed or 0),
            caption_ready=ready,
            caption_model=caption_provider.model if ready else "",
            caption_indexed=int(caption_indexed or 0),
            vlm_runtime_ready=vlm_runtime_ready,
            vlm_provider=caption_provider.provider,
            anime_tagger_ready=anime_tagger.is_installed(),
            anime_tagger_size=anime_tagger.installed_size(),
            vlm_models=[str(item["name"]) for item in details],
            vlm_model_details=[
                AIVLMModelInfo(
                    name=str(item["name"]),
                    size_bytes=int(item.get("size_bytes") or 0),
                    capabilities=list(item.get("capabilities") or []),
                    supports_vision=bool(item.get("supports_vision")),
                    selected=bool(item.get("selected")),
                )
                for item in details
            ],
            index_updated_at=str(updated) if updated else None,
        )

    async def list_jobs(self, limit: int = 20) -> list[AIJob]:
        rows = (
            await self.session.execute(
                text(
                    "SELECT id, kind, status, total, done, failed, message, "
                    "created_at, updated_at FROM ai_jobs "
                    "ORDER BY created_at DESC LIMIT :limit"
                ),
                {"limit": max(1, min(limit, 100))},
            )
        ).all()
        return [
            AIJob(
                id=row[0],
                kind=row[1],
                status=row[2],
                total=int(row[3] or 0),
                done=int(row[4] or 0),
                failed=int(row[5] or 0),
                percent=(
                    max(0, min(100, round(int(row[4] or 0) * 100 / int(row[3]))))
                    if int(row[3] or 0) > 0
                    else None
                ),
                message=str(row[6] or ""),
                created_at=str(row[7]),
                updated_at=str(row[8]),
            )
            for row in rows
        ]

    async def suggestions(self, limit: int = 30, offset: int = 0) -> list:
        rows = (
            await self.session.execute(
                text(
                    "SELECT d.resource_id, r.title, d.caption, d.short_caption, "
                    "d.tags_json FROM ai_documents d "
                    "JOIN resources r ON r.id = d.resource_id "
                    "WHERE r.status = 'active' ORDER BY d.resource_id"
                )
            )
        ).all()
        tag_rows = (
            await self.session.execute(
                text(
                    "SELECT ai.resource_id, ai.tag "
                    "FROM ai_tags ai JOIN resources r ON r.id = ai.resource_id "
                    "WHERE ai.source IN ('vlm', 'wd14') AND r.status = 'active' "
                    "AND EXISTS (SELECT 1 FROM tags t WHERE t.name = ai.tag) "
                    "AND NOT EXISTS (SELECT 1 FROM resource_tags rt "
                    "JOIN tags t ON t.id = rt.tag_id "
                    "WHERE rt.resource_id = ai.resource_id AND t.name = ai.tag"
                    ") ORDER BY ai.resource_id, ai.tag"
                )
            )
        ).all()
        tags_by_resource: dict[int, list[str]] = {}
        for resource_id, tag in tag_rows:
            values = tags_by_resource.setdefault(int(resource_id), [])
            if tag and tag not in values:
                values.append(str(tag))

        media_rows = (
            await self.session.execute(
                text(
                    "SELECT f.resource_id, f.id, f.role FROM files f "
                    "JOIN resources r ON r.id = f.resource_id "
                    "WHERE r.status = 'active' AND f.role IN ('thumbnail', 'primary') "
                    "ORDER BY CASE WHEN f.role = 'thumbnail' THEN 0 ELSE 1 END, f.id"
                )
            )
        ).all()
        thumbnails: dict[int, str] = {}
        for resource_id, file_id, role in media_rows:
            rid = int(resource_id)
            if rid in thumbnails:
                continue
            thumbnails[rid] = resource_thumb_url(
                rid, int(file_id) if role == "thumbnail" else None
            )

        character_rows = (
            await self.session.execute(
                text("SELECT id, name FROM characters ORDER BY id")
            )
        ).all()
        character_aliases: dict[int, list[str]] = {}
        for character_id, alias in (
            await self.session.execute(
                text("SELECT character_id, alias FROM character_aliases")
            )
        ).all():
            character_aliases.setdefault(int(character_id), []).append(str(alias))
        person_rows = (
            await self.session.execute(text("SELECT id, name FROM persons ORDER BY id"))
        ).all()
        person_aliases: dict[int, list[str]] = {}
        for person_id, alias in (
            await self.session.execute(
                text("SELECT person_id, alias FROM person_aliases")
            )
        ).all():
            person_aliases.setdefault(int(person_id), []).append(str(alias))
        collection_rows = (
            await self.session.execute(
                text("SELECT id, title, description FROM collections ORDER BY id")
            )
        ).all()

        existing_characters = set(
            (
                await self.session.execute(
                    text("SELECT resource_id, character_id FROM resource_characters")
                )
            ).all()
        )
        existing_persons = set(
            (
                await self.session.execute(
                    text("SELECT resource_id, person_id FROM resource_persons")
                )
            ).all()
        )
        existing_collections = set(
            (
                await self.session.execute(
                    text("SELECT resource_id, collection_id FROM collection_items")
                )
            ).all()
        )

        grouped: dict[int, dict] = {}
        for resource_id, title, caption, short_caption, tags_json in rows:
            rid = int(resource_id)
            text_blob = " ".join(
                str(value or "") for value in (caption, short_caption, tags_json)
            ).lower()
            item = grouped.setdefault(
                rid,
                {
                    "resource_id": rid,
                    "title": str(title),
                    "thumbnail_path": thumbnails.get(rid),
                    "tags": tags_by_resource.get(rid, [])[:12],
                    "characters": [],
                    "persons": [],
                    "collections": [],
                },
            )
            for character_id, name in character_rows:
                names = [str(name), *character_aliases.get(int(character_id), [])]
                if (rid, int(character_id)) in existing_characters:
                    continue
                if any(len(value.strip()) >= 2 and value.strip().lower() in text_blob for value in names):
                    if len(item["characters"]) < 3:
                        item["characters"].append(
                            {"id": int(character_id), "name": str(name)}
                        )
            for person_id, name in person_rows:
                names = [str(name), *person_aliases.get(int(person_id), [])]
                if (rid, int(person_id)) in existing_persons:
                    continue
                if any(len(value.strip()) >= 2 and value.strip().lower() in text_blob for value in names):
                    if len(item["persons"]) < 3:
                        item["persons"].append({"id": int(person_id), "name": str(name)})
            for collection_id, collection_title, description in collection_rows:
                if (rid, int(collection_id)) in existing_collections:
                    continue
                names = [str(collection_title)]
                if description:
                    names.append(str(description))
                if any(len(value.strip()) >= 2 and value.strip().lower() in text_blob for value in names):
                    if len(item["collections"]) < 3:
                        item["collections"].append(
                            {"id": int(collection_id), "name": str(collection_title)}
                        )

        result = [
            item
            for item in grouped.values()
            if item["tags"] or item["characters"] or item["persons"] or item["collections"]
        ]
        size = max(1, min(limit, 100))
        start = max(0, offset)
        return result[start : start + size]
