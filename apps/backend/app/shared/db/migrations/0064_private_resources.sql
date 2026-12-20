ALTER TABLE resources ADD COLUMN private INTEGER NOT NULL DEFAULT 0;

CREATE INDEX idx_resources_private_created
    ON resources (private, created_at DESC);
