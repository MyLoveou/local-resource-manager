-- 常驻扫描水位：让 auto_index/auto_ocr 的 30s 轮询在"库没有变化"时直接跳过全量 stat/hash。
-- name: 水位键（当前只有 auto_index）；value: 库签名（files + AI 结果聚合的 sha256）。
CREATE TABLE IF NOT EXISTS ai_scan_state (
  name TEXT NOT NULL PRIMARY KEY,
  value TEXT NOT NULL,
  scanned_at REAL NOT NULL
);
