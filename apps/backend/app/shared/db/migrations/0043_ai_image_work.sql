CREATE TABLE ai_image_work (
    job_id TEXT NOT NULL,
    resource_id INTEGER NOT NULL,
    capability TEXT NOT NULL,
    position INTEGER NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'done', 'failed')),
    PRIMARY KEY (job_id, resource_id)
);

CREATE INDEX ix_ai_image_work_pending ON ai_image_work(job_id, position) WHERE state = 'pending';
