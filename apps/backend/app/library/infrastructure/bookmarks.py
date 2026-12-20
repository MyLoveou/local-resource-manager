from __future__ import annotations

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession


def _clean(path: str | None) -> str:
    value = (path or "").strip().strip("/")
    if not value:
        return ""
    parts = [part.strip() for part in value.split("/") if part.strip()]
    if any(part in (".", "..") for part in parts):
        raise ValueError("invalid folder path")
    return "/".join(parts)


async def _ensure_paths(session: AsyncSession, paths: list[str]) -> None:
    seen: set[str] = set()
    rows: list[dict] = []
    for path in paths:
        clean = _clean(path)
        if not clean:
            continue
        parts = clean.split("/")
        for index in range(1, len(parts) + 1):
            prefix = "/".join(parts[:index])
            if prefix in seen:
                continue
            seen.add(prefix)
            rows.append(
                {
                    "path": prefix,
                    "name": parts[index - 1],
                    "parent_path": "/".join(parts[: index - 1]),
                }
            )
    if rows:
        await session.execute(
            text(
                "INSERT OR IGNORE INTO bookmark_folders(path, name, parent_path) "
                "VALUES (:path, :name, :parent_path)"
            ),
            rows,
        )


async def _prune_empty_folders(session: AsyncSession) -> None:
    """Remove auto-derived folders that no longer contain bookmarks.

    Manually created groups (manual=1) survive even when empty, and so do their
    ancestors. Imported/auto folders (the previous behaviour kept them forever
    after deleting bookmarks) are removed when their whole subtree is empty.
    """
    await session.execute(
        text(
            "DELETE FROM bookmark_folders WHERE manual = 0 "
            "AND NOT EXISTS (SELECT 1 FROM bookmarks b WHERE b.folder = bookmark_folders.path "
            "OR (length(b.folder) > length(bookmark_folders.path) "
            "AND substr(b.folder, 1, length(bookmark_folders.path) + 1) = bookmark_folders.path || '/')) "
            "AND NOT EXISTS (SELECT 1 FROM bookmark_folders child WHERE child.manual = 1 "
            "AND (child.path = bookmark_folders.path OR (length(child.path) > length(bookmark_folders.path) "
            "AND substr(child.path, 1, length(bookmark_folders.path) + 1) = bookmark_folders.path || '/')))"
        )
    )


async def ensure_folders(session: AsyncSession, paths: list[str]) -> None:
    await _ensure_paths(session, paths)
    await session.commit()


async def list_bookmarks(session: AsyncSession):
    result = await session.execute(
        text(
            "SELECT id, title, url, folder FROM bookmarks "
            "ORDER BY folder, title COLLATE NOCASE, id"
        )
    )
    return result.mappings().all()


async def list_folders(session: AsyncSession):
    paths = [
        row[0]
        for row in (
            await session.execute(
                text("SELECT DISTINCT folder FROM bookmarks WHERE folder <> ''")
            )
        ).all()
    ]
    await _ensure_paths(session, paths)
    await _prune_empty_folders(session)
    await session.commit()
    result = await session.execute(
        text(
            "SELECT f.path, f.name, f.parent_path, f.position, COUNT(b.id) AS count "
            "FROM bookmark_folders f LEFT JOIN bookmarks b ON b.folder = f.path "
            "GROUP BY f.path, f.name, f.parent_path, f.position "
            "ORDER BY f.parent_path, f.position, f.name COLLATE NOCASE"
        )
    )
    return result.mappings().all()


async def create_folder(session: AsyncSession, path: str) -> bool:
    clean = _clean(path)
    if not clean or await folder_exists(session, clean):
        return False
    await _ensure_paths(session, [clean])
    await session.execute(
        text("UPDATE bookmark_folders SET manual = 1 WHERE path = :path"), {"path": clean}
    )
    await session.commit()
    return True


async def folder_exists(session: AsyncSession, path: str) -> bool:
    clean = _clean(path)
    if not clean:
        return False
    row = await session.execute(
        text("SELECT 1 FROM bookmark_folders WHERE path = :path"), {"path": clean}
    )
    return row.scalar_one_or_none() is not None


async def rename_folder(session: AsyncSession, path: str, new_name: str) -> int:
    clean = _clean(path)
    if not clean:
        return 0
    parent = clean.rsplit("/", 1)[0] if "/" in clean else ""
    return await move_folder(session, clean, parent, new_name)


