import asyncio
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field, HttpUrl, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.application import bookmark_icons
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
        if value.scheme not in ("http", "https") or value.username or value.password:
            raise ValueError("HTTP(S) URL without credentials required")
        return value


class Bookmark(BookmarkInput):
    id: int


class BookmarkImportResult(StrictApiModel):
    added: int
    skipped: int


class BookmarkIds(StrictApiModel):
    ids: list[int] = Field(min_length=1, max_length=5000)


class BookmarkDeleteResult(StrictApiModel):
    removed: int


class BookmarkFolderPath(StrictApiModel):
    path: str = Field(min_length=1, max_length=100)

    @field_validator("path")
    @classmethod
    def clean_path(cls, value: str) -> str:
        value = value.strip().strip("/")
        if not value or any(part in ("", ".", "..") for part in value.split("/")):
            raise ValueError("invalid folder path")
        return value


class BookmarkFolderRename(BookmarkFolderPath):
    new_name: str = Field(min_length=1, max_length=100)

    @field_validator("new_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value or "/" in value or value in (".", ".."):
            raise ValueError("invalid folder name")
        return value


class BookmarkFolderResult(StrictApiModel):
    affected: int


class BookmarkFolderOut(BookmarkFolderPath):
    name: str
    parent_path: str
    position: int
    count: int


class BookmarkFolderCreate(BookmarkFolderPath):
    pass


class BookmarkFolderMove(BookmarkFolderPath):
    parent_path: str = Field(default="", max_length=100)

    @field_validator("parent_path")
    @classmethod
    def clean_parent(cls, value: str) -> str:
        value = value.strip().strip("/")
        if value and any(part in ("", ".", "..") for part in value.split("/")):
            raise ValueError("invalid parent path")
        return value


class BookmarkMove(StrictApiModel):
    ids: list[int] = Field(min_length=1, max_length=5000)
    folder: str = Field(default="", max_length=100)

    @field_validator("folder")
    @classmethod
    def clean_folder(cls, value: str) -> str:
        value = value.strip().strip("/")
        if value and any(part in ("", ".", "..") for part in value.split("/")):
            raise ValueError("invalid folder")
        return value


class BookmarkMoveResult(StrictApiModel):
    moved: int


class BrowserBookmarkSource(StrictApiModel):
    id: str
    browser: str
    profile: str
    count: int


class BrowserBookmarkImport(StrictApiModel):
    source_id: str = Field(min_length=1, max_length=200)


router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])


@router.get("", response_model=list[Bookmark])
async def list_items(session: AsyncSession = Depends(get_session)):
    return await repo.list_bookmarks(session)


@router.get("/folders", response_model=list[BookmarkFolderOut])
async def list_folders(session: AsyncSession = Depends(get_session)):
    return await repo.list_folders(session)


@router.post("/folders", response_model=BookmarkFolderOut, status_code=201)
async def create_folder(
    body: BookmarkFolderCreate, session: AsyncSession = Depends(get_session)
) -> BookmarkFolderOut:
    created = await repo.create_folder(session, body.path)
    if not created:
        raise HTTPException(409, detail="Folder already exists")
    await repo.ensure_folders(session, [body.path])
    rows = await repo.list_folders(session)
    row = next((item for item in rows if item["path"] == body.path), None)
    if row is None:
        raise HTTPException(404, detail="Folder not found")
    return BookmarkFolderOut(**dict(row))


@router.post("/folders/move", response_model=BookmarkFolderResult)
async def move_folder(
    body: BookmarkFolderMove, session: AsyncSession = Depends(get_session)
) -> BookmarkFolderResult:
    try:
        affected = await repo.move_folder(session, body.path, body.parent_path)
    except ValueError as exc:
        raise HTTPException(409, detail=str(exc)) from exc
    return BookmarkFolderResult(affected=affected)


@router.post("/move", response_model=BookmarkMoveResult)
async def move_items(
    body: BookmarkMove, session: AsyncSession = Depends(get_session)
) -> BookmarkMoveResult:
    moved = await repo.move_bookmarks(session, body.ids, body.folder)
    return BookmarkMoveResult(moved=moved)


