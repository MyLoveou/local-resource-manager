"""音频组织只读查询：专辑/艺术家详情、分页与发行日时间线。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import case, exists, func, or_, select
from sqlalchemy.orm import aliased

from app.library.domain.audio import (
    AudioAlbum,
    AudioAlbumDetail,
    AudioAlbumPage,
    AudioArtist,
    AudioArtistCredit,
    AudioArtistDetail,
    AudioArtistPage,
    AudioTrack,
)
from app.library.domain.credits import roles_in_group
from app.library.infrastructure.orm import FileRow, ResourceCreditRow, ResourceRow
from app.library.infrastructure.orm_audio import (
    AudioAlbumArtistRow,
    AudioAlbumRow,
    AudioArtistRow,
    AudioTrackArtistRow,
    AudioTrackRow,
)
from app.shared.media_auth import sign_media_path

_MAX_PAGE_SIZE = 200


def _like_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _visible_album_exists(album_id_column: Any) -> Any:
    visible_track = (
        select(AudioTrackRow.resource_id)
        .join(ResourceRow, ResourceRow.id == AudioTrackRow.resource_id)
        .where(
            AudioTrackRow.album_id == album_id_column,
            ResourceRow.type == "audio",
            ResourceRow.status == "active",
            ResourceRow.private == 0,
        )
    )
    return exists(visible_track)


def _visible_artist_exists(artist_id_column: Any) -> Any:
    # 艺术家页由通用 resource_credits（music 角色组）驱动；audio_artists 只保留
    # MBID/sort_name/专辑关系等音乐增强资料。
    inner_artist = aliased(AudioArtistRow)
    credit_link = (
        select(ResourceCreditRow.resource_id)
        .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
        .join(
            inner_artist,
            inner_artist.creator_id == ResourceCreditRow.creator_id,
        )
        .where(
            inner_artist.id == artist_id_column,
            ResourceCreditRow.role.in_(roles_in_group("music")),
            ResourceRow.type == "audio",
            ResourceRow.status == "active",
            ResourceRow.private == 0,
        )
    )
    return exists(credit_link)


def _album_artist_match(album_id_column: Any, artist_id: int) -> Any:
    """专辑内任一曲目有该艺人（creator）的 music 署名；列表与详情同一口径。"""

    return exists(
        select(ResourceCreditRow.resource_id)
        .join(AudioTrackRow, AudioTrackRow.resource_id == ResourceCreditRow.resource_id)
        .join(AudioArtistRow, AudioArtistRow.creator_id == ResourceCreditRow.creator_id)
        .where(
            AudioTrackRow.album_id == album_id_column,
            AudioArtistRow.id == artist_id,
            ResourceCreditRow.role.in_(roles_in_group("music")),
        )
    )


def _artist_dto(
    row: AudioArtistRow,
    *,
    album_count: int = 0,
    track_count: int = 0,
) -> AudioArtist:
    image_url = (
        sign_media_path(f"/library/audio/artists/{row.id}/image/content")
        if row.image_path
        else None
    )
    return AudioArtist(
        id=row.id,
        name=row.name,
        sort_name=row.sort_name,
        mbid=row.mbid,
        image_path=row.image_path,
        image_url=image_url,
        album_count=album_count,
        track_count=track_count,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class AudioQueryRepositoryMixin:
    _session: Any

    async def _audio_attach_artists(self, rows: list[AudioArtistRow]) -> list[AudioArtist]:
        if not rows:
            return []
        ids = [row.id for row in rows]
        # 计数来自通用 credits：track_count 数 artist 角色，album_count 数任一
        # music 署名所在的专辑（audio_artists 关系表只是增强资料）。
        credit_rows = await self._session.execute(
            select(
                AudioArtistRow.id,
                ResourceCreditRow.role,
                ResourceCreditRow.resource_id,
                AudioTrackRow.album_id,
            )
            .join(ResourceCreditRow, ResourceCreditRow.creator_id == AudioArtistRow.creator_id)
            .join(ResourceRow, ResourceRow.id == ResourceCreditRow.resource_id)
            .outerjoin(AudioTrackRow, AudioTrackRow.resource_id == ResourceCreditRow.resource_id)
            .where(
                AudioArtistRow.id.in_(ids),
                ResourceCreditRow.role.in_(roles_in_group("music")),
                ResourceRow.type == "audio",
                ResourceRow.status == "active",
                ResourceRow.private == 0,
            )
        )
        albums_by_artist: dict[int, set[int]] = {}
        tracks_by_artist: dict[int, set[int]] = {}
        for artist_id, role, resource_id, album_id in credit_rows.all():
            if album_id is not None:
                albums_by_artist.setdefault(int(artist_id), set()).add(int(album_id))
            if role == "artist":
                tracks_by_artist.setdefault(int(artist_id), set()).add(int(resource_id))
        return [
            _artist_dto(
                row,
                album_count=len(albums_by_artist.get(int(row.id), set())),
                track_count=len(tracks_by_artist.get(int(row.id), set())),
            )
            for row in rows
        ]

    async def _audio_attach_albums(self, rows: list[AudioAlbumRow]) -> list[AudioAlbum]:
        if not rows:
            return []
        ids = [row.id for row in rows]
        artist_rows = await self._session.execute(
            select(
                AudioTrackRow.album_id,
                AudioArtistRow,
                ResourceCreditRow.credit,
            )
            .join(ResourceCreditRow, ResourceCreditRow.resource_id == AudioTrackRow.resource_id)
            .join(AudioArtistRow, AudioArtistRow.creator_id == ResourceCreditRow.creator_id)
            .join(ResourceRow, ResourceRow.id == AudioTrackRow.resource_id)
            .where(
                AudioTrackRow.album_id.in_(ids),
                ResourceCreditRow.role == "album_artist",
                ResourceRow.type == "audio",
                ResourceRow.status == "active",
                ResourceRow.private == 0,
            )
            .order_by(
                AudioTrackRow.album_id,
                ResourceCreditRow.position,
                AudioArtistRow.id,
            )
        )
        artists: dict[int, list[AudioArtistCredit]] = {}
        seen: set[tuple[int, int]] = set()
        for album_id, artist, credit in artist_rows.all():
            if (int(album_id), int(artist.id)) in seen:
                continue
            seen.add((int(album_id), int(artist.id)))
            artists.setdefault(int(album_id), []).append(
                AudioArtistCredit(
                    id=artist.id,
                    name=artist.name,
                    credit=credit or artist.name,
                )
            )

        track_rows = await self._session.execute(
            select(AudioTrackRow.album_id, AudioTrackRow.resource_id)
            .join(ResourceRow, ResourceRow.id == AudioTrackRow.resource_id)
            .where(
                AudioTrackRow.album_id.in_(ids),
                ResourceRow.type == "audio",
                ResourceRow.status == "active",
                ResourceRow.private == 0,
            )
        )
        resource_by_album: dict[int, list[int]] = {}
        track_count: dict[int, int] = {}
        for album_id, resource_id in track_rows.all():
            resource_by_album.setdefault(int(album_id), []).append(int(resource_id))
            track_count[int(album_id)] = track_count.get(int(album_id), 0) + 1

        resource_ids = [rid for values in resource_by_album.values() for rid in values]
        duration_by_resource: dict[int, float] = {}
        if resource_ids:
            file_rows = await self._session.execute(
                select(FileRow.resource_id, FileRow.duration)
                .where(
                    FileRow.resource_id.in_(resource_ids),
                    FileRow.role == "primary",
                )
                .order_by(FileRow.id)
            )
            for resource_id, duration in file_rows.all():
                if resource_id not in duration_by_resource and duration is not None:
                    duration_by_resource[int(resource_id)] = float(duration)

        result: list[AudioAlbum] = []
        for row in rows:
            rids = resource_by_album.get(row.id, [])
            total_duration = sum(duration_by_resource.get(rid, 0.0) for rid in rids)
            cover_url = (
                sign_media_path(f"/library/audio/albums/{row.id}/cover/content")
                if row.cover_path
                else None
            )
            result.append(
                AudioAlbum(
                    id=row.id,
                    title=row.title,
                    release_date=row.release_date,
                    mbid=row.mbid,
                    release_group_mbid=row.release_group_mbid,
                    cover_path=row.cover_path,
                    cover_url=cover_url,
                    source=row.source,
                    last_scraped_at=row.last_scraped_at,
                    revision=row.revision,
                    created_at=row.created_at,
                    updated_at=row.updated_at,
                    artists=artists.get(row.id, []),
                    track_count=track_count.get(row.id, 0),
                    total_duration=total_duration,
                )
            )
        return result

    async def _audio_track_rows_for_album(
        self, album_id: int
    ) -> list[tuple[AudioTrackRow, ResourceRow]]:
        disc_order = case((AudioTrackRow.disc_number.is_(None), 1), else_=0)
        track_order = case((AudioTrackRow.track_number.is_(None), 1), else_=0)
        stmt = (
            select(AudioTrackRow, ResourceRow)
            .join(ResourceRow, ResourceRow.id == AudioTrackRow.resource_id)
            .where(
                AudioTrackRow.album_id == album_id,
                ResourceRow.type == "audio",
                ResourceRow.status == "active",
                ResourceRow.private == 0,
            )
            .order_by(
                disc_order,
                AudioTrackRow.disc_number,
                track_order,
                AudioTrackRow.track_number,
                AudioTrackRow.resource_id,
            )
        )
        return [(track, resource) for track, resource in (await self._session.execute(stmt)).all()]

    async def _audio_track_dtos(
        self, rows: list[tuple[AudioTrackRow, ResourceRow]]
    ) -> list[AudioTrack]:
        if not rows:
            return []
        resource_ids = [track.resource_id for track, _resource in rows]
        artist_rows = await self._session.execute(
            select(
                ResourceCreditRow.resource_id,
                AudioArtistRow,
                ResourceCreditRow.credit,
            )
            .join(AudioArtistRow, AudioArtistRow.creator_id == ResourceCreditRow.creator_id)
            .where(
                ResourceCreditRow.resource_id.in_(resource_ids),
                ResourceCreditRow.role == "artist",
            )
            .order_by(
                ResourceCreditRow.resource_id,
                ResourceCreditRow.position,
                AudioArtistRow.id,
            )
        )
        artists: dict[int, list[AudioArtistCredit]] = {}
        for resource_id, artist, credit in artist_rows.all():
            artists.setdefault(int(resource_id), []).append(
                AudioArtistCredit(
                    id=artist.id,
                    name=artist.name,
                    credit=credit or artist.name,
                )
            )
        files = await self._session.execute(
            select(FileRow.resource_id, FileRow.duration, FileRow.format)
            .where(
                FileRow.resource_id.in_(resource_ids),
                FileRow.role == "primary",
            )
            .order_by(FileRow.id)
        )
        file_info: dict[int, tuple[float | None, str | None]] = {}
        for resource_id, duration, format_ in files.all():
            if resource_id not in file_info:
                file_info[int(resource_id)] = (
                    float(duration) if duration is not None else None,
                    format_,
                )
        result: list[AudioTrack] = []
        for track, resource in rows:
            duration, format_ = file_info.get(track.resource_id, (None, None))
            result.append(
                AudioTrack(
                    resource_id=track.resource_id,
                    album_id=track.album_id,
                    title=(track.title or "").strip() or resource.title,
                    resource_title=resource.title,
                    disc_number=track.disc_number,
                    track_number=track.track_number,
                    recording_mbid=track.recording_mbid,
                    duration=duration,
                    format=format_,
                    artists=artists.get(track.resource_id, []),
                )
            )
        return result

    async def get_audio_album(self, album_id: int) -> AudioAlbumDetail | None:
        row = (
            await self._session.execute(
                select(AudioAlbumRow).where(
                    AudioAlbumRow.id == album_id,
                    _visible_album_exists(AudioAlbumRow.id),
                )
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        summary = (await self._audio_attach_albums([row]))[0]
        track_rows = await self._audio_track_rows_for_album(album_id)
        return AudioAlbumDetail(
            **summary.model_dump(),
            tracks=await self._audio_track_dtos(track_rows),
        )

    async def list_audio_albums(
        self,
        *,
        q: str | None = None,
        artist_id: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AudioAlbumPage:
        if not 1 <= limit <= _MAX_PAGE_SIZE or offset < 0:
            raise ValueError("invalid audio album page")
        conditions: list[Any] = [_visible_album_exists(AudioAlbumRow.id)]
        if artist_id is not None:
            conditions.append(_album_artist_match(AudioAlbumRow.id, artist_id))
        text = (q or "").strip()
        if text:
            pattern = _like_pattern(text)
            conditions.append(
                or_(
                    AudioAlbumRow.title.ilike(pattern, escape="\\"),
                    exists(
                        select(ResourceCreditRow.resource_id)
                        .join(
                            AudioTrackRow,
                            AudioTrackRow.resource_id == ResourceCreditRow.resource_id,
                        )
                        .join(
                            AudioArtistRow,
                            AudioArtistRow.creator_id == ResourceCreditRow.creator_id,
                        )
                        .where(
                            AudioTrackRow.album_id == AudioAlbumRow.id,
                            ResourceCreditRow.role.in_(roles_in_group("music")),
                            AudioArtistRow.name.ilike(pattern, escape="\\"),
                        )
                    ),
                )
            )
        release_order = case((AudioAlbumRow.release_date.is_(None), 1), else_=0)
        rows = (
            await self._session.execute(
                select(AudioAlbumRow)
                .where(*conditions)
                .order_by(
                    release_order,
                    AudioAlbumRow.release_date.desc(),
                    AudioAlbumRow.id.desc(),
                )
                .limit(limit)
                .offset(offset)
            )
        ).scalars().all()
        total = int(
            (
                await self._session.execute(
                    select(func.count(AudioAlbumRow.id)).where(*conditions)
                )
            ).scalar_one()
        )
        return AudioAlbumPage(
            items=await self._audio_attach_albums(list(rows)),
            total=total,
            limit=limit,
            offset=offset,
        )

    async def list_audio_artists(
        self,
        *,
        q: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AudioArtistPage:
        if not 1 <= limit <= _MAX_PAGE_SIZE or offset < 0:
            raise ValueError("invalid audio artist page")
        conditions: list[Any] = [_visible_artist_exists(AudioArtistRow.id)]
        text = (q or "").strip()
        if text:
            conditions.append(AudioArtistRow.name.ilike(_like_pattern(text), escape="\\"))
        rows = (
            await self._session.execute(
                select(AudioArtistRow)
                .where(*conditions)
                .order_by(func.lower(AudioArtistRow.name), AudioArtistRow.id)
                .limit(limit)
                .offset(offset)
            )
        ).scalars().all()
        total = int(
            (
                await self._session.execute(
                    select(func.count(AudioArtistRow.id)).where(*conditions)
                )
            ).scalar_one()
        )
        return AudioArtistPage(
            items=await self._audio_attach_artists(list(rows)),
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_audio_artist(self, artist_id: int) -> AudioArtistDetail | None:
        row = (
            await self._session.execute(
                select(AudioArtistRow).where(
                    AudioArtistRow.id == artist_id,
                    _visible_artist_exists(AudioArtistRow.id),
                )
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        dto = (await self._audio_attach_artists([row]))[0]
        release_order = case((AudioAlbumRow.release_date.is_(None), 1), else_=0)
        album_rows = (
            await self._session.execute(
                select(AudioAlbumRow)
                .where(
                    _visible_album_exists(AudioAlbumRow.id),
                    _album_artist_match(AudioAlbumRow.id, artist_id),
                )
                .order_by(
                    release_order,
                    AudioAlbumRow.release_date.desc(),
                    AudioAlbumRow.id.desc(),
                )
            )
        ).scalars().all()
        return AudioArtistDetail(
            **dto.model_dump(),
            albums=await self._audio_attach_albums(list(album_rows)),
        )
