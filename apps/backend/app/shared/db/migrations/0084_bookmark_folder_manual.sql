-- Distinguish manually created bookmark groups from folders derived from bookmarks/imports.
-- Auto (manual=0) empty folders can be pruned after bookmark deletion; explicit groups stay.
ALTER TABLE bookmark_folders ADD COLUMN manual INTEGER NOT NULL DEFAULT 0;
