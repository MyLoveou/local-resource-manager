"""导出源读取：合集导出需要的文件行视图（从 repositories_resources 拆出，过文件规模门禁）。"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.domain.media_types import (
    FILE_ROLE_EPISODE,
    FILE_ROLE_EXTRA,
    FILE_ROLE_PRIMARY,
)
from app.library.infrastructure.orm import EpisodeRow, ExtraRow, FileRow, SeasonRow


@dataclass(frozen=True)
class ExportSource:
    """导出源的只读视图：文件行 + 归属与排序信息（不含 ORM 对象，方便测试替换）。

    role 用文件角色语义：`primary` 主文件、`episode` 剧集、`extra` 特典。
    ordinal 是同一资源同一角色内的序号（主文件后备 / 特典第几个）。
    """

    resource_id: int
    role: str
    path: str
    size: int | None
    season_number: int | None = None
    episode_number: int | None = None
    label: str = ""
    ordinal: int = 0


class ExportSourceMixin:
    """导出源读取 mixin：由 ResourceRepository 组合，公开方法 `export_sources`。"""

    _session: AsyncSession

    async def export_sources(self, resource_ids: list[int]) -> list[ExportSource]:
        """导出用只读：一次取回这些资源的 primary / 剧集 / 特典文件行。

        顺序由调用方（成员顺序）决定外壳，这里保证同一资源内部稳定：
        主文件 → 季/集升序 → 特典 sort_index 升序。缺失路径的行不返回。
        """
        if not resource_ids:
            return []
        files = (
            await self._session.execute(
                select(FileRow).where(FileRow.resource_id.in_(resource_ids)).order_by(FileRow.id)
            )
        ).scalars().all()
        by_id = {row.id: row for row in files if row.id is not None}

        primaries: dict[int, list[FileRow]] = {}
        for row in files:
            if row.role == FILE_ROLE_PRIMARY:
                primaries.setdefault(row.resource_id, []).append(row)

        episodes = (
            await self._session.execute(
                select(
                    SeasonRow.resource_id,
                    SeasonRow.season_number,
                    EpisodeRow.episode_number,
                    EpisodeRow.file_id,
                    EpisodeRow.title,
                )
                .join(EpisodeRow, EpisodeRow.season_id == SeasonRow.id)
                .where(
                    SeasonRow.resource_id.in_(resource_ids),
                    EpisodeRow.status == "active",
                )
                .order_by(
                    SeasonRow.resource_id,
                    SeasonRow.sort_index,
                    SeasonRow.season_number,
                    EpisodeRow.sort_index,
                    EpisodeRow.episode_number,
                    EpisodeRow.id,
                )
            )
        ).all()
        extras = (
            await self._session.execute(
                select(ExtraRow.resource_id, ExtraRow.file_id, ExtraRow.title)
                .where(ExtraRow.resource_id.in_(resource_ids), ExtraRow.status == "active")
                .order_by(ExtraRow.resource_id, ExtraRow.sort_index, ExtraRow.id)
            )
        ).all()

        sources: list[ExportSource] = []
        for resource_id in resource_ids:
            for ordinal, row in enumerate(primaries.get(resource_id, [])):
                if not row.path:
                    continue
                sources.append(
                    ExportSource(
                        resource_id=resource_id,
                        role=FILE_ROLE_PRIMARY,
                        path=row.path,
                        size=row.size,
                        ordinal=ordinal,
                    )
                )
            for row in episodes:
                if row.resource_id != resource_id:
                    continue
                media = by_id.get(row.file_id)
                if media is None or not media.path:
                    continue
                sources.append(
                    ExportSource(
                        resource_id=resource_id,
                        role=FILE_ROLE_EPISODE,
                        path=media.path,
                        size=media.size,
                        season_number=row.season_number,
                        episode_number=row.episode_number,
                        label=row.title or "",
                    )
                )
            ordinal = 0
            for row in extras:
                if row.resource_id != resource_id:
                    continue
                media = by_id.get(row.file_id)
                if media is None or not media.path:
                    continue
                sources.append(
                    ExportSource(
                        resource_id=resource_id,
                        role=FILE_ROLE_EXTRA,
                        path=media.path,
                        size=media.size,
                        label=row.title or "",
                        ordinal=ordinal,
                    )
                )
                ordinal += 1
        return sources
