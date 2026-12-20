"""AV-specific enrichment during import."""

from __future__ import annotations

from pathlib import Path

from app.library.application.series_title import title_from_path
from app.library.domain.av_metadata import apply_av_metadata
from app.library.domain.models import Resource
from app.library.infrastructure.repositories_resources import ResourceRepository


async def apply_av_import(
    resource: Resource,
    root: Path,
    resources: ResourceRepository,
) -> None:
    """记录来源目录，并在标题可替换时补番号、日期与片商。"""
    resource.source_name = str(root)
    parsed_title, catalog = apply_av_metadata(resource.title, str(root))
    if not resource.id:
        return
    if catalog is not None:
        if not resource.title or resource.title in {root.name, title_from_path(root)}:
            resource.title = parsed_title
        resource.catalog = catalog
    # 即便没有番号也要落下来源目录，详情页的“识别番号”才有输入可解析。
    await resources.update(resource.id, resource, commit=False)