@router.post("/folders/rename", response_model=BookmarkFolderResult)
async def rename_folder(
    body: BookmarkFolderRename, session: AsyncSession = Depends(get_session)
) -> BookmarkFolderResult:
    if not await repo.folder_exists(session, body.path):
        raise HTTPException(404, detail="Folder not found")
    try:
        affected = await repo.rename_folder(session, body.path, body.new_name)
    except ValueError as exc:
        raise HTTPException(409, detail=str(exc)) from exc
    return BookmarkFolderResult(affected=affected)


@router.post("/folders/delete", response_model=BookmarkFolderResult)
async def delete_folder(
    body: BookmarkFolderPath, session: AsyncSession = Depends(get_session)
) -> BookmarkFolderResult:
    affected = await repo.delete_folder(session, body.path)
    if affected is None:
        raise HTTPException(404, detail="Folder not found")
    return BookmarkFolderResult(affected=affected)


@router.get("/{bookmark_id}/icon")
async def bookmark_icon(
    bookmark_id: int, session: AsyncSession = Depends(get_session)
) -> Response:
    """Return the site icon through the local backend so CSP stays same-origin."""
    result = await session.execute(
        text("SELECT url, icon FROM bookmarks WHERE id = :id"), {"id": bookmark_id}
    )
    row = result.mappings().one_or_none()
    if row is None:
        raise HTTPException(404, detail="Bookmark not found")
    if row["icon"]:
        data = bytes(row["icon"])
        media_type = bookmark_icons.media_type(data) or "image/x-icon"
        return Response(
            content=data,
            media_type=media_type,
            headers={"Cache-Control": "private, max-age=604800"},
        )
    host = urlparse(row["url"]).hostname or ""
    icon = await asyncio.to_thread(bookmark_icons.load_icon, host)
    if icon is None:
        raise HTTPException(404, detail="Icon not found")
    data, media_type = icon
    return Response(
        content=data,
        media_type=media_type,
        headers={"Cache-Control": "private, max-age=604800"},
    )


@router.post("/import", response_model=BookmarkImportResult)
async def import_items(
    body: list[BookmarkInput], session: AsyncSession = Depends(get_session)
) -> BookmarkImportResult:
    rows = [item.model_dump(mode="json") for item in body]
    added = await repo.import_bookmarks(session, rows)
    return BookmarkImportResult(added=added, skipped=len(rows) - added)


@router.get("/browser-sources", response_model=list[BrowserBookmarkSource])
async def list_browser_sources() -> list[BrowserBookmarkSource]:
    from app.library.application import bookmark_sources

    return [
        BrowserBookmarkSource(
            id=source["id"],
            browser=source["browser"],
            profile=source["profile"],
            count=source["count"],
        )
        for source in bookmark_sources.browser_sources()
    ]


@router.post("/browser-import", response_model=BookmarkImportResult)
async def import_browser_source(
    body: BrowserBookmarkImport, session: AsyncSession = Depends(get_session)
) -> BookmarkImportResult:
    from app.library.application import bookmark_sources

    raw = bookmark_sources.read_source(body.source_id)
    rows = [
        {
            "title": (item.get("title") or item["url"])[:300],
            "url": item["url"],
            "folder": (item.get("folder") or "")[:100],
            "icon": item.get("icon"),
        }
        for item in raw
        if str(item.get("url", "")).startswith(("http://", "https://"))
    ]
    if not rows:
        raise HTTPException(404, detail="No bookmarks found for this browser profile")
    added = await repo.import_bookmarks(session, rows)
    return BookmarkImportResult(added=added, skipped=len(rows) - added)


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


@router.post("/batch-delete", response_model=BookmarkDeleteResult)
async def delete_items(
    body: BookmarkIds, session: AsyncSession = Depends(get_session)
) -> BookmarkDeleteResult:
    removed = await repo.remove_bookmarks(session, body.ids)
    return BookmarkDeleteResult(removed=removed)


@router.delete("/{bookmark_id}", status_code=204)
async def delete_item(bookmark_id: int, session: AsyncSession = Depends(get_session)) -> None:
    if not await repo.remove_bookmark(session, bookmark_id):
        raise HTTPException(404, detail="Bookmark not found")
