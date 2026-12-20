ALTER TABLE ai_index_versions ADD COLUMN complete INTEGER NOT NULL DEFAULT 0;
ALTER TABLE ai_index_version_vectors ADD COLUMN input_key TEXT;

CREATE TABLE ai_index_version_attributes (
    version_id INTEGER NOT NULL REFERENCES ai_index_versions(id) ON DELETE CASCADE,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    feature TEXT NOT NULL,
    value_json TEXT NOT NULL,
    value_num REAL,
    value_text TEXT,
    confidence REAL,
    model TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (version_id, resource_id, feature)
);

CREATE TABLE ai_index_version_hashes (
    version_id INTEGER NOT NULL REFERENCES ai_index_versions(id) ON DELETE CASCADE,
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    dhash TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (version_id, resource_id)
);
