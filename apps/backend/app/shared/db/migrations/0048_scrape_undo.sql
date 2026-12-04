CREATE TABLE scrape_text_undo (
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    target_season INTEGER NOT NULL, before_json TEXT NOT NULL, after_json TEXT NOT NULL,
    PRIMARY KEY(resource_id,target_season)
);
