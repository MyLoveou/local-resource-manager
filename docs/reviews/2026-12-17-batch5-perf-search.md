# 批 5 性能修复证据：M1 搜索 / M2 列表（2026-12-12 审查 04）

基线 `d5be6fa`（未提交）。改动：`apps/backend/app/library/infrastructure/resource_query.py`、
`apps/backend/app/library/infrastructure/repositories_resources.py`、
`apps/desktop/src/renderer/src/hooks/useResourcePage.ts`、
`apps/desktop/src/renderer/src/components/ResourceBrowser/index.vue`（仅空态条件）、
`apps/backend/tests/test_search_equivalence.py`（新增）、`apps/backend/tests/test_library_search_sort.py`（补体积排序回归）。

## M1 搜索：四路相关 EXISTS → 一次 `IN (UNION ALL)` 集合

`_search_filter` 现在只做 `resources.id IN (_search_hit_ids(q))`；`_search_hit_ids` 由
4 个互不相关的 SELECT 组成：FTS（`resource_fts MATCH`）或短词 LIKE 的文本命中、
分类名命中、标签名命中、文件名/格式/清晰度命中，彼此 `UNION ALL`。外层 `IN` 对
重复 id 幂等；原每条 OR 分支的条件（`lower(...) LIKE ... ESCAPE '\'`、纯数字
清晰度档位、`len(q.strip()) >= 3` 才走 FTS）逐条保留。FTS 表/触发器/迁移未动。

### EXPLAIN QUERY PLAN（同一 50k 合成库，q=`keyword`）

改造前：

```
SEARCH resources USING INDEX idx_resources_private_created (private=?)
  LIST SUBQUERY 4
    SCAN resource_fts VIRTUAL TABLE INDEX 0:M4
  CORRELATED SCALAR SUBQUERY 5   -- 分类名 EXISTS，逐候选行
  CORRELATED SCALAR SUBQUERY 6   -- 标签名 EXISTS，逐候选行
  CORRELATED SCALAR SUBQUERY 7   -- 文件 path/format EXISTS，逐候选行
USE TEMP B-TREE FOR ORDER BY
```

改造后：

```
SEARCH resources USING INTEGER PRIMARY KEY (rowid=?)   -- 由命中集合驱动，只回表命中行
  LIST SUBQUERY 7
    COMPOUND QUERY
      LEFT-MOST SUBQUERY: SCAN resource_fts VIRTUAL TABLE INDEX 0:M4
      UNION ALL: SCAN categories + SEARCH resource_categories USING COVERING INDEX idx_resource_categories_category
      UNION ALL: SCAN tags + SEARCH resource_tags USING INDEX idx_resource_tags_tag
      UNION ALL: SCAN files
  CORRELATED SCALAR SUBQUERY 3   -- 仅剩隐私 CTE（只对命中行求值）
USE TEMP B-TREE FOR ORDER BY
```

即：不再按 status/private 索引全表扫后逐行跑 FTS 与 3 个 EXISTS；命中集合先算一次，
再按 rowid 探测 `resources`。唯一保留的相关子查询是既有隐私判定（逐命中行，非逐库行）。

### 50k 合成库计时（同一 DB，`LibraryQueryService.list_page` 端到端，多次取中位数 ms）

合成库：50,000 resources（image/video，40000 image）+ 50,000 files + 300 tags/categories +
2,000 collections；`keyword` 四路合计命中 3,180。脚本在系统临时目录，不提交。

| 场景 | 改造前 | 改造后 | 倍率 |
|---|---:|---:|---:|
| 搜索 `keyword` 仅分页（includeTotal=false，取 80 条） | 1490.48 | 58.78 | **25.4×** |
| 同上含 total（includeTotal=true） | 1757.27 | 123.52 | **14.2×** |
| 短词 `旅行`（LIKE 回退）仅分页 | 559.19 | 155.02 | **3.6×** |

前后返回条数/`hasMore`/total（3180）一致。短词仍要扫 files（`%q%` 无法用普通索引），
但去掉了逐行 FTS/EXISTS，50k 下由 559ms 降到 155ms。

## M2 列表

### include_total 双查询 → 前端首屏不取 total，渲染后按需补取

- `useResourcePage.ts`：首屏/刷新请求固定 `includeTotal=false`；分页行返回并渲染后，
  单独发起 `limit=1&includeTotal=true` 的 deferred 请求取总数（独立 AbortController，
  filter 变化/卸载即中止，按 requestId 丢弃过期响应，失败不影响列表）。
  `refreshTop` 同样不再同步等 count。
- `ResourceBrowser/index.vue` 空态条件改为 `!loading && items.length === 0 && (total === 0 || !hasMore)`，
  避免 total 还没回来时把非空列表误判为空。
