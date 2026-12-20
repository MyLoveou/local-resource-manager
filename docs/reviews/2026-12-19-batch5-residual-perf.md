# 批 5 性能残余三项：证据（2026-12-19）

基线 `bcb9d4b`（工作区未提交）。范围只涉及 library 列表/混排查询：
`resource_query.py`、新增 `resource_sort.py`、`repositories_resource_listing.py`、
`repositories_resources.py`（`list_mixed`）、新迁移
`0083_resource_listing_keyset_indexes.sql`。

50k 合成库（脚本在系统临时目录，不提交）：50,000 resources（40k image / 8k video /
1.5k anime / 500 comic）、59,000 files、200 collections、300 categories/tags；
锁定态隐私分类 3 个（含三级子树，隐藏 60 个资源），2,000 条回收站资源。
下表为同一 DB 上 `LibraryQueryService.list_page` 端到端中位数（ms，5 轮），
关闭新增索引时对比纯查询改写；括号内为 `includeTotal=false` 的 80 条首页/游标页。

| 场景 | 旧代码 | 新代码 | 结果 |
|---|---:|---:|---|
| 混排 keyset 下一页（`after_key/after_id`） | 60.88 | **4.47** | 13.6× |
| 混排首页（offset=0/400） | 6.87 / 4.83 | 6.97 / 5.21 | 持平 |
| 混排首页含 total | 58.59 | **44.07** | 1.33× |
| image 默认 createdAt | 92.45 | **72.10** | 1.28× |
| image sort=size | 99.76 | **86.67** | 1.15× |
| image sort=width / height | 124.62 / 132.99 | **90.68 / 94.19** | 1.37× / 1.41× |
| image sort=pixelArea / takenAt | 118.32 / 137.82 | **91.60 / 94.18** | 1.29× / 1.46× |
| video sort=duration / resolution | 30.26 / 30.18 | **24.43 / 24.51** | 1.24× / 1.23× |
| video sort=bitrate | 44.72 | **30.00** | 1.49× |
| comic sort=pageCount | 11.17 | 11.12 | 持平 |
| anime sort=episodeCount | 12.90 | 12.26 | 持平 |
| 搜索 `keyword` 仅分页 / 含 total | 60.30 / 106.68 | 59.69 / **102.93** | 持平 / 1.04× |

解锁态（无隐私过滤）在新索引前后对比：混排 keyset 17.31 → **4.27**、
首页 18.76 → 5.59、offset 400 17.37 → 3.84、含 total 29.15 → 16.50。
即新索引起作用的是解锁态；锁定态主要靠分支下推。

## ① 混排 keyset：条件下推 + 各分支 LIMIT 后归并

`mixed_page_stmt(resource_rows, collection_rows, ...)` 现在把同一游标条件分别加在两个
分支上（分支内 `kind` 为常量，`ts/rid` 用 `(ts, rid)` 比较），每支
`ORDER BY ts DESC, rid DESC LIMIT limit+1(+offset)`，再对最多 2×(limit+1) 行做
`ORDER BY ts DESC, rid DESC, kind DESC LIMIT limit+1`。offset 分支同样只取
`offset+limit+1` 条。游标/排序仍为 `ts DESC, rid DESC, kind DESC`，NULL 无影响
（created_at/updated_at NOT NULL）；隐私、回收站、`exclude_collected` 条件仍在各分支
内部。`include_total` 的 count 仍走完整 union，语义不变。

迁移 0083 只加两条索引（不改列/数据）：
`idx_resources_status_created_id (status, created_at, id)`、
`idx_collections_updated_id (updated_at, id)`。锁定态 `private=0` 分支还能用已有的
`idx_resources_private_created`；新索引覆盖解锁态以及 collections 原先无 updated_at
索引的缺口。

旧计划（无新索引）：

```
MERGE (UNION ALL)
  LEFT
    MULTI-INDEX OR
      SEARCH resources USING INDEX idx_resources_private_created (private=? AND created_at<?)
      SEARCH resources USING INDEX idx_resources_private_created (private=? AND created_at=? AND rowid<?)
      SEARCH resources USING INTEGER PRIMARY KEY (rowid=?)
    CORRELATED SCALAR SUBQUERY 3 -> CO-ROUTINE category_ancestors ... (每候选行重跑)
    USE TEMP B-TREE FOR ORDER BY
  RIGHT
    SCAN collections
    USE TEMP B-TREE FOR ORDER BY
```

新计划（无新索引）中两个分支各自 `CO-ROUTINE mixed_resource / mixed_collection`，
资源分支用 `SEARCH resources USING INDEX idx_resources_private_created (private=?)`，
每支带 LIMIT 早停；有 0083 索引时计划直接显示
`SEARCH resources USING INDEX idx_resources_status_created_id (status=?)` 与
`SCAN collections USING COVERING INDEX idx_collections_updated_id`。

## ② 文件/集数派生排序：统一预聚合 LEFT JOIN

`resource_sort.py` 的 `preaggregated_sort` 覆盖
size/width/height/duration/bitrate/takenAt/pixelArea/resolution/pageCount 与
episodeCount。除 episodeCount 走 `episodes JOIN seasons GROUP BY season.resource_id`
外，其余都在 `files GROUP BY resource_id` 上一次算出 SUM/MAX/COUNT，再
`LEFT JOIN ... ON resource_id = resources.id`。

