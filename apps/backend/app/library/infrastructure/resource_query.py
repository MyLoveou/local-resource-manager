"""Query expressions shared by resource counts, listing and photo views."""

from sqlalchemy import and_, exists, func, or_, select, text
from sqlalchemy.sql import column, table

from app.library.domain.media_filters import MediaFilters
from app.library.domain.media_types import FILE_ROLE_PAGE, FILE_ROLE_PRIMARY
from app.library.domain.models import ResourceStatus, ResourceType
from app.library.domain.type_profile import PHOTO_VIEW_TYPES
from app.library.infrastructure.orm import (
    CategoryRow, CollectionItemRow, EpisodeRow, FileRow, ResourceCategoryRow,
    ResourceCharacterRow, ResourcePersonRow, ResourceRow, ResourceTagRow, SeasonRow, TagRow,
)

from app.library.infrastructure.privacy_gate import is_unlocked

PHOTO_VIEW_TYPE_VALUES = tuple(type_.value for type_ in PHOTO_VIEW_TYPES)


_CATEGORY_PRIVACY_SQL = text("""
    NOT EXISTS (
      WITH RECURSIVE category_ancestors(id, parent_id, private) AS (
        SELECT c.id, c.parent_id, c.private
        FROM resource_categories rc
        JOIN categories c ON c.id = rc.category_id
        WHERE rc.resource_id = resources.id
        UNION ALL
        SELECT p.id, p.parent_id, p.private
        FROM categories p
        JOIN category_ancestors a ON p.id = a.parent_id
      )
      SELECT 1 FROM category_ancestors WHERE private = 1
    )
""")


def apply_privacy(stmt):
    """锁定态排除隐私资源；解锁态原样返回，让隐藏内容回到原库。

    资源自身 private 或所属分类（含祖先分类）private 时均视为隐私。
    """
    if is_unlocked():
        return stmt
    return stmt.where(ResourceRow.private == 0, _CATEGORY_PRIVACY_SQL)

# FTS5 external-content index over resources (migration 0050). The trigram
# tokenizer indexes 3-char sliding windows, so only queries with >=3 chars can
# use MATCH; shorter ones keep the LIKE fallback.
FTS_MIN_Q = 3
_RESOURCE_FTS = table("resource_fts", column("rowid"))


def _fts_phrase(q: str) -> str:
    """FTS5 phrase literal: quote the whole query, doubling embedded quotes.

    Quoting makes spaces and FTS operators/punctuation match literally instead
    of being parsed as query syntax.
    """
    return '"' + q.replace('"', '""') + '"'


def _file_agg(expr):
    return select(expr).where(FileRow.resource_id == ResourceRow.id).correlate(ResourceRow).scalar_subquery()

def resource_sort_expr(sort: str):
    area = func.max(FileRow.width * FileRow.height)
    mapping = {
        "createdAt": ResourceRow.created_at,
        "updatedAt": ResourceRow.updated_at,
        "title": ResourceRow.title,
        "rating": ResourceRow.rating,
        "size": _file_agg(func.sum(FileRow.size)),
        "width": _file_agg(func.max(FileRow.width)),
        "height": _file_agg(func.max(FileRow.height)),
        "duration": _file_agg(func.max(FileRow.duration)),
        "bitrate": _file_agg(func.max(FileRow.bitrate)),
        "takenAt": _file_agg(func.max(FileRow.exif_taken_at)),
        "pixelArea": select(area)
        .where(
            FileRow.resource_id == ResourceRow.id,
            FileRow.width.is_not(None),
            FileRow.height.is_not(None),
        )
        .correlate(ResourceRow)
        .scalar_subquery(),
        "resolution": select(area)
        .where(
            FileRow.resource_id == ResourceRow.id,
            FileRow.width.is_not(None),
            FileRow.height.is_not(None),
        )
        .correlate(ResourceRow)
        .scalar_subquery(),
        "pageCount": select(func.count())
        .where(FileRow.resource_id == ResourceRow.id, FileRow.role == FILE_ROLE_PAGE)
        .correlate(ResourceRow)
        .scalar_subquery(),
        "episodeCount": (
            select(func.count())
            .select_from(EpisodeRow)
            .join(SeasonRow, EpisodeRow.season_id == SeasonRow.id)
            .where(SeasonRow.resource_id == ResourceRow.id)
            .correlate(ResourceRow)
            .scalar_subquery()
        ),
    }
    return mapping.get(sort, ResourceRow.created_at)

