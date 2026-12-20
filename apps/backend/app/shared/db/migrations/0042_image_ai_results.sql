CREATE TABLE image_ai_results (
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    capability TEXT NOT NULL,
    status TEXT NOT NULL,
    model_id TEXT,
    result_json TEXT NOT NULL DEFAULT '{}',
    searchable_text TEXT NOT NULL DEFAULT '',
    error TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (resource_id, capability)
);
