CREATE TABLE ai_subtitle_sources (
    track_id INTEGER PRIMARY KEY REFERENCES subtitle_tracks(id) ON DELETE CASCADE,
    input_key TEXT NOT NULL,
    error TEXT
);

CREATE TABLE ai_subtitle_segments (
    track_id INTEGER NOT NULL REFERENCES ai_subtitle_sources(track_id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL,
    start_ms INTEGER NOT NULL,
    end_ms INTEGER NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (track_id, ordinal)
);