def _search_hit_ids(q: str):
    """一次文本搜索命中的资源 id 集合（文本/分类/标签/文件名 四路并集）。

    用集合式 ``IN (SELECT ... UNION ALL SELECT ...)`` 代替 ``or_(text_hit,
    cat_hit, tag_hit, file_hit)`` 的相关子查询：SQLite 对每个分支只求值一次，
    再用结果去探测 ``resources``（rowid / 主键），不再为每个候选行重复跑
    FTS MATCH、标签/分类 JOIN 和文件 LIKE。外层 ``id IN (...)`` 对重复 id
    天然幂等，所以并集用 ``UNION ALL`` 省掉去重排序。

    各路条件与改造前的 EXISTS 版本逐条一致：
    - 文本：``len(q.strip()) >= 3`` 走 FTS（trigram）短语；否则回退 LIKE；
    - 分类/标签：``lower(name) LIKE pattern``；
    - 文件：``lower(path)`` / ``lower(coalesce(format, ''))`` LIKE，
      纯数字且命中清晰度档位时再加宽/高相等。
    """
    from app.library.application.list_query import CLARITY_PX, like_pattern

    pattern = like_pattern(q)
    file_conds = [
        func.lower(FileRow.path).like(pattern, escape="\\"),
        func.lower(func.coalesce(FileRow.format, "")).like(pattern, escape="\\"),
    ]
    if q.isdigit() and int(q) in CLARITY_PX:
        file_conds.append(or_(FileRow.width == int(q), FileRow.height == int(q)))
    file_ids = select(FileRow.resource_id).where(or_(*file_conds))
    tag_ids_stmt = (
        select(ResourceTagRow.resource_id)
        .join(TagRow, TagRow.id == ResourceTagRow.tag_id)
        .where(func.lower(TagRow.name).like(pattern, escape="\\"))
    )
    cat_ids_stmt = (
        select(ResourceCategoryRow.resource_id)
        .join(CategoryRow, CategoryRow.id == ResourceCategoryRow.category_id)
        .where(func.lower(CategoryRow.name).like(pattern, escape="\\"))
    )
    if len(q.strip()) >= FTS_MIN_Q:
        text_ids = select(_RESOURCE_FTS.c.rowid).where(
            text("resource_fts MATCH :resource_fts_q").bindparams(
                resource_fts_q=_fts_phrase(q.strip())
            )
        )
    else:
        text_ids = select(ResourceRow.id).where(
            or_(
                func.lower(ResourceRow.title).like(pattern, escape="\\"),
                func.lower(func.coalesce(ResourceRow.author, "")).like(pattern, escape="\\"),
                func.lower(func.coalesce(ResourceRow.description, "")).like(pattern, escape="\\"),
                func.lower(func.coalesce(ResourceRow.synopsis, "")).like(pattern, escape="\\"),
            )
        )
    return text_ids.union_all(cat_ids_stmt, tag_ids_stmt, file_ids)


def _search_filter(stmt, q: str | None, tag_ids: list[int] | None):
    if q:
        stmt = stmt.where(ResourceRow.id.in_(_search_hit_ids(q)))
    for tag_id in tag_ids or []:
        stmt = stmt.where(
            exists(
                select(ResourceTagRow.resource_id).where(
                    ResourceTagRow.resource_id == ResourceRow.id,
                    ResourceTagRow.tag_id == tag_id,
                )
            )
        )
    return stmt

def resource_keyset_clause(sort_expr, order: str, after_key: str | int | float, after_id: int):
    from app.library.application.list_query import NULL_CURSOR

    is_desc = order == "desc"
    id_cmp = ResourceRow.id < after_id if is_desc else ResourceRow.id > after_id
    if after_key == NULL_CURSOR:
        return and_(sort_expr.is_(None), id_cmp)
    value_cmp = sort_expr < after_key if is_desc else sort_expr > after_key
    same = and_(sort_expr == after_key, id_cmp)
    if is_desc:
        return or_(and_(sort_expr.is_not(None), or_(value_cmp, same)), sort_expr.is_(None))
    return or_(and_(sort_expr.is_not(None), or_(value_cmp, same)), sort_expr.is_(None))


