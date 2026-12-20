-- 外键子列最左索引补齐（第二批）：0078 之外仍缺、且复合主键顺序不能兜底的 5 条。
-- 依据：对全量迁移后的空库执行 PRAGMA foreign_key_list × index_list 枚举。
--   口径：只有「索引列前缀 == 外键子列（按 FK 定义顺序）」才算覆盖；部分索引不算
--   （SQLite 不能拿 partial index 做 FK 校验）；INTEGER PRIMARY KEY 单列主键 = rowid 别名，
--   等值查找走 INTEGER PRIMARY KEY，天生覆盖，不再重复建索引
--   （实测：2000 父/2000 子级联删除，rowid 子表 2.6ms ≈ 有索引 5.5ms，无索引 127.9ms）。
--
-- 基线（0078 之前）口径 A（不认 rowid）29 条缺口，rowid 感知口径 B 21 条；
-- 0078 修掉 16 条后仍剩 13 条（口径 A）/ 5 条（口径 B）。本脚本修的是口径 B 的 5 条：
--   * ai_index_version_attributes PK=(version_id, resource_id, feature)：resource_id 不在首列
--   * ai_index_version_hashes     PK=(version_id, resource_id)：同上
--   * ai_index_version_vectors    PK=(version_id, resource_id)：同上
--   * novel_rule_hits             PK=(resource_id, rule_id)：rule_id -> novel_rules 不在首列
--   * resource_tags               PK=(resource_id, tag_id)：tag_id -> tags 不在首列
-- 其余 8 条（ai_documents/ai_hashes/ai_vectors/comic_progress/novel_progress/person_profiles/
-- playback_progress/ai_subtitle_sources）子列都是 INTEGER PRIMARY KEY（rowid 别名），
-- 再建普通索引只会多一棵重复 B 树、放大写入，故不建。
CREATE INDEX idx_ai_index_version_attributes_resource ON ai_index_version_attributes(resource_id);
CREATE INDEX idx_ai_index_version_hashes_resource ON ai_index_version_hashes(resource_id);
CREATE INDEX idx_ai_index_version_vectors_resource ON ai_index_version_vectors(resource_id);
CREATE INDEX idx_novel_rule_hits_rule ON novel_rule_hits(rule_id);
CREATE INDEX idx_resource_tags_tag ON resource_tags(tag_id);
