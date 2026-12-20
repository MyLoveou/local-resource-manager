"""艺术家/曲目 MusicBrainz 确认写入与统一 creator credits 同步。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, func, select, update

from app.library.domain.audio import (
    AudioArtistDetail,
    AudioArtistNotFoundError,
    AudioRevisionConflictError,
    AudioTrack,
    AudioTrackNotFoundError,
)
from app.library.domain.audio_scrape import (
    AudioArtistDetailDraft,
    AudioRecordingDetailDraft,
)
from app.library.infrastructure.creator_audio_store import (
    ensure_creator_for_audio_artist,
    find_creator_by_mbid,
    sync_audio_relation_credits,
)
from app.library.infrastructure.orm import CreatorRow, ResourceRow
from app.library.infrastructure.orm_audio import (
    AudioAlbumArtistRow,
    AudioAlbumRow,
    AudioArtistRow,
    AudioTrackArtistRow,
    AudioTrackRow,
)
from app.shared.utils.time import db_now


class AudioMetadataRepositoryMixin:
    _session: Any

    async def get_audio_track(self, resource_id: int) -> AudioTrack | None:
        row = (
            await self._session.execute(
                select(AudioTrackRow, ResourceRow)
                .join(ResourceRow, ResourceRow.id == AudioTrackRow.resource_id)
                .where(
                    AudioTrackRow.resource_id == resource_id,
                    ResourceRow.type == "audio",
                    ResourceRow.status == "active",
                    ResourceRow.private == 0,
                )
            )
        ).first()
        if row is None:
            return None
        return (await self._audio_track_dtos([(row[0], row[1])]))[0]

    async def _audio_artist_resource_ids(self, artist_id: int) -> list[int]:
        track_ids = await self._session.execute(
            select(AudioTrackArtistRow.resource_id).where(
                AudioTrackArtistRow.artist_id == artist_id
            )
        )
        album_ids = await self._session.execute(
            select(AudioTrackRow.resource_id)
            .join(AudioAlbumArtistRow, AudioAlbumArtistRow.album_id == AudioTrackRow.album_id)
            .where(AudioAlbumArtistRow.artist_id == artist_id)
        )
        return list(
            {int(item) for item in track_ids.scalars().all()}
            | {int(item) for item in album_ids.scalars().all()}
        )

    async def apply_audio_artist_musicbrainz(
        self,
        artist_id: int,
        draft: AudioArtistDetailDraft,
        *,
        overwrite: bool = False,
    ) -> AudioArtistDetail:
        session = self._session
        artist = await session.get(AudioArtistRow, artist_id)
        if artist is None or await self.get_audio_artist(artist_id) is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        target = draft.mbid.casefold()
        if artist.mbid and artist.mbid.casefold() != target and not overwrite:
            raise AudioRevisionConflictError("艺术家已绑定另一个 MusicBrainz artist")
        duplicate = (
            await session.execute(
                select(AudioArtistRow.id).where(
                    func.lower(AudioArtistRow.mbid) == target,
                    AudioArtistRow.id != artist_id,
                )
            )
        ).scalars().first()
        if duplicate is not None:
            raise AudioRevisionConflictError("该 MusicBrainz artist 已绑定另一个艺术家")

        creator = (
            await session.get(CreatorRow, artist.creator_id)
            if artist.creator_id is not None
            else None
        )
        mbid_owner = await find_creator_by_mbid(session, target)
        if creator is not None:
            if mbid_owner is not None and mbid_owner.id != creator.id:
                raise AudioRevisionConflictError("该 MusicBrainz artist 已属于另一个 creator")
            if creator.mbid and creator.mbid.casefold() != target and not overwrite:
                raise AudioRevisionConflictError("creator 已绑定另一个 MusicBrainz artist")
        elif mbid_owner is not None:
            creator = mbid_owner
            artist.creator_id = creator.id

        now = db_now()
        old_name = artist.name
        artist.mbid = target
        if overwrite or not artist.name.strip():
            artist.name = draft.name
        if overwrite:
            artist.sort_name = draft.sort_name
        elif not (artist.sort_name or "").strip() and draft.sort_name:
            artist.sort_name = draft.sort_name
        artist.updated_at = now

        if creator is None:
            creator = await ensure_creator_for_audio_artist(session, artist)
        else:
            creator.mbid = target
            if overwrite or not creator.name.strip():
                creator.name = draft.name
            if overwrite:
                creator.sort_name = draft.sort_name
            elif not (creator.sort_name or "").strip() and draft.sort_name:
                creator.sort_name = draft.sort_name
            creator.updated_at = now
        await session.flush()

        if artist.name != old_name:
            # 显式 overwrite 的改名同步到增强关系；默认只补 mbid，不触碰显示名。
            await session.execute(
                update(AudioAlbumArtistRow)
                .where(AudioAlbumArtistRow.artist_id == artist_id)
                .values(credit=artist.name)
            )
            await session.execute(
                update(AudioTrackArtistRow)
                .where(AudioTrackArtistRow.artist_id == artist_id)
                .values(credit=artist.name)
            )
            await session.flush()

        resource_ids = await self._audio_artist_resource_ids(artist_id)
        await sync_audio_relation_credits(session, resource_ids)
        await session.commit()
        detail = await self.get_audio_artist(artist_id)
        if detail is None:
            raise AudioArtistNotFoundError("音频艺术家不存在")
        return detail

    async def apply_audio_track_musicbrainz(
        self,
        resource_id: int,
        draft: AudioRecordingDetailDraft,
        *,
        overwrite: bool = False,
    ) -> AudioTrack:
        session = self._session
        track = await session.get(AudioTrackRow, resource_id)
        if track is None or await self.get_audio_track(resource_id) is None:
            raise AudioTrackNotFoundError("音频曲目不存在")
        target = draft.mbid.casefold()
        if (
            track.recording_mbid
            and track.recording_mbid.casefold() != target
            and not overwrite
        ):
            raise AudioRevisionConflictError("曲目已绑定另一个 MusicBrainz recording")

        now = db_now()
        track.recording_mbid = target
        if draft.title and (overwrite or not (track.title or "").strip()):
            track.title = draft.title
        if draft.disc_number is not None and (
            overwrite or track.disc_number is None
        ):
            track.disc_number = draft.disc_number
        if draft.track_number is not None and (
            overwrite or track.track_number is None
        ):
            track.track_number = draft.track_number
        track.updated_at = now

        if draft.artists:
            existing_artists = await self._audio_track_artist_ids(resource_id)
            if overwrite or not existing_artists:
                if overwrite and existing_artists:
                    await session.execute(
                        delete(AudioTrackArtistRow).where(
                            AudioTrackArtistRow.resource_id == resource_id
                        )
                    )
                    await session.flush()
                await self._audio_link_track_artists(resource_id, draft.artists, now)

        if track.album_id is not None:
            album = await session.get(AudioAlbumRow, track.album_id)
            if album is not None:
                album.revision += 1
                album.updated_at = now
        await sync_audio_relation_credits(session, [resource_id])
        await session.commit()
        detail = await self.get_audio_track(resource_id)
        if detail is None:
            raise AudioTrackNotFoundError("音频曲目不存在")
        return detail