def mixed_page_stmt(
    union,
    limit: int,
    offset: int,
    after_ts: str | None,
    after_kind: str | None,
    after_id: int | None,
):
    """混排页查询：游标齐全走 keyset，否则 offset。

    排序必须与游标比较同序：``ts DESC, rid DESC, kind DESC``。资源 id 与
    合集 id 各自自增，同秒同 id 时只能靠 ``kind`` 定序，否则相邻页会漏行或重行。
    """
    stmt = (
        select(union.c.kind, union.c.rid, union.c.ts)
        .order_by(union.c.ts.desc(), union.c.rid.desc(), union.c.kind.desc())
        .limit(limit + 1)
    )
    if after_ts is not None and after_kind is not None and after_id is not None:
        return stmt.where(
            or_(
                union.c.ts < after_ts,
                and_(union.c.ts == after_ts, union.c.rid < after_id),
                and_(
                    union.c.ts == after_ts,
                    union.c.rid == after_id,
                    union.c.kind < after_kind,
                ),
            )
        )
    return stmt.offset(offset)


def has_taken_date(date_value: str | None):
    conditions = [
        FileRow.resource_id == ResourceRow.id,
        FileRow.role == FILE_ROLE_PRIMARY,
    ]
    if date_value is None:
        conditions.append(FileRow.exif_taken_at.is_not(None))
    else:
        conditions.append(func.substr(FileRow.exif_taken_at, 1, 10) == date_value)
    return exists(select(FileRow.id).where(*conditions))

def _timeline_visible_clause(visible: bool):
    has_taken = has_taken_date(None)
    if visible:
        return or_(
            ResourceRow.timeline_visible == 1,
            and_(ResourceRow.timeline_visible.is_(None), has_taken),
        )
    return or_(
        ResourceRow.timeline_visible == 0,
        and_(ResourceRow.timeline_visible.is_(None), ~has_taken),
    )

def _map_visible_clause(visible: bool):
    if visible:
        return ResourceRow.map_visible.is_not(0)
    return ResourceRow.map_visible == 0

def _map_only_clause():
    return exists(
        select(FileRow.id).where(
            FileRow.resource_id == ResourceRow.id,
            FileRow.role == FILE_ROLE_PRIMARY,
            FileRow.exif_lat.is_not(None),
            FileRow.exif_lng.is_not(None),
        )
    )

def _map_viewport_clause(
    min_lat: float, max_lat: float, min_lng: float, max_lng: float
):
    """primary 文件坐标落在视口内（含边界）；NULL 坐标不匹配。"""
    return exists(
        select(FileRow.id).where(
            FileRow.resource_id == ResourceRow.id,
            FileRow.role == FILE_ROLE_PRIMARY,
            FileRow.exif_lat.is_not(None),
            FileRow.exif_lng.is_not(None),
            FileRow.exif_lat >= min_lat,
            FileRow.exif_lat <= max_lat,
            FileRow.exif_lng >= min_lng,
            FileRow.exif_lng <= max_lng,
        )
    )

