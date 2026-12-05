from sqlalchemy import text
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