- 无文件/全 NULL：SUM/MAX 保持 NULL 排最后；pageCount/episodeCount 用
  `COALESCE(...,0)`，与旧标量 `count(*)` 的 0 一致（区分“无文件=0”与“size NULL”）。
- 把 `type`/`status`/`private=True` 等值条件重复推进聚合子查询，避免 video/comic 等
  小子集也要聚合全库 files（本次实测 video duration 从 68ms 回到 24ms）。
- `resource_sort_expr` 保留为单表达式兼容入口（旧的标量子查询口径），
  列表路径使用 `preaggregated_sort`；`repositories_resource_listing.py` 去掉
  原 `sort == "size"` 特判。
- keyset 数值游标转换、NULL 排序、tie by id 不变；新增等价测试覆盖全部派生键。

旧 `sort=width` 计划：

```
SEARCH resources USING INDEX idx_resources_type_status_id (type=? AND status=?)
CORRELATED SCALAR SUBQUERY 6 / 7 / 1 -> SEARCH files USING INDEX idx_files_resource_role (resource_id=?)
USE TEMP B-TREE FOR ORDER BY
```

新计划（EXPLAIN QUERY PLAN）：

```
MATERIALIZE file_max_width_totals
  SEARCH resources USING COVERING INDEX idx_resources_type_status_id (type=? AND status=?)
  SEARCH files USING INDEX idx_files_resource (resource_id=?)
  USE TEMP B-TREE FOR GROUP BY
SEARCH resources USING INDEX idx_resources_type_status_id (type=? AND status=?)
  ... LEFT-JOIN file_max_width_totals USING AUTOMATIC COVERING INDEX (resource_id=?)
USE TEMP B-TREE FOR ORDER BY
```

## ③ 隐私过滤：隐藏分类只物化一次

`apply_privacy` 不再给每个候选行挂相关 `NOT EXISTS (WITH RECURSIVE ...)`。改成
一条非相关的 `resources.id NOT IN (SELECT rc.resource_id FROM (WITH RECURSIVE
hidden_categories AS (SELECT id FROM categories WHERE private=1 UNION ...)
SELECT id FROM hidden_categories) h CROSS JOIN resource_categories rc
ON rc.category_id = h.id)`：递归集合从 private=1 的分类向下展开一次（`UNION`
去重，顺带避免脏数据环路），`CROSS JOIN` 固定从隐藏集合出发按
`idx_resource_categories_category` 取 resource_id。`private=0` 仍在原处，解锁态
原样返回。

旧搜索计划：

```
SEARCH resources USING INTEGER PRIMARY KEY (rowid=?)
LIST SUBQUERY 7 ... resource_fts / categories / tags / files
CORRELATED SCALAR SUBQUERY 3
  CO-ROUTINE category_ancestors ... (每个命中行重跑递归)
USE TEMP B-TREE FOR ORDER BY
```

新搜索计划：

```
SEARCH resources USING INTEGER PRIMARY KEY (rowid=?)
LIST SUBQUERY 8 ... resource_fts / categories / tags / files
LIST SUBQUERY 4
  MATERIALIZE hidden_categories
    SEARCH categories ... / RECURSIVE STEP / SEARCH c USING COVERING INDEX idx_categories_parent
  SCAN hidden_categories
  SEARCH rc USING COVERING INDEX idx_resource_categories_category (category_id=?)
USE TEMP B-TREE FOR ORDER BY
```

50k 原始 SQL 对照：全表 count（带隐私）43.34 → 29.62 ms；FTS 单路命中 81 条
12.80 → 11.73 ms；完整搜索端到端 60.30 → 59.69 ms（搜索仍主要耗在 files LIKE 四路
并集，隐私已不是逐行递归）。多分类/三级隐私树、混合公开+隐私分类与解锁态语义由
`tests/test_category_privacy.py::test_deep_and_mixed_private_trees_match_recursive_oracle`
及既有等价测试覆盖。

## 测试

- 新增 `tests/test_library_sort_derived.py`：4 tests / 40 subtests（全部派生键的
  asc+desc 全量顺序、NULL/0、多文件、keyset 翻页无重漏）。
- 扩展 `tests/test_library_mixed_paging.py`：6 tests（多值并列 + 隐私/回收站/已归集，
  keyset(pageSize=1/2/7/50)与 offset 逐条对照全量 oracle，锁定/解锁）。
- 扩展 `tests/test_category_privacy.py`：3 tests（三级隐私子树 + 公开/隐私混合分类，
  列表/count/搜索逐条；解锁恢复）。
- 原 `test_library_search_sort.py`、`test_search_equivalence.py` 与搜索/隐私/迁移相关回归
  共 **100 passed, 85 subtests passed**（2 分钟）。
- `python -m compileall -q app tests` 通过。
- `node scripts/check-file-size.mjs`：本任务改动的后台文件均低于基线
  （`resource_query.py` 387、新模块 134、listing 99、`repositories_resources.py` 1214<1279、
  新测试 257 行）；检查失败点为并行 agent 修改的
  `apps/desktop/src/renderer/src/components/ResourceBrowser/index.vue`（582>500），
  不在本任务改动范围。
