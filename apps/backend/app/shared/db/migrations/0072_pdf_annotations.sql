-- Page notes attached to PDF novels.
CREATE TABLE pdf_annotations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
  page INTEGER NOT NULL CHECK (page >= 1),
  note TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_pdf_annotations_resource ON pdf_annotations(resource_id, page);
