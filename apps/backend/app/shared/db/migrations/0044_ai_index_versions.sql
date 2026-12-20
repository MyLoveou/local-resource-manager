CREATE TABLE ai_index_versions (
    id INTEGER PRIMARY KEY,
    job_id TEXT NOT NULL UNIQUE,
    model_id TEXT NOT NULL,
    published_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE ai_index_version_vectors (
    version_id INTEGER NOT NULL REFERENCES ai_index_versions(id) ON DELETE CASCADE,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    dim INTEGER NOT NULL,
    vector BLOB NOT NULL,
    source_path TEXT,
    PRIMARY KEY (version_id, resource_id)
);

CREATE TABLE ai_index_stage_vectors (
    resource_id INTEGER PRIMARY KEY,
    model_id TEXT NOT NULL,
    dim INTEGER NOT NULL,
    vector BLOB NOT NULL,
    source_path TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE ai_index_stage_attributes (
    resource_id INTEGER NOT NULL,
    feature TEXT NOT NULL,
    value_json TEXT NOT NULL,
    value_num REAL,
    value_text TEXT,
    confidence REAL,
    model TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (resource_id, feature)
);

CREATE TABLE ai_index_stage_hashes (
    resource_id INTEGER PRIMARY KEY,
    dhash TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
