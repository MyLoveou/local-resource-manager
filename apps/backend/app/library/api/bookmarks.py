from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, HttpUrl, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure import bookmarks as repo
from app.shared.db.db import get_session
from app.shared.models import StrictApiModel


class BookmarkInput(StrictApiModel):
    title: str = Field(min_length=1, max_length=300)
    url: HttpUrl
    folder: str = Field(default="", max_length=100)

    @field_validator("title", "folder", mode="before")
    @classmethod
    def strip_labels(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("url")
    @classmethod
    def validate_link(cls, value):
        if value.scheme != "https" or value.username or value.password:
            raise ValueError("HTTPS URL without credentials required")
        return value


class Bookmark(BookmarkInput):
    id: int


router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])


@router.get("", response_model=list[Bookmark])
async def list_items(session: AsyncSession = Depends(get_session)):
    return await repo.list_bookmarks(session)


async def _save(session: AsyncSession, body: BookmarkInput, bookmark_id: int | None):
    try:
        item = await repo.save_bookmark(session, body.model_dump(mode="json"), bookmark_id)
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(409, detail="Bookmark URL already saved") from exc
    if item is None:
        raise HTTPException(404, detail="Bookmark not found")
    return item


@router.post("", response_model=Bookmark, status_code=201)
async def create_item(body: BookmarkInput, session: AsyncSession = Depends(get_session)):
    return await _save(session, body, None)


@router.put("/{bookmark_id}", response_model=Bookmark)
async def update_item(bookmark_id: int, body: BookmarkInput, session: AsyncSession = Depends(get_session)):
    return await _save(session, body, bookmark_id)


@router.delete("/{bookmark_id}", status_code=204)
async def delete_item(bookmark_id: int, session: AsyncSession = Depends(get_session)) -> None:
    if not await repo.remove_bookmark(session, bookmark_id):
        raise HTTPException(404, detail="Bookmark not found")
