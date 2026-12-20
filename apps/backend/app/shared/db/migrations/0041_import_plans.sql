CREATE TABLE import_plans (
    id TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL,
    payload TEXT NOT NULL
);
