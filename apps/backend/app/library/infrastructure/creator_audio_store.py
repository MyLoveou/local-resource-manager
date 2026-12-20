"""音频专用的 creator / audio_artists 关联写入。

audio_artists 是音乐增强资料（MBID / sort_name / 专辑关系）；实体身份在 creators，
署名真源在 resource_credits。
"""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.library.infrastructure.creator_store import (
    AUTHOR_FIELD_SOURCES,
    SOURCE_AUDIO,
    find_creator_by_mbid,
    insert_credit,
    mark_backfill,
)
from app.library.infrastructure.orm import CreatorRow, ResourceCreditRow
from app.library.infrastructure.orm_audio import (
    AudioAlbumArtistRow,
    AudioArtistRow,
    AudioTrackArtistRow,
    AudioTrackRow,
)
from app.shared.utils.time import db_now

_MARK_ARTIST = "audio_artist_creator"


async def ensure_creator_for_audio_artist(
    session: AsyncSession, artist: AudioArtistRow
) -> CreatorRow:
    if artist.creator_id is not None:
        creator = await session.get(CreatorRow, artist.creator_id)
        if creator is not None:
            return creator
    creator = await find_creator_by_mbid(session, artist.mbid) if artist.mbid else None
    if creator is None:
        now = db_now()
        creator = CreatorRow(
            kind="person",
            name=artist.name,
            sort_name=artist.sort_name,
            mbid=(artist.mbid or "").strip().casefold() or None,
            source=SOURCE_AUDIO,
            created_at=now,
            updated_at=now,
        )
        session.add(creator)
        await session.flush()
    if artist.creator_id != creator.id:
        artist.creator_id = creator.id
        await session.flush()
    await mark_backfill(session, _MARK_ARTIST, str(artist.id))
    return creator


async def ensure_audio_artist_for_name(
    session: AsyncSession,
    name: str,
    *,
    sort_name: str | None = None,
    mbid: str | None = None,
) -> AudioArtistRow:
    """音频艺人解析：有 MBID 按 MBID；本地艺人只复用无 MBID 的同名 audio_artist。"""

    clean = (name or "").strip()
    if not clean:
        raise ValueError("artist name required")
    mbid_clean = (mbid or "").strip().casefold() or None
    if mbid_clean:
        found = (
            await session.execute(
                select(AudioArtistRow)
                .where(func.lower(AudioArtistRow.mbid) == mbid_clean)
                .order_by(AudioArtistRow.id)
                .limit(1)
            )
        ).scalars().first()
        if found is not None:
            await ensure_creator_for_audio_artist(session, found)
            return found
        creator = await find_creator_by_mbid(session, mbid_clean)
        if creator is None:
            now = db_now()
            creator = CreatorRow(
                kind="person",
                name=clean,
                sort_name=(sort_name or "").strip() or None,
                mbid=mbid_clean,
                source=SOURCE_AUDIO,
                created_at=now,
                updated_at=now,
            )
            session.add(creator)
            await session.flush()
        artist = AudioArtistRow(
            name=clean,
            sort_name=(sort_name or "").strip() or None,
            mbid=mbid_clean,
            creator_id=creator.id,
        )
        session.add(artist)
        await session.flush()
        await mark_backfill(session, _MARK_ARTIST, str(artist.id))
        return artist
    found = (
        await session.execute(
            select(AudioArtistRow)
            .where(
                AudioArtistRow.mbid.is_(None),
                func.lower(AudioArtistRow.name) == clean.casefold(),
            )
            .order_by(AudioArtistRow.id)
            .limit(1)
        )
    ).scalars().first()
    if found is not None:
        await ensure_creator_for_audio_artist(session, found)
        return found
    creator = CreatorRow(
        kind="person",
        name=clean,
        sort_name=(sort_name or "").strip() or None,
        source=SOURCE_AUDIO,
        created_at=db_now(),
        updated_at=db_now(),
    )
    session.add(creator)
    await session.flush()
    artist = AudioArtistRow(name=clean, sort_name=creator.sort_name, creator_id=creator.id)
    session.add(artist)
    await session.flush()
    await mark_backfill(session, _MARK_ARTIST, str(artist.id))
    return artist


