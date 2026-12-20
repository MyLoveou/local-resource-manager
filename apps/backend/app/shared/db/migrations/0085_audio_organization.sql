-- 0085 · 音频组织：艺术家 / 专辑 / 曲目归属。旧音频不自动回填。

CREATE TABLE audio_artists (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  name       TEXT NOT NULL CHECK (length(trim(name)) > 0),
  sort_name  TEXT,
  mbid       TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX ux_audio_artists_mbid
  ON audio_artists(mbid) WHERE mbid IS NOT NULL;
CREATE INDEX ix_audio_artists_name ON audio_artists(name COLLATE NOCASE);

CREATE TABLE audio_albums (
  id                  INTEGER PRIMARY KEY AUTOINCREMENT,
  title               TEXT NOT NULL CHECK (length(trim(title)) > 0),
  release_date        TEXT,
  mbid                TEXT,
  release_group_mbid  TEXT,
  cover_path          TEXT,
  source              TEXT NOT NULL DEFAULT 'local'
                      CHECK (source IN ('local', 'musicbrainz')),
  last_scraped_at     TEXT,
  revision            INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
  created_at          TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at          TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE UNIQUE INDEX ux_audio_albums_mbid
  ON audio_albums(mbid) WHERE mbid IS NOT NULL;
CREATE INDEX ix_audio_albums_release_date ON audio_albums(release_date, id);
CREATE INDEX ix_audio_albums_title ON audio_albums(title COLLATE NOCASE);

CREATE TABLE audio_album_artists (
  album_id  INTEGER NOT NULL REFERENCES audio_albums(id) ON DELETE CASCADE,
  artist_id INTEGER NOT NULL REFERENCES audio_artists(id) ON DELETE CASCADE,
  position  INTEGER NOT NULL DEFAULT 0,
  credit    TEXT,
  PRIMARY KEY (album_id, artist_id)
);
CREATE INDEX ix_audio_album_artists_artist ON audio_album_artists(artist_id);

CREATE TABLE audio_tracks (
  resource_id    INTEGER PRIMARY KEY REFERENCES resources(id) ON DELETE CASCADE,
  album_id       INTEGER REFERENCES audio_albums(id) ON DELETE SET NULL,
  title          TEXT,
  disc_number    INTEGER CHECK (disc_number IS NULL OR disc_number > 0),
  track_number   INTEGER CHECK (track_number IS NULL OR track_number > 0),
  recording_mbid TEXT,
  created_at     TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at     TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX ix_audio_tracks_album ON audio_tracks(album_id, disc_number, track_number);
CREATE INDEX ix_audio_tracks_recording_mbid ON audio_tracks(recording_mbid);

CREATE TABLE audio_track_artists (
  resource_id INTEGER NOT NULL REFERENCES audio_tracks(resource_id) ON DELETE CASCADE,
  artist_id   INTEGER NOT NULL REFERENCES audio_artists(id) ON DELETE CASCADE,
  position    INTEGER NOT NULL DEFAULT 0,
  credit      TEXT,
  PRIMARY KEY (resource_id, artist_id)
);
CREATE INDEX ix_audio_track_artists_artist ON audio_track_artists(artist_id);
