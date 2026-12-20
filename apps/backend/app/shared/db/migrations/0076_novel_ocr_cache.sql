-- 小说 OCR 结果缓存：同一文件 + 参数只识别一次。
CREATE TABLE IF NOT EXISTS novel_ocr_cache (
    resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
    sha256 TEXT NOT NULL,
    language TEXT NOT NULL,
    psm INTEGER NOT NULL,
    max_pages INTEGER NOT NULL,
    text TEXT NOT NULL,
    pages_json TEXT NOT NULL DEFAULT '[]',
    total_pages INTEGER NOT NULL,
    truncated INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (resource_id, sha256, language, psm, max_pages)
);
