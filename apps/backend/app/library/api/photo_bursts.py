"""连拍堆叠（burst stacking）分组接口。

把同一批「拍摄时间相邻 ≤2 秒」的图片归成连拍组，供照片流折叠展示。
分组是查询时实时计算的，不落库、不加列，因此不需要迁移；
排序复用 files(role, exif_taken_at, id) 索引（migration 0049），
但没有「按天/按秒」的分组索引，最坏情况仍要扫描较多行，见 _collect_burst_groups。
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.library.domain.media_types import FILE_ROLE_PRIMARY, FILE_ROLE_THUMBNAIL
from app.library.domain.models import ResourceStatus, ResourceType
from app.library.infrastructure.media_paths import file_content_url
from app.library.infrastructure.orm import FileRow, ResourceRow
from app.library.infrastructure.resource_query import apply_privacy
from app.shared.db.db import get_session
from app.shared.models import ApiModel

router = APIRouter(prefix="/photos", tags=["library-photos"])

# 相邻两张的拍摄时间差不超过该秒数时归为同一连拍组。
BURST_GAP_SECONDS = 2.0
DEFAULT_GROUP_LIMIT = 50
MAX_GROUP_LIMIT = 200
# 提前返回 limit 个组时，最坏情况仍要读到「下一张更旧的图」才能确认最后一组闭合，
# 用分页遍历而不是一次 fetchall，避免把整库图片捞进内存。
_FETCH_CHUNK_ROWS = 500

# 查询列顺序：resource id、标题、主文件 id、拍摄时间、宽、高、缩略图文件 id。
_BurstRow = tuple[int, str | None, int, str, int | None, int | None, int | None]


class PhotoBurstItem(ApiModel):
    """连拍组内的一张图片，字段与照片墙 tile 对齐。"""

    id: int
    title: str
    thumb_url: str
    width: int | None
    height: int | None
    taken_at: str


class PhotoBurstGroup(ApiModel):
    """一组连拍照片；items 按拍摄时间升序，takenAt 是组内最早一张的时间。"""

    burst_id: str
    taken_at: str
    count: int
    items: list[PhotoBurstItem]


class PhotoBurstList(ApiModel):
    groups: list[PhotoBurstGroup]


def _parse_taken_at(value: str) -> datetime | None:
    """解析拍摄时间字符串；兼容 EXIF 原始格式、空格分隔与 Z 后缀。

    解析按 naive 本地时间处理时区后缀（统一折算成 UTC 后去掉 tzinfo），
    因为分组只关心相对差值，同一批数据格式一致时不会引入偏差。
    """
    text = value.strip()
    if not text:
        return None
    if len(text) >= 10 and text[4] == ":" and text[7] == ":":
        # EXIF 原始写法 "2026:10:17 10:00:00" -> "2026-10-17 10:00:00"
        text = f"{text[0:4]}-{text[5:7]}-{text[8:10]}{text[10:]}"
    if text.endswith(("Z", "z")):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


def _bursts_statement(date_from: str | None, date_to: str | None) -> tuple[Any, Any]:
    """active、type=image、未隐藏、带拍摄时间的主文件，预取缩略图 id。

    private 过滤走 apply_privacy：隐私门解锁时保留原图，语义与其它照片接口一致。
    """
    primary = aliased(FileRow)
    thumbnail = aliased(FileRow)
    stmt = (
        select(
            ResourceRow.id,
            ResourceRow.title,
            primary.id,
            primary.exif_taken_at,
            primary.width,
            primary.height,
            thumbnail.id,
        )
        .select_from(ResourceRow)
        .join(
            primary,
            and_(primary.resource_id == ResourceRow.id, primary.role == FILE_ROLE_PRIMARY),
        )
        .outerjoin(
            thumbnail,
            and_(
                thumbnail.resource_id == ResourceRow.id,
                thumbnail.role == FILE_ROLE_THUMBNAIL,
            ),
        )
        .where(
            ResourceRow.type == ResourceType.IMAGE.value,
            ResourceRow.status == ResourceStatus.ACTIVE.value,
            primary.exif_taken_at.is_not(None),
        )
    )
    stmt = apply_privacy(stmt)
    if date_from:
        stmt = stmt.where(func.substr(primary.exif_taken_at, 1, 10) >= date_from[:10])
    if date_to:
        stmt = stmt.where(func.substr(primary.exif_taken_at, 1, 10) <= date_to[:10])
    return stmt, primary


async def _fetch_rows(
    session: AsyncSession,
    stmt: Any,
    primary: Any,
    cursor: tuple[str, int] | None,
) -> list[_BurstRow]:
    """按 (拍摄时间倒序, 主文件 id 倒序) 取一页，keyset 游标避免 OFFSET 变慢。"""
    page = stmt.order_by(desc(primary.exif_taken_at), desc(primary.id))
    if cursor is not None:
        taken_at, file_id = cursor
        page = page.where(
            or_(
                primary.exif_taken_at < taken_at,
                and_(primary.exif_taken_at == taken_at, primary.id < file_id),
            )
        )
    result = await session.execute(page.limit(_FETCH_CHUNK_ROWS))
    return [tuple(row) for row in result.all()]


def _item_from_row(row: _BurstRow) -> PhotoBurstItem:
    """行 -> 组内条目；没有缩略图文件时回退主文件流（与照片墙一致）。"""
    resource_id, title, file_id, taken_at, width, height, thumb_id = row
    content_id = thumb_id if thumb_id is not None else file_id
    return PhotoBurstItem(
        id=int(resource_id),
        title=title or "",
        thumb_url=file_content_url(int(resource_id), int(content_id)),
        width=int(width) if width is not None else None,
        height=int(height) if height is not None else None,
        taken_at=str(taken_at),
    )


def _build_groups(closed: list[list[PhotoBurstItem]], limit: int) -> list[PhotoBurstGroup]:
    """闭合的分组按新→旧输出，丢弃不足 2 张的散图，最多 limit 组。"""
    groups: list[PhotoBurstGroup] = []
    for items in closed:
        if len(items) < 2:
            continue
        ordered = list(reversed(items))  # 内部按新→旧累积，输出改回升序
        groups.append(
            PhotoBurstGroup(
                burst_id=f"burst-{ordered[0].id}",
                taken_at=ordered[0].taken_at,
                count=len(ordered),
                items=ordered,
            )
        )
        if len(groups) >= limit:
            break
    return groups


async def _collect_burst_groups(
    session: AsyncSession,
    *,
    date_from: str | None,
    date_to: str | None,
    limit: int,
) -> list[PhotoBurstGroup]:
    """从新到旧扫描，相邻拍摄时间差 ≤ BURST_GAP_SECONDS 归组。

    提前结束的条件：凑满 limit 个「已闭合且 ≥2 张」的组。一组只有在读到比它
    更旧、且时间差 >2 秒的一张图时才会闭合，所以此时返回的前 limit 组一定是
    完整的，不需要继续扫描更旧的图片。
    """
    if limit < 1 or limit > MAX_GROUP_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_GROUP_LIMIT}")
    stmt, primary = _bursts_statement(date_from, date_to)
    closed: list[list[PhotoBurstItem]] = []
    current: list[PhotoBurstItem] = []
    last_dt: datetime | None = None
    cursor: tuple[str, int] | None = None
    complete_groups = 0
    while True:
        rows = await _fetch_rows(session, stmt, primary, cursor)
        if not rows:
            break
        for row in rows:
            taken_at = row[3]
            taken_dt = _parse_taken_at(taken_at) if taken_at is not None else None
            if taken_dt is None:
                # 无法解析的拍摄时间不参与分组，也不切断当前组。
                continue
            item = _item_from_row(row)
            if (
                current
                and last_dt is not None
                and abs((last_dt - taken_dt).total_seconds()) <= BURST_GAP_SECONDS
            ):
                current.append(item)
            else:
                if current:
                    closed.append(current)
                    if len(current) >= 2:
                        complete_groups += 1
                        if complete_groups >= limit:
                            return _build_groups(closed, limit)
                current = [item]
            last_dt = taken_dt
        cursor = (rows[-1][3], int(rows[-1][2]))
    if current:
        closed.append(current)
    return _build_groups(closed, limit)


@router.get("/bursts", response_model=PhotoBurstList)
async def photo_bursts(
    date_from: str | None = Query(default=None, description="起始日期（含），YYYY-MM-DD"),
    date_to: str | None = Query(default=None, description="结束日期（含），YYYY-MM-DD"),
    limit: int = Query(
        default=DEFAULT_GROUP_LIMIT,
        ge=1,
        le=MAX_GROUP_LIMIT,
        description="最多返回的连拍组数",
    ),
    date_from_camel: str | None = Query(default=None, alias="dateFrom", include_in_schema=False),
    date_to_camel: str | None = Query(default=None, alias="dateTo", include_in_schema=False),
    session: AsyncSession = Depends(get_session),
) -> PhotoBurstList:
    """返回照片库里的连拍组（拍摄时间相邻 ≤2 秒且至少 2 张），按时间倒序。

    散图（不足 2 张）不返回；`dateFrom`/`dateTo` 作为隐藏别名兼容前端 camelCase 习惯。
    """
    groups = await _collect_burst_groups(
        session,
        date_from=date_from or date_from_camel,
        date_to=date_to or date_to_camel,
        limit=limit,
    )
    return PhotoBurstList(groups=groups)
