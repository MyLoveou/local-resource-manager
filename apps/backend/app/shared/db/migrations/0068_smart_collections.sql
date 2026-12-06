-- Smart collections: optional saved query. NULL keeps a manual collection.
ALTER TABLE collections ADD COLUMN rule_json TEXT;
