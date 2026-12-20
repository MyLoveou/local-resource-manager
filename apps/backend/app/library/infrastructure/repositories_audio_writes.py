"""音频组织写操作：手工归属/曲序，以及 MusicBrainz 确认后的原子写入。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, func, select

from app.library.domain.audio import (
    AudioAlbumDetail,
    AudioAlbumNotFoundError,
    AudioRevisionConflictError,
    AudioTrackNotFoundError,
    AudioTrackPatch,
    AudioTrackPatchResult,
)
from app.library.domain.audio_scrape import (
    AudioArtistDraft,
    AudioReleaseDraft,
    AudioTrackDraft,
    LocalAudioTrackKey,
    match_audio_tracks,
)
from app.library.infrastructure.creator_audio_store import (
    ensure_creator_for_audio_artist,
    sync_audio_relation_credits,
)
from app.library.infrastructure.orm import ResourceRow
from app.library.infrastructure.orm_audio import (
    AudioAlbumArtistRow,
    AudioAlbumRow,
    AudioArtistRow,
    AudioTrackArtistRow,
    AudioTrackRow,
)
from app.shared.utils.time import db_now


class AudioWriteRepositoryMixin:
    _session: Any

    async def patch_audio_track(
        self, resource_id: int, body: AudioTrackPatch
    ) -> AudioTrackPatchResult:
        session = self._session
        resource = await session.get(ResourceRow, resource_id)
        if (
            resource is None
            or resource.type != "audio"
            or resource.status != "active"
            or bool(resource.private)
        ):
            raise AudioTrackNotFoundError("音频曲目不存在")
        track = await session.get(AudioTrackRow, resource_id)
        if track is None:
            now = db_now()
            track = AudioTrackRow(
                resource_id=resource_id,
                album_id=None,
                title=resource.title,
                disc_number=None,
                track_number=None,
                recording_mbid=None,
                created_at=now,
                updated_at=now,
            )
            session.add(track)
            await session.flush()

        fields = body.model_fields_set
        now = db_now()
        touched_album_ids: set[int] = set()
        old_album_id = track.album_id
        if "album_id" in fields:
            target_id = body.album_id
            if target_id is not None:
                target = await session.get(AudioAlbumRow, target_id)
                if target is None:
                    raise AudioAlbumNotFoundError("目标音频专辑不存在")
            if target_id != old_album_id:
                if old_album_id is not None:
                    touched_album_ids.add(old_album_id)
                if target_id is not None:
                    touched_album_ids.add(target_id)
                track.album_id = target_id
                if target_id is None:
                    # 脱离专辑时默认清掉旧曲序；显式同请求给出的值仍生效。
                    if "disc_number" not in fields:
                        track.disc_number = None
                    if "track_number" not in fields:
                        track.track_number = None
            elif target_id is not None:
                touched_album_ids.add(target_id)
        elif track.album_id is not None:
            touched_album_ids.add(track.album_id)
        if "disc_number" in fields:
            track.disc_number = body.disc_number
        if "track_number" in fields:
            track.track_number = body.track_number
        track.updated_at = now
        for album_id in touched_album_ids:
            album_row = await session.get(AudioAlbumRow, album_id)
            if album_row is not None:
                album_row.revision += 1
                album_row.updated_at = now
        await sync_audio_relation_credits(session, [resource_id])
        await session.commit()
        return AudioTrackPatchResult(
            resource_id=resource_id,
            album_id=track.album_id,
            disc_number=track.disc_number,
            track_number=track.track_number,
        )

    async def _audio_draft_artist(
        self,
        draft: AudioArtistDraft,
        now: str,
    ) -> AudioArtistRow:
        if draft.mbid:
            found = (
                await self._session.execute(
                    select(AudioArtistRow).where(
                        func.lower(AudioArtistRow.mbid) == draft.mbid.casefold()
                    )
                )
            ).scalars().first()
            if found is not None:
                await ensure_creator_for_audio_artist(self._session, found)
                return found
        row = AudioArtistRow(
            name=draft.name.strip(),
            sort_name=(draft.sort_name or "").strip() or None,
            mbid=draft.mbid.casefold() if draft.mbid else None,
            created_at=now,
            updated_at=now,
        )
        self._session.add(row)
        await self._session.flush()
        await ensure_creator_for_audio_artist(self._session, row)
        return row

    async def _audio_link_album_artists(
        self,
        album_id: int,
        drafts: tuple[AudioArtistDraft, ...],
        now: str,
    ) -> None:
        seen: set[int] = set()
        position = 0
        for draft in drafts:
            row = await self._audio_draft_artist(draft, now)
            if row.id in seen:
                continue
            seen.add(row.id)
            self._session.add(
                AudioAlbumArtistRow(
                    album_id=album_id,
                    artist_id=row.id,
                    position=position,
                    credit=draft.credit or draft.name,
                )
            )
            position += 1
        await self._session.flush()

    async def _audio_link_track_artists(
        self,
        resource_id: int,
        drafts: tuple[AudioArtistDraft, ...],
        now: str,
    ) -> None:
        seen: set[int] = set()
        position = 0
        for draft in drafts:
            row = await self._audio_draft_artist(draft, now)
            if row.id in seen:
                continue
            seen.add(row.id)
            self._session.add(
                AudioTrackArtistRow(
                    resource_id=resource_id,
                    artist_id=row.id,
                    position=position,
                    credit=draft.credit or draft.name,
                )
            )
            position += 1
        await self._session.flush()

    async def apply_audio_musicbrainz(
        self,
        album_id: int,
        release: AudioReleaseDraft,
        *,
        expected_revision: int,
        overwrite: bool = False,
    ) -> AudioAlbumDetail:
        """确认后写库。默认只补缺；overwrite 才会替换已有艺人和曲目号/标题。"""

        session = self._session
        album = await session.get(AudioAlbumRow, album_id)
        if album is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        if album.revision != expected_revision:
            raise AudioRevisionConflictError("专辑在预览后已变化，请重新预览")
        if (
            album.mbid
            and album.mbid.casefold() != release.mbid.casefold()
            and not overwrite
        ):
            raise AudioRevisionConflictError("专辑已绑定另一个 MusicBrainz release")
        track_rows = await self._audio_track_rows_for_album(album_id)
        if not track_rows:
            raise AudioRevisionConflictError("专辑没有可匹配的曲目")
        local_keys = [
            LocalAudioTrackKey(
                resource_id=track.resource_id,
                title=(track.title or "").strip() or resource.title,
                disc_number=track.disc_number,
                track_number=track.track_number,
            )
            for track, resource in track_rows
        ]
        matched = match_audio_tracks(local_keys, release.tracks)
        now = db_now()

        # 元数据：默认保留已有非空值；显式 overwrite 才替换。
        album.mbid = release.mbid.casefold()
        if overwrite or not album.title.strip():
            album.title = release.title
        if release.release_date:
            if overwrite or album.release_date is None:
                album.release_date = release.release_date
        if release.release_group_mbid:
            if overwrite or album.release_group_mbid is None:
                album.release_group_mbid = release.release_group_mbid
        album.source = "musicbrainz"
        album.last_scraped_at = now
        album.updated_at = now
        album.revision += 1

        existing_album_artists = await self._audio_album_artist_ids(album_id)
        if overwrite or not existing_album_artists:
            if overwrite and existing_album_artists:
                await session.execute(
                    delete(AudioAlbumArtistRow).where(
                        AudioAlbumArtistRow.album_id == album_id
                    )
                )
                await session.flush()
            if release.artists:
                await self._audio_link_album_artists(album_id, release.artists, now)

        for track, _resource in track_rows:
            assigned = matched.get(track.resource_id)
            if assigned is None:
                continue
            candidate_index, _match_by = assigned
            remote: AudioTrackDraft = release.tracks[candidate_index]
            if overwrite or not track.title:
                if remote.title:
                    track.title = remote.title
            if remote.disc_number is not None and (
                overwrite or track.disc_number is None
            ):
                track.disc_number = remote.disc_number
            if remote.track_number is not None and (
                overwrite or track.track_number is None
            ):
                track.track_number = remote.track_number
            if remote.recording_mbid and (
                overwrite or track.recording_mbid is None
            ):
                track.recording_mbid = remote.recording_mbid.casefold()
            track.updated_at = now

            existing_track_artists = await self._audio_track_artist_ids(track.resource_id)
            if overwrite or not existing_track_artists:
                if overwrite and existing_track_artists:
                    await session.execute(
                        delete(AudioTrackArtistRow).where(
                            AudioTrackArtistRow.resource_id == track.resource_id
                        )
                    )
                    await session.flush()
                credits = remote.artists or release.artists
                if credits:
                    await self._audio_link_track_artists(track.resource_id, credits, now)
        await sync_audio_relation_credits(
            session, [int(track.resource_id) for track, _resource in track_rows]
        )
        await session.commit()
        detail = await self.get_audio_album(album_id)
        if detail is None:
            raise AudioAlbumNotFoundError("音频专辑不存在")
        return detail
