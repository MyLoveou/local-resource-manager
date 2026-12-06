"""Export a collection's primary files to a directory."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from fastapi import HTTPException

from app.library.application.export_naming import export_name
from app.library.application.schemas import CollectionExportResult
from app.library.domain.media_types import FILE_ROLE_PRIMARY
from app.library.domain.models import Resource
from app.library.infrastructure.repositories_resources import ResourceRepository


async def export_collection(
    resources: ResourceRepository, members: list[Resource], target_dir: str
) -> CollectionExportResult:
    """Copy primary files in collection order; skip missing files."""
    if not members:
        raise HTTPException(status_code=422, detail="collection has no members")
    target = Path(target_dir).resolve()
    if not target.is_dir():
        raise HTTPException(status_code=400, detail="target directory not found")
    exported = 0
    skipped = 0
    for index, resource in enumerate(members, start=1):
        file_row = (
            await resources.get_file_by_role(resource.id, FILE_ROLE_PRIMARY)
            if resource.id is not None
            else None
        )
        if file_row is None or not file_row.path:
            skipped += 1
            continue
        source = Path(file_row.path)
        if not source.is_file():
            skipped += 1
            continue
        name = export_name(index, resource.title, source.suffix)
        try:
            await asyncio.to_thread(shutil.copy2, source, target / name)
            exported += 1
        except OSError:
            skipped += 1
    return CollectionExportResult(exported=exported, skipped=skipped, target_dir=str(target))
