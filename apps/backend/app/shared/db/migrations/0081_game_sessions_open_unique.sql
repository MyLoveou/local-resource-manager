-- 游戏会话：同一资源只允许一条未结束会话（2026-12-12 审查 02-M5）。
-- 老库里可能已有并发产生的重复开放会话：先关闭多余的行（保留 id 最大的一条），
-- 再建部分唯一索引；否则 CREATE UNIQUE INDEX 会直接失败、阻塞启动迁移。
UPDATE game_sessions
SET ended_at = last_seen_at,
    duration_seconds = CASE
        WHEN julianday(last_seen_at) IS NOT NULL AND julianday(started_at) IS NOT NULL
        THEN MAX(0, CAST((julianday(last_seen_at) - julianday(started_at)) * 86400 AS INTEGER))
        ELSE 0
    END
WHERE ended_at IS NULL
  AND id < (
      SELECT MAX(newer.id) FROM game_sessions AS newer
      WHERE newer.resource_id = game_sessions.resource_id
        AND newer.ended_at IS NULL
  );

CREATE UNIQUE INDEX IF NOT EXISTS uq_game_sessions_open_resource
    ON game_sessions (resource_id)
    WHERE ended_at IS NULL;
