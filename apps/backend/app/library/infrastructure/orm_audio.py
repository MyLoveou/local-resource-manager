"""音频组织 · SQLAlchemy 行模型（对齐 0085 迁移）。"""

from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db.base import Base, _SQLITE_NOW


class AudioArtistRow(Base):
    __tablename__ = "audio_artists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    sort_name: Mapped[str | None] = mapped_column(Text)
    mbid: Mapped[str | None] = mapped_column(Text)
    image_path: Mapped[str | None] = mapped_column(Text)
    creator_id: Mapped[int | None] = mapped_column(
        ForeignKey("creators.id", ondelete="SET NULL")
    )
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=_SQLITE_NOW)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=_SQLITE_NOW)


class AudioAlbumRow(Base):
    __tablename__ = "audio_albums"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    release_date: Mapped[str | None] = mapped_column(Text)
    mbid: Mapped[str | None] = mapped_column(Text)
    release_group_mbid: Mapped[str | None] = mapped_column(Text)
    cover_path: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="local", server_default="local")
    last_scraped_at: Mapped[str | None] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=_SQLITE_NOW)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=_SQLITE_NOW)


class AudioAlbumArtistRow(Base):
    __tablename__ = "audio_album_artists"

    album_id: Mapped[int] = mapped_column(
        ForeignKey("audio_albums.id", ondelete="CASCADE"), primary_key=True
    )
    artist_id: Mapped[int] = mapped_column(
        ForeignKey("audio_artists.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    credit: Mapped[str | None] = mapped_column(Text)


class AudioTrackRow(Base):
    __tablename__ = "audio_tracks"

    resource_id: Mapped[int] = mapped_column(
        ForeignKey("resources.id", ondelete="CASCADE"), primary_key=True
    )
    album_id: Mapped[int | None] = mapped_column(
        ForeignKey("audio_albums.id", ondelete="SET NULL")
    )
    title: Mapped[str | None] = mapped_column(Text)
    disc_number: Mapped[int | None] = mapped_column(Integer)
    track_number: Mapped[int | None] = mapped_column(Integer)
    recording_mbid: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=_SQLITE_NOW)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False, server_default=_SQLITE_NOW)


class AudioTrackArtistRow(Base):
    __tablename__ = "audio_track_artists"

    resource_id: Mapped[int] = mapped_column(
        ForeignKey("audio_tracks.resource_id", ondelete="CASCADE"), primary_key=True
    )
    artist_id: Mapped[int] = mapped_column(
        ForeignKey("audio_artists.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    credit: Mapped[str | None] = mapped_column(Text)