async def ensure_audio_artist_for_creator(
    session: AsyncSession, creator: CreatorRow
) -> AudioArtistRow:
    """给统一 creator 补一条音乐增强资料（MBID/sort_name/专辑关系挂这里）。"""

    found = (
        await session.execute(
            select(AudioArtistRow)
            .where(AudioArtistRow.creator_id == creator.id)
            .order_by(AudioArtistRow.id)
            .limit(1)
        )
    ).scalars().first()
    if found is not None:
        return found
    if creator.mbid:
        by_mbid = (
            await session.execute(
                select(AudioArtistRow)
                .where(func.lower(AudioArtistRow.mbid) == creator.mbid.casefold())
                .order_by(AudioArtistRow.id)
                .limit(1)
            )
        ).scalars().first()
        if by_mbid is not None:
            if by_mbid.creator_id is None:
                by_mbid.creator_id = creator.id
                await session.flush()
            return by_mbid
    artist = AudioArtistRow(
        name=creator.name,
        sort_name=creator.sort_name,
        mbid=(creator.mbid or "").strip().casefold() or None,
        creator_id=creator.id,
    )
    session.add(artist)
    await session.flush()
    await mark_backfill(session, _MARK_ARTIST, str(artist.id))
    return artist


async def sync_audio_relation_credits(
    session: AsyncSession, resource_ids: list[int]
) -> None:
    """按 audio_track_artists / audio_album_artists 重算若干音频资源的 music credits。"""

    ids = list(dict.fromkeys(int(item) for item in resource_ids))
    if not ids:
        return
    for resource_id in ids:
        track = await session.get(AudioTrackRow, resource_id)
        if track is None:
            continue
        track_rows = (
            await session.execute(
                select(AudioTrackArtistRow, AudioArtistRow)
                .join(AudioArtistRow, AudioArtistRow.id == AudioTrackArtistRow.artist_id)
                .where(AudioTrackArtistRow.resource_id == resource_id)
                .order_by(AudioTrackArtistRow.position, AudioArtistRow.id)
            )
        ).all()
        album_rows: list[tuple[AudioAlbumArtistRow, AudioArtistRow]] = []
        if track.album_id is not None:
            album_rows = list(
                (
                    await session.execute(
                        select(AudioAlbumArtistRow, AudioArtistRow)
                        .join(
                            AudioArtistRow,
                            AudioArtistRow.id == AudioAlbumArtistRow.artist_id,
                        )
                        .where(AudioAlbumArtistRow.album_id == track.album_id)
                        .order_by(AudioAlbumArtistRow.position, AudioArtistRow.id)
                    )
                ).all()
            )
        await session.execute(
            delete(ResourceCreditRow).where(
                ResourceCreditRow.resource_id == resource_id,
                (
                    (ResourceCreditRow.source == "audio_relation")
                    | (
                        ResourceCreditRow.source.in_(AUTHOR_FIELD_SOURCES)
                        & ResourceCreditRow.role.in_(("artist", "album_artist"))
                    )
                ),
            )
        )
        for position, (link, artist) in enumerate(track_rows):
            creator = await ensure_creator_for_audio_artist(session, artist)
            await insert_credit(
                session,
                resource_id,
                creator.id,
                "artist",
                position=position,
                credit=link.credit or artist.name,
                source="audio_relation",
                replace_existing=False,
            )
        for position, (link, artist) in enumerate(album_rows):
            creator = await ensure_creator_for_audio_artist(session, artist)
            await insert_credit(
                session,
                resource_id,
                creator.id,
                "album_artist",
                position=position,
                credit=link.credit or artist.name,
                source="audio_relation",
                replace_existing=False,
            )
