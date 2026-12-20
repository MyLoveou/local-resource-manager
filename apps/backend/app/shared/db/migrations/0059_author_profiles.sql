CREATE TABLE IF NOT EXISTS author_profiles (
  name TEXT PRIMARY KEY,
  bio TEXT NOT NULL DEFAULT '',
  avatar_url TEXT NOT NULL DEFAULT '',
  links TEXT NOT NULL DEFAULT '[]',
  updated_at TEXT NOT NULL
);
