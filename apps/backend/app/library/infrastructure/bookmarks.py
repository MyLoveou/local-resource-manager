from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession


async def list_bookmarks(session: AsyncSession):
    result = await session.execute(text("SELECT id, title, url, folder FROM bookmarks ORDER BY folder, title COLLATE NOCASE, id"))
    return result.mappings().all()


async def save_bookmark(session: AsyncSession, fields: dict, bookmark_id: int | None):
    query = (
        "INSERT INTO bookmarks(title,url,folder) VALUES (:title,:url,:folder)"
        if bookmark_id is None else
        "UPDATE bookmarks SET title=:title,url=:url,folder=:folder WHERE id=:id"
    )
    result = await session.execute(text(query + " RETURNING id,title,url,folder"), {**fields, "id": bookmark_id})
    row = result.mappings().one_or_none()
    await session.commit()
    return row


async def remove_bookmark(session: AsyncSession, bookmark_id: int) -> bool:
    result = await session.execute(text("DELETE FROM bookmarks WHERE id=:id RETURNING id"), {"id": bookmark_id})
    found = result.scalar_one_or_none() is not None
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
    await session.commit()
    return int(result.rowcount or 0)


async def rename_folder(session: AsyncSession, path: str, new_name: str) -> int:
    """Rename a folder (and its descendants) in place. Returns affected rows."""
    parent = path.rsplit("/", 1)[0] if "/" in path else ""
    target = f"{parent}/{new_name}" if parent else new_name
    result = await session.execute(
        text(
            "UPDATE bookmarks SET folder = :target || substr(folder, length(:path) + 1) "
            "WHERE folder = :path OR folder LIKE :path || '/%'"
        ),
        {"path": path, "target": target},
    )
    await session.commit()
    return int(result.rowcount or 0)


async def delete_folder(session: AsyncSession, path: str) -> int:
    """Delete a folder only: bookmarks move to the unfiled group."""
    result = await session.execute(
        text(
            "UPDATE bookmarks SET folder = '' "
            "WHERE folder = :path OR folder LIKE :path || '/%'"
        ),
        {"path": path},
    )
    await session.commit()
    return int(result.rowcount or 0)


async def import_bookmarks(session: AsyncSession, rows: list[dict]) -> int:
    """按 URL 去重后批量插入，返回新增数量。"""
    if not rows:
        return 0
    seen: set[str] = set()
    unique = []
    for row in rows:
        url = row["url"]
        if url in seen:
            continue
        seen.add(url)
        unique.append(row)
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
            text("INSERT INTO bookmarks(title,url,folder,icon) VALUES (:title,:url,:folder,:icon)"),
            fresh,
        )
    backfill = [
        {"url": row["url"], "icon": row["icon"]}
        for row in unique
        if row.get("icon") and row["url"] in existing
    ]
    if backfill:
        await session.execute(
            text("UPDATE bookmarks SET icon = :icon WHERE url = :url AND icon IS NULL"),
            backfill,
        )
    await session.commit()
    return len(fresh)
