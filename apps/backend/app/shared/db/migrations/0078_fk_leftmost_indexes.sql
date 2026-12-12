-- 外键子列最左索引补齐（实测清单，见 docs/reviews/2026-12-12-audit/04-data-performance.md H4）
-- 依据：对全量迁移后的库执行 PRAGMA foreign_key_list + index_list 枚举，
--       83 表中 75 个外键列，实测 16 个缺"最左列可用"索引（其中 timeline_notes.saved_view_id
--       只有带 WHERE scope='saved_view' 的部分索引，EXPLAIN QUERY PLAN 证实 FK 校验用不上）。
-- 作用：DELETE/UPDATE 父行时 SQLite 需在子表按外键列查找，无最左索引会全表扫描（实测慢约 50×）。
CREATE INDEX idx_ai_search_feedback_resource ON ai_search_feedback(resource_id);
CREATE INDEX idx_categories_parent ON categories(parent_id);
CREATE INDEX idx_characters_cover_resource ON characters(cover_resource_id);
CREATE INDEX idx_consumption_events_resource ON consumption_events(resource_id);
CREATE INDEX idx_download_tasks_target_resource ON download_tasks(target_resource_id);
CREATE INDEX idx_episode_files_file ON episode_files(file_id);
CREATE INDEX idx_episodes_cover_file ON episodes(cover_file_id);
CREATE INDEX idx_episodes_file ON episodes(file_id);
CREATE INDEX idx_extras_cover_file ON extras(cover_file_id);
CREATE INDEX idx_extras_file ON extras(file_id);
CREATE INDEX idx_franchises_cover_file ON franchises(cover_file_id);
CREATE INDEX idx_persons_cover_resource ON persons(cover_resource_id);
CREATE INDEX idx_prompt_history_save ON prompt_history(save_id);
CREATE INDEX idx_prompt_saves_resource ON prompt_saves(resource_id);
CREATE INDEX idx_seasons_cover_file ON seasons(cover_file_id);
CREATE INDEX idx_timeline_notes_saved_view_fk ON timeline_notes(saved_view_id);
