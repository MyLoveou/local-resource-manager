"""LibraryQueryService 的写操作 mixin：字幕、待办、回收站、彻底删除与批量操作。"""
import asyncio
from pathlib import Path

from app.library.application.packages.layouts import layout_for
from app.library.application.packages.purge import purge_package
from app.library.application.packages.resource_package import ResourcePackage
from app.library.application.schemas import (
    ResourceBatchFailedItem,
    ResourceBatchResult,
    SubtitleAdd,
    TodoCreate,
    TodoPatch,
)
from app.library.application.subtitle_naming import original_stem_from_extra, subtitle_dest_name
from app.library.domain.media_types import SUBTITLE_EXTENSIONS
from app.library.domain.models import Resource, ResourceType
from app.shared.errors import InvalidStateError
from app.shared.log import logger


class LibraryMaintenanceMixin:
    """资源库写操作：由 LibraryQueryService 继承，依赖宿主提供的仓储/包工具。"""

    async def add_subtitle(self, resource_id: int, body: SubtitleAdd) -> Resource | None:
        """复制字幕进包内并按原始视频名改名。"""
        src = Path(body.path)
        if not src.is_file() or src.suffix.lower() not in SUBTITLE_EXTENSIONS:
            raise ValueError("invalid subtitle path")
        existing = await self._resources.get(resource_id)
        if existing is None or existing.id is None:
            return None
        is_episode_subtitle = body.episode_id is not None
        series_types = {ResourceType.ANIME, ResourceType.AV}
        if existing.type not in {ResourceType.VIDEO, ResourceType.MOVIE} and not (
            is_episode_subtitle and existing.type in series_types
        ):
            raise ValueError("subtitles only for video")
        dest_name = subtitle_dest_name(original_stem_from_extra(existing.extra, existing.title), src.name)
        layout = layout_for(existing.type)
        if layout is None:
            raise ValueError("unsupported type")
        package = ResourcePackage(
            self._store,
            existing.type,
            existing.id,
            self._ops,
            cover_falls_back_to_primary=layout.cover_falls_back_to_primary,
        )
        dest = await asyncio.to_thread(package.put_subtitle, src, dest_name)
        size = await asyncio.to_thread(lambda: dest.stat().st_size)
        old = await self._resources.get_file_by_path(existing.id, str(dest))
        if old is not None:
            await self._resources.delete_file_row(old.id, commit=False)
        from app.library.application.series_assets import register_subtitle_file

        return await register_subtitle_file(
            self._resources._session, self._resources, existing, dest, episode_id=body.episode_id
        )
        await self._resources.update(existing.id, existing, commit=False)
        await self._resources.commit()
        return await self._resources.get(existing.id)

    async def add_todo(self, resource_id: int, body: TodoCreate) -> Resource | None:
        existing = await self._resources.get(resource_id)
        if existing is None:
            return None
        content = body.content.strip()
        if not content:
            raise ValueError("todo content required")
        await self._resources.add_todo(resource_id, content)
        return await self._resources.get(resource_id)

    async def patch_todo(self, resource_id: int, todo_id: int, body: TodoPatch) -> Resource | None:
        existing = await self._resources.get(resource_id)
        if existing is None:
            return None
        content = body.content.strip() if body.content is not None else None
        if content is not None and not content:
            raise ValueError("todo content required")
        updated = await self._resources.patch_todo(
            resource_id,
            todo_id,
            content=content,
            done=body.done,
        )
        if updated is None:
            return None
        return await self._resources.get(resource_id)

    async def delete_todo(self, resource_id: int, todo_id: int) -> Resource | None:
        existing = await self._resources.get(resource_id)
        if existing is None:
            return None
        ok = await self._resources.delete_todo(resource_id, todo_id)
        if not ok:
            return None
        return await self._resources.get(resource_id)

    async def trash(self, resource_id: int) -> Resource | None:
        """软删入回收站（已 trashed 则原样写回）。"""
        return await self._resources.trash(resource_id)

    async def restore(self, resource_id: int) -> Resource | None:
        """仅 trashed → active。非 trashed 抛 InvalidStateError。"""
        return await self._resources.restore(resource_id)

    def _package_for(self, resource: Resource) -> ResourcePackage:
        layout = layout_for(resource.type)
        return ResourcePackage(
            self._store,
            resource.type,
            resource.id or 0,
            self._ops,
            cover_falls_back_to_primary=bool(layout and layout.cover_falls_back_to_primary),
        )

    async def purge(self, resource_id: int) -> bool:
        existing = await self._resources.get(resource_id)
        if existing is None or existing.id is None:
            return False
        return await purge_package(self._resources, self._ops, self._package_for(existing), existing.id)

    async def batch(
        self,
        action: str,
        ids: list[int],
        tag_names: list[str] | None = None,
        category_ids: list[int] | None = None,
        character_ids: list[int] | None = None,
        person_ids: list[int] | None = None,
    ) -> ResourceBatchResult:
        """逐条独立提交；部分失败不影响已成功项。"""
        unique: list[int] = []
        seen: set[int] = set()
        for rid in ids:
            if rid in seen:
                continue
            seen.add(rid)
            unique.append(rid)
        ok: list[int] = []
        failed: list[ResourceBatchFailedItem] = []
        names = [name.strip() for name in (tag_names or []) if name.strip()]
        category_ids = list(dict.fromkeys(category_ids or []))
        character_ids = list(dict.fromkeys(character_ids or []))
        person_ids = list(dict.fromkeys(person_ids or []))
        from app.library.infrastructure.repositories import CharacterRepository, PersonRepository
        character_repo = CharacterRepository(self._resources.session)
        person_repo = PersonRepository(self._resources.session)
        if action in ("hide", "unhide"):
            from app.library.application import privacy

            return await privacy.batch_private(self._resources, unique, action == "hide")
        for rid in unique:
            try:
                if action == "trash":
                    row = await self.trash(rid)
                    if row is None:
                        failed.append(ResourceBatchFailedItem(id=rid, message="resource not found"))
                    else:
                        ok.append(rid)
                elif action == "restore":
                    row = await self.restore(rid)
                    if row is None:
                        failed.append(ResourceBatchFailedItem(id=rid, message="resource not found"))
                    else:
                        ok.append(rid)
                elif action == "purge":
                    dropped = await self.purge(rid)
                    if dropped:
                        ok.append(rid)
                    else:
                        failed.append(ResourceBatchFailedItem(id=rid, message="resource not found"))
                elif action == "add_tags":
                    if not names:
                        failed.append(ResourceBatchFailedItem(id=rid, message="empty tags"))
                    else:
                        await self._resources.add_tags_union(rid, names)
                        ok.append(rid)
                elif action in ("add_categories", "remove_categories"):
                    if not category_ids:
                        failed.append(ResourceBatchFailedItem(id=rid, message="empty categories"))
                        continue
                    resource = await self._resources.get(rid)
                    if resource is None:
                        failed.append(ResourceBatchFailedItem(id=rid, message="resource not found"))
                        continue
                    selected = [await self._categories.get(cid) for cid in category_ids]
                    if any(item is None or item.type != resource.type for item in selected):
                        failed.append(ResourceBatchFailedItem(id=rid, message="category type mismatch"))
                        continue
                    current = {
                        category.id for category in (resource.categories or []) if category.id is not None
                    }
                    if action == "add_categories":
                        current.update(int(cid) for cid in category_ids)
                    else:
                        current.difference_update(int(cid) for cid in category_ids)
                    await self._resources.set_categories(rid, sorted(current))
                    ok.append(rid)
                elif action in ("add_characters", "remove_characters"):
                    if not character_ids:
                        failed.append(ResourceBatchFailedItem(id=rid, message="empty characters"))
                        continue
                    selected = [await character_repo.get(cid) for cid in character_ids]
                    if any(item is None for item in selected):
                        failed.append(ResourceBatchFailedItem(id=rid, message="character not found"))
                        continue
                    if action == "add_characters":
                        await character_repo.add_resources([rid], character_ids)
                    else:
                        await character_repo.remove_resources([rid], character_ids)
                    ok.append(rid)
                elif action in ("add_persons", "remove_persons"):
                    if not person_ids:
                        failed.append(ResourceBatchFailedItem(id=rid, message="empty persons"))
                        continue
                    selected = [await person_repo.get(pid) for pid in person_ids]
                    if any(item is None for item in selected):
                        failed.append(ResourceBatchFailedItem(id=rid, message="person not found"))
                        continue
                    if action == "add_persons":
                        await person_repo.add_resources([rid], person_ids)
                    else:
                        await person_repo.remove_resources([rid], person_ids)
                    ok.append(rid)
                else:
                    failed.append(ResourceBatchFailedItem(id=rid, message="invalid action"))
            except InvalidStateError:
                failed.append(ResourceBatchFailedItem(id=rid, message="resource is not trashed"))
            except Exception:
                await self._resources.rollback()
                logger.exception("批量操作失败 id=%s action=%s", rid, action)
                failed.append(ResourceBatchFailedItem(id=rid, message="operation failed"))
        return ResourceBatchResult(ok=ok, failed=failed)