- 后端 HTTP/用例默认 `include_total=True` 保持不变（兼容既有 API 与测试；桌面端不再用它）。
  `list_mixed` 的 keyset 已是批 3 实现（`mixed_page_stmt(ts,rid,kind)`），本次只回归未改。
- 试过把 count 用 `count(*) OVER ()` 合并进分页 SQL，实测在 SQLite 上更慢
  （image_first_with_total 153→282ms、mixed_first_with_total 79→167ms：窗口计数要对宽行
  全量物化，失去 LIMIT 早停），已回退，不在最终 diff 中。

效果（前端关键路径，50k 合成库实测）：`type=image` 首屏 153.15 → **84.83ms**
（仅分页请求 80.86ms 不变，省掉的是首屏同步 count ~72ms）；搜索 `keyword` 首屏
1757.27 → **58.78ms**（后台延迟 count 约 +65ms，不阻塞首屏）。
total 的 DB 计算量没有消失，只是移出首屏关键路径且可被新筛选中止。

### 体积排序相关子查询 → 一次预聚合 LEFT JOIN（不改 schema）

`repositories_resources.py`：`sort == "size"` 时改为
`LEFT JOIN (SELECT resource_id, SUM(size) total_size FROM files GROUP BY resource_id)`，
排序键用 `file_size_totals.total_size`；无文件/NULL 仍为 NULL 排最后，与标量 SUM 语义一致。
EXPLAIN 由 `CORRELATED SCALAR SUBQUERY 1`（同一 SUM 在 SELECT + ORDER BY 出现 3 次）
变为 `MATERIALIZE file_size_totals` → `SCAN files USING INDEX idx_files_resource` →
`SEARCH file_size_totals USING AUTOMATIC COVERING INDEX (resource_id=?) LEFT-JOIN`。

| 场景（50k，image，sort=size desc） | 改造前 | 改造后 |
|---|---:|---:|
| 仅分页（80 条） | 159.51 | **141.50**（−11% / 1.13×） |
| 含 total | 233.38 | **212.54** |

同时修了体积等数字排序 keyset 的既有缺陷：`next_key` 是字符串，SQLite 里数值表达式
与文本按存储类比较（数字恒小于文本），游标页会重复返回前一页。现在在
`list_with_sort_keys` 对数值排序键（size/rating/width/height/duration/bitrate/pixelArea/
resolution/pageCount/episodeCount）先转回 int/float 再比较；新增的
`test_size_sort_preagg_matches_file_sum_and_keeps_keyset_pages` 覆盖 desc/asc、
并列、NULL 与 `__null__` 游标跨页。

深 offset：桌面端普通路径与混排路径都优先用服务端 `nextKey/nextId`（混排批 3 已支持），
不再走深 offset；API 仍保留 offset 供外部调用。50k 同库实测 `OFFSET 25000` 548ms
vs `keyset next` 87ms，故未改分页契约。

## 测试/验证

- `apps/backend/.venv/Scripts/python.exe -m pytest tests/test_library_search_sort.py tests/test_search_fts.py tests/test_library_mixed_paging.py tests/test_search_equivalence.py -q`
  → `29 passed, 43 subtests passed`
- 新增 `tests/test_search_equivalence.py`：用 Python 参照实现按旧语义（FTS 长词 / 短词
  LIKE / 分类 / 标签 / 文件名 / 清晰度数字 / 字面 `%` `_` 引号 / private 资源与 private
  分类子树 / 回收站）对 40 个查询逐一比对 id 集合与 count；另测解锁态与 type 过滤。
- 扩展 `test_library_search_sort.py` 体积排序回归（见上）。
- 相关回归：`pytest tests/test_category_privacy.py tests/test_privacy_vault.py tests/test_library_workspace.py tests/test_library_types.py tests/test_app_performance.py tests/test_batch_tag_export.py -q` → `53 passed, 2 subtests passed`
- `pnpm run typecheck`（apps/desktop）→ exit 0；`pnpm test` → `165 pass / 0 fail`；
  `eslint useResourcePage.ts ResourceBrowser/index.vue` → exit 0。

## 仍存在（未在本次范围）

- 混排 keyset 下一页仍需对 `resources ∪ collections` 的 52k 行做条件过滤 + 排序
  （50k 合成库 ~0.5s，本次未改；批 3 只解决了「重复首页」正确性）。
- 隐私 CTE 仍是逐命中行的相关子查询（搜索路径只对命中行跑）；其余文件派生排序
  （width/height/duration/bitrate/takenAt/pixelArea/resolution/pageCount/episodeCount）
  仍用相关子查询，本次只预聚合了实测的 `size`。
- 未新增 `resources.size_bytes` 冗余列或迁移，未动 FTS 索引/触发器。
