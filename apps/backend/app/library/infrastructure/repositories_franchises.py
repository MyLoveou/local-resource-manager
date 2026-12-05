"""通用系列仓储：跨资源类型的作品系列（如电影三部曲），成员按手动 position 排序。"""

from __future__ import annotations

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.media_types import FILE_ROLE_THUMBNAIL
from app.library.domain.models import Franchise, FranchiseItem, ResourceStatus, ResourceType
from app.library.infrastructure.media_paths import file_content_url, media_path
from app.library.infrastructure.orm import (
    FileRow,
    FranchiseItemRow,
    FranchiseRow,
    ResourceRow,
)
from app.shared.utils.time import db_now


class FranchiseRepository:
    """franchises（系列）与 franchise_items（有序成员）的读写。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ---------- 读 ----------

    async def list(self) -> list[Franchise]:
        rows = (
            await self._session.execute(
                select(FranchiseRow).order_by(
                    FranchiseRow.updated_at.desc(), FranchiseRow.id.desc()
                )
            )
        ).scalars().all()
        ids = [int(row.id) for row in rows]
        counts = await self._member_counts(ids)
        covers = await self._franchise_covers(ids)
        return [
            Franchise(
                id=int(row.id),
                name=row.name,
                description=row.description,
                cover_file_id=row.cover_file_id,
                cover_path=covers.get(int(row.id)),
                member_count=counts.get(int(row.id), 0),
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ]

    async def get(self, franchise_id: int) -> Franchise | None:
        row = await self._session.get(FranchiseRow, franchise_id)
        if row is None:
            return None
        items = await self._items(franchise_id)
        counts = await self._member_counts([franchise_id])
        covers = await self._franchise_covers([franchise_id])
        return Franchise(
            id=int(row.id),
            name=row.name,
            description=row.description,
            cover_file_id=row.cover_file_id,
            cover_path=covers.get(int(row.id)),
            member_count=counts.get(int(row.id), 0),
            items=items,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    # ---------- 写 ----------

    async def create(self, name: str, description: str | None = None) -> Franchise:
        row = FranchiseRow(name=name.strip(), description=description)
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return Franchise(
            id=int(row.id),
            name=row.name,
            description=row.description,
            cover_file_id=row.cover_file_id,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def update(self, franchise_id: int, **values: object) -> Franchise | None:
        row = await self._session.get(FranchiseRow, franchise_id)
        if row is None:
            return None
        name = values.get("name")
        if isinstance(name, str) and name.strip():
            row.name = name.strip()
        if "description" in values:
            description = values["description"]
            row.description = str(description) if description is not None else None
        row.updated_at = db_now()
        await self._session.commit()
        await self._session.refresh(row)
        return await self.get(franchise_id)

    async def delete(self, franchise_id: int) -> bool:
        row = await self._session.get(FranchiseRow, franchise_id)
        if row is None:
            return False
        # 显式删成员，不依赖连接是否开启 SQLite 外键级联。
        await self._session.execute(
            delete(FranchiseItemRow).where(FranchiseItemRow.franchise_id == franchise_id)
        )
        await self._session.delete(row)
        await self._session.commit()
        return True

    async def add_item(
        self,
        franchise_id: int,
        resource_id: int,
        note: str | None = None,
    ) -> FranchiseItem | None:
        """加成员；资源不存在返回 None，重复添加返回已有成员（不报 500）。"""
        resource = await self._session.get(ResourceRow, resource_id)
        if resource is None:
            return None
        existing = (
            await self._session.execute(
                select(FranchiseItemRow).where(
                    FranchiseItemRow.franchise_id == franchise_id,
                    FranchiseItemRow.resource_id == resource_id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            if note is not None and note != existing.note:
                existing.note = note
                await self._touch(franchise_id)
                await self._session.commit()
            return await self._item_domain(existing, resource)
        max_position = (
            await self._session.execute(
                select(func.max(FranchiseItemRow.position)).where(
                    FranchiseItemRow.franchise_id == franchise_id
                )
            )
        ).scalar()
        item = FranchiseItemRow(
            franchise_id=franchise_id,
            resource_id=resource_id,
            position=(int(max_position) + 1) if max_position is not None else 0,
            note=note,
        )
        self._session.add(item)
        await self._touch(franchise_id)
        await self._session.commit()
        await self._session.refresh(item)
        return await self._item_domain(item, resource)

    async def remove_item(self, franchise_id: int, resource_id: int) -> bool:
        item = (
            await self._session.execute(
                select(FranchiseItemRow).where(
                    FranchiseItemRow.franchise_id == franchise_id,
                    FranchiseItemRow.resource_id == resource_id,
                )
            )
        ).scalar_one_or_none()
        if item is None:
            return False
        await self._session.delete(item)
        await self._session.flush()
        await self._compact_positions(franchise_id)
        await self._touch(franchise_id)
        await self._session.commit()
        return True

    async def reorder(self, franchise_id: int, resource_ids: list[int]) -> Franchise | None:
        """按传入 resourceId 顺序写 position；未列出的成员保持原相对顺序追加。"""
        franchise = await self._session.get(FranchiseRow, franchise_id)
        if franchise is None:
            return None
        rows = (
            await self._session.execute(
                select(FranchiseItemRow).where(FranchiseItemRow.franchise_id == franchise_id)
            )
        ).scalars().all()
        by_resource = {int(row.resource_id): row for row in rows}
        ordered: list[int] = []
        seen: set[int] = set()
        for resource_id in resource_ids:
            if resource_id in by_resource and resource_id not in seen:
                ordered.append(resource_id)
                seen.add(resource_id)
        remaining = sorted(
            (row for row in rows if int(row.resource_id) not in seen),
            key=lambda row: (int(row.position), int(row.id)),
        )
        ordered.extend(int(row.resource_id) for row in remaining)
        for position, resource_id in enumerate(ordered):
            by_resource[resource_id].position = position
        await self._touch(franchise_id)
        await self._session.commit()
        return await self.get(franchise_id)

    # ---------- 内部 ----------

    async def _items(self, franchise_id: int) -> list[FranchiseItem]:
        rows = (
            await self._session.execute(
                select(FranchiseItemRow, ResourceRow)
                .join(ResourceRow, ResourceRow.id == FranchiseItemRow.resource_id)
                .where(
                    FranchiseItemRow.franchise_id == franchise_id,
                    ResourceRow.status == ResourceStatus.ACTIVE.value,
                )
                .order_by(FranchiseItemRow.position, FranchiseItemRow.id)
            )
        ).all()
        resource_ids = [int(resource.id) for _item, resource in rows]
        thumbs = await self._thumbnail_files(resource_ids)
        return [
            self._item_from_rows(item, resource, thumbs.get(int(resource.id)))
            for item, resource in rows
        ]

    async def _item_domain(self, item: FranchiseItemRow, resource: ResourceRow) -> FranchiseItem:
        thumbs = await self._thumbnail_files([int(resource.id)])
        return self._item_from_rows(item, resource, thumbs.get(int(resource.id)))

    @staticmethod
    def _item_from_rows(
        item: FranchiseItemRow,
        resource: ResourceRow,
        thumb_file_id: int | None,
    ) -> FranchiseItem:
        cover_path = (
            file_content_url(int(resource.id), thumb_file_id)
            if thumb_file_id is not None
            else media_path(resource.cover_path)
        )
        return FranchiseItem(
            resource_id=int(resource.id),
            title=resource.title,
            type=ResourceType(resource.type),
            cover_path=cover_path,
            position=int(item.position),
            note=item.note,
        )

    async def _thumbnail_files(self, resource_ids: list[int]) -> dict[int, int]:
        """resourceId → 第一张缩略图 fileId。"""
        result: dict[int, int] = {}
        if not resource_ids:
            return result
        rows = (
            await self._session.execute(
                select(FileRow.resource_id, FileRow.id)
                .where(
                    FileRow.resource_id.in_(resource_ids),
                    FileRow.role == FILE_ROLE_THUMBNAIL,
                )
                .order_by(FileRow.id)
            )
        ).all()
        for resource_id, file_id in rows:
            result.setdefault(int(resource_id), int(file_id))
        return result

    async def _member_counts(self, franchise_ids: list[int]) -> dict[int, int]:
        if not franchise_ids:
            return {}
        rows = (
            await self._session.execute(
                select(FranchiseItemRow.franchise_id, func.count())
                .join(ResourceRow, ResourceRow.id == FranchiseItemRow.resource_id)
                .where(
                    FranchiseItemRow.franchise_id.in_(franchise_ids),
                    ResourceRow.status == ResourceStatus.ACTIVE.value,
                )
                .group_by(FranchiseItemRow.franchise_id)
            )
        ).all()
        return {int(franchise_id): int(count) for franchise_id, count in rows}

    async def _franchise_covers(self, franchise_ids: list[int]) -> dict[int, str]:
        """系列封面：显式 cover_file_id 优先，否则取第一个 active 成员的缩略图/封面。"""
        covers: dict[int, str] = {}
        if not franchise_ids:
            return covers
        explicit = (
            await self._session.execute(
                select(FranchiseRow.id, FileRow.resource_id, FileRow.id)
                .join(FileRow, FileRow.id == FranchiseRow.cover_file_id)
                .where(FranchiseRow.id.in_(franchise_ids))
            )
        ).all()
        for franchise_id, resource_id, file_id in explicit:
            covers[int(franchise_id)] = file_content_url(int(resource_id), int(file_id))
        missing = [franchise_id for franchise_id in franchise_ids if franchise_id not in covers]
        if not missing:
            return covers
        ranked = (
            select(
                FranchiseItemRow.franchise_id.label("franchise_id"),
                ResourceRow.id.label("resource_id"),
                ResourceRow.cover_path.label("cover_path"),
                FileRow.id.label("thumb_file_id"),
                func.row_number()
                .over(
                    partition_by=FranchiseItemRow.franchise_id,
                    order_by=(FranchiseItemRow.position, FranchiseItemRow.id),
                )
                .label("rn"),
            )
            .join(ResourceRow, ResourceRow.id == FranchiseItemRow.resource_id)
            .outerjoin(
                FileRow,
                (FileRow.resource_id == ResourceRow.id)
                & (FileRow.role == FILE_ROLE_THUMBNAIL),
            )
            .where(
                FranchiseItemRow.franchise_id.in_(missing),
                ResourceRow.status == ResourceStatus.ACTIVE.value,
            )
            .subquery()
        )
        rows = (
            await self._session.execute(
                select(
                    ranked.c.franchise_id,
                    ranked.c.resource_id,
                    ranked.c.cover_path,
                    ranked.c.thumb_file_id,
                ).where(ranked.c.rn == 1)
            )
        ).all()
        for franchise_id, resource_id, cover_path, thumb_file_id in rows:
            if int(franchise_id) in covers:
                continue
            if thumb_file_id is not None:
                covers[int(franchise_id)] = file_content_url(int(resource_id), int(thumb_file_id))
            elif cover_path:
                signed = media_path(cover_path)
                if signed:
                    covers[int(franchise_id)] = signed
        return covers

    async def _compact_positions(self, franchise_id: int) -> None:
        rows = (
            await self._session.execute(
                select(FranchiseItemRow)
                .where(FranchiseItemRow.franchise_id == franchise_id)
                .order_by(FranchiseItemRow.position, FranchiseItemRow.id)
            )
        ).scalars().all()
        for position, row in enumerate(rows):
            row.position = position

    async def _touch(self, franchise_id: int) -> None:
        await self._session.execute(
            update(FranchiseRow)
            .where(FranchiseRow.id == franchise_id)
            .values(updated_at=db_now())
        )
