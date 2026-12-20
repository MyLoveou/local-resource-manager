"""Stored-path helpers for the episode editing endpoints."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.runtime_paths import (
    resolve_library_path,
    stored_library_path_variants,
    to_stored_library_path,
)


def resolve(raw: str) -> Path:
    return resolve_library_path(raw)


def stored(path: Path) -> str:
    return to_stored_library_path(path)


async def count_references(session: AsyncSession, path: Path) -> int:
    """Count rows pointing at this file in either legacy or relative spelling."""
    variants = stored_library_path_variants(path)
    return int(
        await session.scalar(
            text("SELECT COUNT(*) FROM files WHERE path IN :paths").bindparams(
                bindparam("paths", expanding=True)
            ),
            {"paths": variants},
        )
        or 0
    )