async def move_folder(
    session: AsyncSession, path: str, parent_path: str, new_name: str | None = None
) -> int:
    clean = _clean(path)
    parent = _clean(parent_path)
    if not clean:
        return 0
    name = (new_name or clean.rsplit("/", 1)[-1]).strip()
    if not name or "/" in name or name in (".", ".."):
        raise ValueError("invalid folder name")
    target = f"{parent}/{name}" if parent else name
    if target == clean:
        return 0
    if target.startswith(clean + "/"):
        raise ValueError("cannot move a folder into itself")
    exists = (
        await session.execute(
            text("SELECT 1 FROM bookmark_folders WHERE path = :path"), {"path": target}
        )
    ).scalar_one_or_none()
    if exists:
        raise ValueError("folder already exists")

    bookmark_result = await session.execute(
        text(
            "UPDATE bookmarks SET folder = :target || substr(folder, length(:path) + 1) "
            "WHERE folder = :path OR folder LIKE :path || '/%'"
        ),
        {"path": clean, "target": target},
    )
    await session.execute(
        text(
            "UPDATE bookmark_folders SET "
            "path = :target || substr(path, length(:path) + 1), "
            "parent_path = CASE WHEN path = :path THEN :parent "
            "ELSE :target || substr(parent_path, length(:path) + 1) END, "
            "name = CASE WHEN path = :path THEN :name ELSE name END "
            "WHERE path = :path OR path LIKE :path || '/%'"
        ),
        {"path": clean, "target": target, "parent": parent, "name": name},
    )
    await session.commit()
    return int(bookmark_result.rowcount or 0)


async def delete_folder(session: AsyncSession, path: str) -> int | None:
    clean = _clean(path)
    if not clean:
        return None
    result = await session.execute(
        text(
            "DELETE FROM bookmark_folders WHERE path = :path OR path LIKE :path || '/%'"
        ),
        {"path": clean},
    )
    if not result.rowcount:
        await session.commit()
        return None
    bookmark_result = await session.execute(
        text(
            "UPDATE bookmarks SET folder = '' "
            "WHERE folder = :path OR folder LIKE :path || '/%'"
        ),
        {"path": clean},
    )
    await session.commit()
    return int(bookmark_result.rowcount or 0)


async def save_bookmark(session: AsyncSession, fields: dict, bookmark_id: int | None):
    fields["folder"] = _clean(fields.get("folder"))
    await _ensure_paths(session, [fields["folder"]])
    query = (
        "INSERT INTO bookmarks(title,url,folder) VALUES (:title,:url,:folder)"
        if bookmark_id is None
        else "UPDATE bookmarks SET title=:title,url=:url,folder=:folder WHERE id=:id"
    )
    result = await session.execute(
        text(query + " RETURNING id,title,url,folder"), {**fields, "id": bookmark_id}
    )
    row = result.mappings().one_or_none()
    await session.commit()
    return row


async def remove_bookmark(session: AsyncSession, bookmark_id: int) -> bool:
    result = await session.execute(
        text("DELETE FROM bookmarks WHERE id=:id RETURNING id"), {"id": bookmark_id}
    )
    found = result.scalar_one_or_none() is not None
    await _prune_empty_folders(session)
    await session.commit()
    return found


async def remove_bookmarks(session: AsyncSession, ids: list[int]) -> int:
    if not ids:
        return 0
    result = await session.execute(
        text("DELETE FROM bookmarks WHERE id IN :ids").bindparams(
            bindparam("ids", expanding=True)
        ),
        {"ids": ids},
    )
    await _prune_empty_folders(session)
    await session.commit()
    return int(result.rowcount or 0)


async def move_bookmarks(session: AsyncSession, ids: list[int], folder: str) -> int:
    if not ids:
        return 0
    clean = _clean(folder)
    await _ensure_paths(session, [clean])
    result = await session.execute(
        text("UPDATE bookmarks SET folder = :folder WHERE id IN :ids").bindparams(
            bindparam("ids", expanding=True)
        ),
        {"folder": clean, "ids": ids},
    )
    await session.commit()
    return int(result.rowcount or 0)


async def import_bookmarks(session: AsyncSession, rows: list[dict]) -> int:
    """Upsert by URL. Existing rows keep their id and get fresh folder/title/icon."""
    if not rows:
        return 0
    seen: set[str] = set()
    unique: list[dict] = []
    for row in rows:
        url = row["url"]
        if url in seen:
            continue
        seen.add(url)
        unique.append(row)
    await _ensure_paths(session, [row.get("folder", "") for row in unique])
    existing = set(
        (
            await session.execute(
                text("SELECT url FROM bookmarks WHERE url IN :urls").bindparams(
                    bindparam("urls", expanding=True)
                ),
                {"urls": [row["url"] for row in unique]},
            )
        ).scalars()
    )
    fresh = [row for row in unique if row["url"] not in existing]
    if fresh:
        for row in fresh:
            row.setdefault("icon", None)
        await session.execute(
            text(
                "INSERT INTO bookmarks(title,url,folder,icon) "
                "VALUES (:title,:url,:folder,:icon)"
            ),
            fresh,
        )
    updates = [
        {
            "url": row["url"],
            "title": row["title"],
            "folder": _clean(row.get("folder")),
            "icon": row.get("icon"),
        }
        for row in unique
        if row["url"] in existing
    ]
    if updates:
        await session.execute(
            text(
                "UPDATE bookmarks SET title = :title, folder = :folder, "
                "icon = COALESCE(:icon, icon) WHERE url = :url"
            ),
            updates,
        )
    await session.commit()
    return len(fresh)

