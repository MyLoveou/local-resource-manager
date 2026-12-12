# 13 · 批 2 / F11 收尾聚焦复验（t30 → t31）

> 复核员：verifier（独立复核，不复用被测实现）
> 时间：2026-12-12 18:39–18:49
> 对象：t30「补外键最左索引 + `test_fk_indexes` 改全量枚举」
> 结论：**verdict = pass**。全库缺口（rowid 感知口径）为 **0**；测试是真计算式断言（已做变异检验）；全量回归 936 passed 不降；改动范围无串味。仅 3 条**非阻塞残差**（文档数字口径未同步、04-H4 的 50× 量级我未复现、R4 线程警告仍在）。

## 1. 复核方法

- **自己重写枚举**（`%TEMP%/verify31/fk.py`），不 import 被测的 `fk_index_gaps`：`PRAGMA foreign_key_list` × `PRAGMA index_list`/`index_info`；复合索引要求"列前缀 == 外键子列（按 FK 定义顺序）"；`partial` 索引不计；单列 `INTEGER PRIMARY KEY` 视为 rowid 别名覆盖（并核对 `WITHOUT ROWID`）。
- 三套库：① 空库全量迁移（79 脚本）；② 只放 ≤0077 脚本合成"基线库"（猴补丁 `MIGRATIONS_DIR`）；③ `apps/backend/data/library.db` 的**副本**（不碰真库）。
- EQP 直接 `EXPLAIN QUERY PLAN` 取 `detail`；删除路径用 `DELETE FROM resources WHERE id=?` 全计划逐行检查是否出现 `SCAN`。
- 变异检验：在迁移好的库上 `DROP INDEX` 后调用被测枚举函数，验证它确实能发现缺口（排除"断言空转"）。

## 2. 枚举结果

| 口径 | 基线（≤0077，76 脚本） | 当前（80 脚本全量） |
| --- | --- | --- |
| naive（不认 rowid） | **29** | **8**（全部是 rowid 别名） |
| rowid 感知（真缺口） | **21** | **0** ✅ |

- 基线 29 / 21 与 t30 自述**完全一致**（t28 报 28 是计数口径差 1，t30 的更正成立；旧稿"18"确实不对）。
- 当前 8 条 naive 残留 = `ai_vectors`、`ai_hashes`、`ai_documents`、`playback_progress`、`ai_subtitle_sources`、`novel_progress`、`comic_progress`、`person_profiles`——与 t30 列出的 8 个 rowid 别名**集合完全相等**，我独立核对了它们的 `PRAGMA table_info`（单列 `INTEGER` 主键、非 `WITHOUT ROWID`）。
- 21（真缺口）= 0078 的 16 条 + 0080 的 5 条，无遗漏、无重复。

## 3. EQP（04-H4 量化点）

```
SELECT 1 FROM ai_index_version_attributes WHERE resource_id=1
  → SEARCH ai_index_version_attributes USING COVERING INDEX idx_ai_index_version_attributes_resource (resource_id=?)
DELETE FROM resources WHERE id=1   （级联删除全计划，逐条）
  → ai_index_version_attributes  SEARCH … USING COVERING INDEX idx_ai_index_version_attributes_resource
  → ai_index_version_hashes/vectors  SEARCH … USING COVERING INDEX idx_…
  → comic_progress / novel_progress / ai_vectors / ai_hashes / ai_documents  SEARCH … USING INTEGER PRIMARY KEY
  → 其余子表全部 SEARCH … USING [COVERING] INDEX，**无一条 SCAN**
```

rowid 别名成立性抽查：`SELECT 1 FROM ai_vectors WHERE resource_id=1` → `SEARCH ai_vectors USING INTEGER PRIMARY KEY`，`playback_progress.file_id` 同。

## 4. 测试是否"自证"

`tests/test_fk_indexes.py`（165 行）**没有** `EXPECTED` 清单、也没有索引名字面量断言（`grep 'EXPECTED\|idx_'` 无命中），断言对象是 `fk_index_gaps(conn) == []` 这个枚举结果本身。为排除"枚举函数恒返回空"，做了变异检验：

```
初始缺口: []
删 idx_resource_tags_tag 后:        [('resource_tags', ['tag_id'])]
再删 idx_novel_rule_hits_rule 后:    [('resource_tags',…), ('novel_rule_hits', ['rule_id'])]
再删 idx_consumption_events_resource 后: [('resource_tags',…), ('consumption_events', ['resource_id']), …]
```

→ 删索引立即被抓到，**不是自证**。`tests/test_fk_indexes.py + tests/test_db_migration_transaction.py` 合跑 **11 passed**。

## 5. 回归与范围

- 全量后端：`pytest -q` → **936 passed, 1 skipped, 25 subtests, 581.90s**（t28 基线 935 passed，+1 为新增枚举用例，**不降**）。19 warnings，仍含既有的 aiosqlite `RuntimeError: Event loop is closed` 线程警告（R4 残差，非本项引入）。
- 改动范围（`git status` + 按 mtime 过滤近 20 分钟）：本项只新增/修改
  `app/shared/db/migrations/0080_fk_leftmost_indexes_2.sql`（新）、`tests/test_fk_indexes.py`（新）、`tests/test_db_migration_transaction.py`、`docs/reviews/2026-12-12-audit/04-data-performance.md`。
  worktree 其余 71 文件的改动是前几批（t21–t27）尚未提交的内容，**不属本次串味**；无产品代码被本项触碰。
- 真实库：`data/library.db` 当前仍 `version=77`（待下次启动应用 0078–0080，属正常待生效状态）；对其**副本**执行 `migrate()` → `applied=3 / 17.0ms / 77→80`，三个 `idx_ai_index_version_*` 建成，二次 `applied=0`（幂等）。

## 6. 残差（非阻塞，不影响 pass）

1. **文档数字未同步**：`docs/reviews/2026-12-12-audit/00-总览.md:56` 与 `09-verification.md:141/166` 仍写"28 个外键子列缺最左索引"，与 04 校准后的 21（真缺口）/29（naive）不一致。建议统一改成"基线 21 条真缺口（29 含 rowid 别名），0078+0080 已补齐"。
2. **04-H4 的"~50×/174–303ms"量级未复现**：我在 1M 行 `ai_index_version_attributes` 上等量重测，无专用索引时 SQLite 会用 PK 自动索引做 `ANY(version_id) AND resource_id=?` 的 skip-scan，等值探测 1.3–1.5ms（有索引 1.5ms），差异不显著；原始 174–303ms 更可能来自"无 ANALYZE / 多版本高基数"的特定分布。索引本身存在且被 EQP 使用，**方向成立**，建议把 50× 改为"特定分布下可达 50×，合成环境未复现"。
3. `Event loop is closed` 线程警告仍在全量里（R4 只清理了三个具名文件），与本项无关，建议单开小任务收口。

## 7. 判定

**pass**。F11 的验收标准（全库缺口为空 + 测试计算式断言）已独立证实，无 findings 阻塞提交。
