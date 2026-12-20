"""Resource sort keys: direct columns and pre-aggregated file/episode keys."""
from __future__ import annotations

from sqlalchemy import and_, case, func, select

from app.library.domain.media_types import FILE_ROLE_PAGE
from app.library.infrastructure.orm import EpisodeRow, FileRow, ResourceRow, SeasonRow

_DIRECT_SORTS = {
    "createdAt": ResourceRow.created_at,
    "updatedAt": ResourceRow.updated_at,
    "title": ResourceRow.title,
    "rating": ResourceRow.rating,
}


def _pixel_area():
    return func.max(
        case(
            (
                and_(FileRow.width.is_not(None), FileRow.height.is_not(None)),
                FileRow.width * FileRow.height,
            )
        )
    )


# sort -> (aggregate label, aggregate expression factory, coalesce missing group to 0)
_FILE_AGGREGATES = {
    "size": ("total_size", lambda: func.sum(FileRow.size), False),
    "width": ("max_width", lambda: func.max(FileRow.width), False),
    "height": ("max_height", lambda: func.max(FileRow.height), False),
    "duration": ("max_duration", lambda: func.max(FileRow.duration), False),
    "bitrate": ("max_bitrate", lambda: func.max(FileRow.bitrate), False),
    "takenAt": ("max_taken_at", lambda: func.max(FileRow.exif_taken_at), False),
    "pixelArea": ("max_pixel_area", _pixel_area, False),
    "resolution": ("max_resolution", _pixel_area, False),
    "pageCount": (
        "page_count",
        lambda: func.count(case((FileRow.role == FILE_ROLE_PAGE, 1))),
        True,
    ),
}


def preaggregated_sort(
    sort: str,
    *,
    type_value: str | None = None,
    status_value: str | None = None,
    private_only: bool = False,
):
    """Return ``(subquery, sort_expr)`` grouped once by resource, or ``None``.

    The caller LEFT JOINs the subquery on ``resource_id``. ``size`` keeps NULL
    for no/unknown file sizes; count keys coalesce to 0 like the scalar
    ``count(*)`` subqueries they replace, while file-backed MAX/SUM stay NULL.
    Type/status/private equality filters are repeated inside the aggregate so
    a small type subset (video/comic/...) does not aggregate every file row.
    """
    pushed = type_value is not None or status_value is not None or private_only

    def _apply_pushed(stmt, resource_id_column):
        if not pushed:
            return stmt
        stmt = stmt.join(ResourceRow, ResourceRow.id == resource_id_column)
        if type_value is not None:
            stmt = stmt.where(ResourceRow.type == type_value)
        if status_value is not None:
            stmt = stmt.where(ResourceRow.status == status_value)
        if private_only:
            stmt = stmt.where(ResourceRow.private == 1)
        return stmt

    spec = _FILE_AGGREGATES.get(sort)
    if spec is not None:
        label, aggregate, zero_default = spec
        totals_stmt = _apply_pushed(
            select(
                FileRow.resource_id.label("resource_id"),
                aggregate().label(label),
            ),
            FileRow.resource_id,
        )
        totals = (
            totals_stmt
            .group_by(FileRow.resource_id)
            .subquery(f"file_{label}_totals")
        )
        expr = totals.c[label]
        if zero_default:
            expr = func.coalesce(expr, 0)
        return totals, expr
    if sort == "episodeCount":
        totals_stmt = _apply_pushed(
            select(
                SeasonRow.resource_id.label("resource_id"),
                func.count().label("episode_count"),
            )
            .select_from(EpisodeRow)
            .join(SeasonRow, EpisodeRow.season_id == SeasonRow.id),
            SeasonRow.resource_id,
        )
        totals = (
            totals_stmt
            .group_by(SeasonRow.resource_id)
            .subquery("episode_counts")
        )
        return totals, func.coalesce(totals.c.episode_count, 0)
    return None


def resource_sort_expr(sort: str):
    """Single-expression form (scalar subqueries for derived keys), kept for callers."""
    spec = _FILE_AGGREGATES.get(sort)
    if spec is not None:
        _, aggregate, zero_default = spec
        expr = (
            select(aggregate())
            .where(FileRow.resource_id == ResourceRow.id)
            .correlate(ResourceRow)
            .scalar_subquery()
        )
        return func.coalesce(expr, 0) if zero_default else expr
    if sort == "episodeCount":
        return (
            select(func.count())
            .select_from(EpisodeRow)
            .join(SeasonRow, EpisodeRow.season_id == SeasonRow.id)
            .where(SeasonRow.resource_id == ResourceRow.id)
            .correlate(ResourceRow)
            .scalar_subquery()
        )
    return _DIRECT_SORTS.get(sort, ResourceRow.created_at)
