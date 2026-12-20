"""音频组织导入写入：从本地文件标签建/关联艺术家、专辑与曲目。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select

from app.library.application.audio_tags import AudioTags
from app.library.domain.audio import AudioTrackNotFoundError
from app.library.infrastructure.orm import ResourceRow
from app.library.infrastructure.orm_audio import (
    AudioAlbumArtistRow,
    AudioAlbumRow,
    AudioArtistRow,
    AudioTrackArtistRow,
    AudioTrackRow,
)
from app.shared.utils.time import db_now


class AudioImportRepositoryMixin:
    _session: Any

    async def _audio_local_artist(self, name: str, now: str) -> AudioArtistRow:
        name = name.strip()
        stmt = (
            select(AudioArtistRow)
            .where(
                AudioArtistRow.mbid.is_(None),
                func.lower(AudioArtistRow.name) == name.casefold(),
            )
            .order_by(AudioArtistRow.id)
        )
        found = (await self._session.execute(stmt)).scalars().first()
        if found is not None:
            return found
        row = AudioArtistRow(
            name=name,
            sort_name=None,
            mbid=None,
            created_at=now,
            updated_at=now,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def _audio_album_artist_ids(self, album_id: int) -> list[int]:
        rows = await self._session.execute(
            select(AudioAlbumArtistRow.artist_id)
            .where(AudioAlbumArtistRow.album_id == album_id)
            .order_by(AudioAlbumArtistRow.position, AudioAlbumArtistRow.artist_id)
        )
        return [int(artist_id) for artist_id in rows.scalars().all()]

    async def _audio_local_album(
        self,
        title: str,
        album_artist: AudioArtistRow | None,
        release_date: str | None,
        now: str,
    ) -> AudioAlbumRow:
        """仅在同名且同本地专辑艺术家时复用；MBID 专辑或其它艺人永不按名并。"""

        stmt = (
            select(AudioAlbumRow)
            .where(
                AudioAlbumRow.mbid.is_(None),
                AudioAlbumRow.source == "local",
                func.lower(AudioAlbumRow.title) == title.casefold(),
            )
            .order_by(AudioAlbumRow.id)
        )
        candidates = (await self._session.execute(stmt)).scalars().all()
        candidate: AudioAlbumRow | None = None
        for item in candidates:
            if item.title.strip().casefold() != title.casefold():
                continue
            linked = await self._audio_album_artist_ids(item.id)
            if album_artist is None:
                if not linked:
                    candidate = item
                    break
            elif linked == [album_artist.id]:
                candidate = item
                break
        if candidate is not None:
            if candidate.release_date is None and release_date is not None:
                candidate.release_date = release_date
            candidate.updated_at = now
            candidate.revision += 1
            await self._session.flush()
            return candidate

        album = AudioAlbumRow(
            title=title,
            release_date=release_date,
            mbid=None,
            release_group_mbid=None,
            cover_path=None,
            source="local",
            last_scraped_at=None,
            revision=1,
            created_at=now,
            updated_at=now,
        )
        self._session.add(album)
        await self._session.flush()
        if album_artist is not None:
            self._session.add(
                AudioAlbumArtistRow(
                    album_id=album.id,
                    artist_id=album_artist.id,
                    position=0,
                    credit=album_artist.name,
                )
            )
            await self._session.flush()
        return album

    async def _audio_track_artist_ids(self, resource_id: int) -> list[int]:
        rows = await self._session.execute(
            select(AudioTrackArtistRow.artist_id).where(
                AudioTrackArtistRow.resource_id == resource_id
            )
        )
        return [int(artist_id) for artist_id in rows.scalars().all()]

    async def ingest_local_audio(
        self,
        resource_id: int,
        tags: AudioTags,
        *,
        fallback_title: str | None = None,
    ) -> int | None:
        """在调用方已有的短写事务内绑定本地专辑/艺术家/曲目；不联网、不提交。"""

        session = self._session
        resource = await session.get(ResourceRow, resource_id)
        if (
            resource is None
            or resource.type != "audio"
            or resource.status != "active"
            or bool(resource.private)
        ):
            raise AudioTrackNotFoundError("音频资源不存在")
        now = db_now()
        album_credit = tags.album_artist or tags.artist
        track_credit = tags.artist or tags.album_artist
        album_artist: AudioArtistRow | None = None
        track_artist: AudioArtistRow | None = None
        if album_credit:
            album_artist = await self._audio_local_artist(album_credit, now)
        if track_credit:
            if (
                album_artist is not None
                and track_credit.casefold() == album_artist.name.casefold()
            ):
                track_artist = album_artist
            else:
                track_artist = await self._audio_local_artist(track_credit, now)

        album: AudioAlbumRow | None = None
        if tags.album:
            album = await self._audio_local_album(
                tags.album, album_artist, tags.date, now
            )

        title = tags.title or (fallback_title or resource.title or "").strip() or None
        track = await session.get(AudioTrackRow, resource_id)
        if track is None:
            track = AudioTrackRow(
                resource_id=resource_id,
                album_id=album.id if album is not None else None,
                title=title,
                disc_number=tags.disc_number,
                track_number=tags.track_number,
                recording_mbid=None,
                created_at=now,
                updated_at=now,
            )
            session.add(track)
        else:
            track.album_id = album.id if album is not None else None
            track.title = title
            track.disc_number = tags.disc_number
            track.track_number = tags.track_number
            track.updated_at = now
        await session.flush()
        if track_artist is not None and not await self._audio_track_artist_ids(resource_id):
            session.add(
                AudioTrackArtistRow(
                    resource_id=resource_id,
                    artist_id=track_artist.id,
                    position=0,
                    credit=track_artist.name,
                )
            )
            await session.flush()
        return album.id if album is not None else None
