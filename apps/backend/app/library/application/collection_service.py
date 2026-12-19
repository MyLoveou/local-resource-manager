"""合集用例（CollectionService）：CRUD + 成员增删排序 + 导出。"""
import asyncio

from app.library.application import export_progress
from app.library.application.collection_export import clean_export_files, export_collection
from app.library.application.collection_smart import (
    normalize_collection_rule,
    smart_collection_members,
)
from app.library.application.schemas import CollectionExportProgress, CollectionExportResult
from app.library.domain.models import Collection, Resource
from app.library.infrastructure.repositories import CollectionRepository, ResourceRepository
from app.shared.errors import AppError
from app.shared.log import logger


def _progress_schema(run: export_progress.ExportRun) -> CollectionExportProgress:
    """运行记录 → API DTO（percent 取整，前端直接画进度条）。"""
    percent = run.percent()
    return CollectionExportProgress(
        collection_id=run.collection_id,
        state=run.state,
        total=run.total,
        done=run.done,
        percent=int(percent or 0),
        running=run.running,
        target_dir=run.target_dir,
        error=run.error,
    )


class CollectionService:
    def __init__(self, collections: CollectionRepository, resources: ResourceRepository):
        self._collections = collections
        self._resources = resources

    async def list(self) -> list[Collection]:
        items = await self._collections.list()
        for item in items:
            if item.rule:
                item.member_count = len(
                    await smart_collection_members(self._resources, item.rule)
                )
        return items

    async def create(
        self, title: str, description: str | None, rule: dict | None = None
    ) -> Collection:
        if not (title or "").strip():
            raise AppError(status_code=422, detail="title required")
        rule = normalize_collection_rule(rule)
        return await self._collections.create(title, description, rule)

    async def get(self, collection_id: int) -> Collection:
        collection = await self._collections.get(collection_id)
        if collection is None:
            raise AppError(status_code=404, detail="collection not found")
        return collection

    async def patch(self, collection_id: int, title: str | None, description: str | None) -> Collection:
        existing = await self._collections.get(collection_id)
        if existing is None:
            raise AppError(status_code=404, detail="collection not found")
        next_title = title if title is not None else existing.title
        if not next_title.strip():
            raise AppError(status_code=422, detail="title required")
        next_desc = description if description is not None else existing.description
        updated = await self._collections.rename(collection_id, next_title, next_desc)
        assert updated is not None
        return updated

    async def delete(self, collection_id: int) -> None:
        if not await self._collections.delete(collection_id):
            raise AppError(status_code=404, detail="collection not found")

    async def members(self, collection_id: int) -> list[Resource]:
        collection = await self.get(collection_id)
        if collection.rule:
            return await smart_collection_members(self._resources, collection.rule)
        return await self._collections.members(collection_id)

    async def _manual(self, collection_id: int) -> Collection:
        collection = await self.get(collection_id)
        if collection.rule:
            raise AppError(status_code=422, detail="smart collection is read-only")
        return collection

    async def add_item(self, collection_id: int, resource_id: int) -> None:
        await self._manual(collection_id)
        if await self._resources.get(resource_id) is None:
            raise AppError(status_code=422, detail="resource not found")
        await self._collections.add_item(collection_id, resource_id)

    async def add_items(self, collection_id: int, resource_ids: list[int]) -> tuple[int, int, int]:
        """批量加入；返回 (added, skipped, missing)。"""
        await self._manual(collection_id)
        return await self._collections.add_items(collection_id, resource_ids)

    async def remove_item(self, collection_id: int, resource_id: int) -> None:
        await self._manual(collection_id)
        await self._collections.remove_item(collection_id, resource_id)

    async def remove_items(self, collection_id: int, resource_ids: list[int]) -> int:
        await self._manual(collection_id)
        return await self._collections.remove_items(collection_id, resource_ids)

    async def move_item(self, collection_id: int, resource_id: int, direction: str) -> None:
        await self._manual(collection_id)
        await self._collections.move_item(collection_id, resource_id, direction)

    async def collections_of(self, resource_id: int) -> list[Collection]:
        return await self._collections.collections_of(resource_id)

    async def export(self, collection_id: int, target_dir: str) -> CollectionExportResult:
        await self.get(collection_id)
        members = await self.members(collection_id)
        try:
            run = export_progress.begin(collection_id, target_dir)
        except export_progress.ExportInProgress:
            raise AppError(
                status_code=409,
                detail={"code": "export_running", "message": "export already running"},
            ) from None
        try:
            result = await export_collection(self._resources, members, target_dir, run)
        except asyncio.CancelledError:
            # 客户端断开/请求被取消：复制线程可能已产出一部分文件，补一次清理
            export_progress.finish(run, export_progress.STATE_CANCELLED)
            await asyncio.shield(asyncio.to_thread(clean_export_files, list(run.created)))
            raise
        except Exception as exc:
            export_progress.finish(run, export_progress.STATE_FAILED, error=str(exc))
            raise
        export_progress.finish(
            run,
            export_progress.STATE_CANCELLED if result.cancelled else export_progress.STATE_DONE,
        )
        return result

    def export_progress(self, collection_id: int) -> CollectionExportProgress:
        """查询导出进度；没有记录时返回 idle（前端据此显示未开始）。"""
        run = export_progress.get(collection_id)
        if run is None:
            return CollectionExportProgress(
                collection_id=collection_id,
                state=export_progress.STATE_IDLE,
                total=0,
                done=0,
                percent=0,
                running=False,
                target_dir="",
            )
        return _progress_schema(run)

    async def cancel_export(self, collection_id: int) -> CollectionExportProgress:
        await self.get(collection_id)
        run = export_progress.get(collection_id)
        if run is None or not run.running:
            raise AppError(
                status_code=409,
                detail={"code": "export_not_running", "message": "export not running"},
            )
        export_progress.cancel(collection_id)
        logger.info("合集导出取消: collection=%s", collection_id)
        return _progress_schema(run)