def filter_resources(
    stmt,
    type_: ResourceType | None,
    status: ResourceStatus | None,
    q: str | None = None,
    tag_ids: list[int] | None = None,
    category_id: int | None = None,
    exclude_collected: bool = False,
    taken_date: str | None = None,
    untimed: bool = False,
    timeline_visible: bool | None = None,
    timeline_media: bool = False,
    category_ids: list[int] | None = None,
    uncategorized: bool = False,
    exclude_category_ids: list[int] | None = None,
    map_visible: bool | None = None,
    map_only: bool = False,
    min_lat: float | None = None,
    max_lat: float | None = None,
    min_lng: float | None = None,
    max_lng: float | None = None,
    character_ids: list[int] | None = None,
    person_ids: list[int] | None = None,
    private: bool = False,
    media: MediaFilters | None = None,
):
    if private:
        stmt = stmt.where(ResourceRow.private == 1)
    else:
        stmt = apply_privacy(stmt)
    if type_ is not None:
        stmt = stmt.where(ResourceRow.type == type_.value)
    if timeline_media:
        stmt = stmt.where(ResourceRow.type.in_(PHOTO_VIEW_TYPE_VALUES))
    if status is not None:
        stmt = stmt.where(ResourceRow.status == status.value)
    if category_id is not None:
        stmt = stmt.where(
            ResourceRow.id.in_(
                select(ResourceCategoryRow.resource_id).where(
                    ResourceCategoryRow.category_id == category_id
                )
            )
        )
    if category_ids:
        stmt = stmt.where(
            ResourceRow.id.in_(
                select(ResourceCategoryRow.resource_id).where(
                    ResourceCategoryRow.category_id.in_(category_ids)
                )
            )
        )
    if exclude_category_ids:
        stmt = stmt.where(
            ResourceRow.id.not_in(
                select(ResourceCategoryRow.resource_id).where(
                    ResourceCategoryRow.category_id.in_(exclude_category_ids)
                )
            )
        )
    if uncategorized:
        stmt = stmt.where(
            ~exists(
                select(ResourceCategoryRow.resource_id).where(
                    ResourceCategoryRow.resource_id == ResourceRow.id
                )
            )
        )
    if exclude_collected:
        stmt = stmt.where(
            ResourceRow.id.not_in(select(CollectionItemRow.resource_id))
        )
    if taken_date is not None:
        stmt = stmt.where(has_taken_date(taken_date))
    if untimed:
        stmt = stmt.where(~has_taken_date(None))
    if timeline_visible is not None:
        stmt = stmt.where(_timeline_visible_clause(timeline_visible))
    if map_visible is not None:
        stmt = stmt.where(_map_visible_clause(map_visible))
    if map_only:
        stmt = stmt.where(_map_only_clause())
    if (
        min_lat is not None
        and max_lat is not None
        and min_lng is not None
        and max_lng is not None
    ):
        stmt = stmt.where(_map_viewport_clause(min_lat, max_lat, min_lng, max_lng))
    if character_ids:
        stmt = stmt.where(
            exists(
                select(ResourceCharacterRow.resource_id).where(
                    ResourceCharacterRow.resource_id == ResourceRow.id,
                    ResourceCharacterRow.character_id.in_(character_ids),
                )
            )
        )
    if person_ids:
        stmt = stmt.where(
            exists(
                select(ResourcePersonRow.resource_id).where(
                    ResourcePersonRow.resource_id == ResourceRow.id,
                    ResourcePersonRow.person_id.in_(person_ids),
                )
            )
        )
    if media is not None and media.active:
        stmt = stmt.where(_media_filter_clause(media))
    return _search_filter(stmt, q, tag_ids)


def _media_filter_clause(media: MediaFilters):
    """主文件必须同时满足全部媒资条件（多个字段属于同一条文件记录）。"""
    conditions = [FileRow.role == FILE_ROLE_PRIMARY]
    if media.codec:
        conditions.append(func.lower(FileRow.codec) == media.codec.strip().lower())
    if media.audio_codec:
        conditions.append(func.lower(FileRow.audio_codec) == media.audio_codec.strip().lower())
    if media.audio_language:
        conditions.append(
            func.lower(FileRow.audio_language) == media.audio_language.strip().lower()
        )
    if media.min_width is not None:
        conditions.append(FileRow.width >= media.min_width)
    if media.max_width is not None:
        conditions.append(FileRow.width <= media.max_width)
    if media.min_height is not None:
        conditions.append(FileRow.height >= media.min_height)
    if media.max_height is not None:
        conditions.append(FileRow.height <= media.max_height)
    if media.min_duration is not None:
        conditions.append(FileRow.duration >= media.min_duration)
    if media.max_duration is not None:
        conditions.append(FileRow.duration <= media.max_duration)
    if media.min_bitrate is not None:
        conditions.append(FileRow.bitrate >= media.min_bitrate)
    if media.max_bitrate is not None:
        conditions.append(FileRow.bitrate <= media.max_bitrate)
    if media.min_fps is not None:
        conditions.append(FileRow.fps >= media.min_fps)
    if media.max_fps is not None:
        conditions.append(FileRow.fps <= media.max_fps)
    return exists(
        select(FileRow.id).where(
            FileRow.resource_id == ResourceRow.id,
            *conditions,
        )
    )
