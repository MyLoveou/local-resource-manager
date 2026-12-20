# t10 / B2 修复报告：迁移事务化 + 迁移前自动快照

日期：2026-12-12 · 任务 t10 · 关联审查项：`docs/reviews/2026-12-12-audit/04-data-performance.md` H1（Blocker B2）

## 1. 改了什么（只改执行器，未动任何历史 SQL）

| 文件 | 变更 |
| --- | --- |
| `apps/backend/app/shared/db/migrations.py` | 重写执行器：新增 `MigrationError`、`pending_versions()`、`applied_versions()`；每脚本 `BEGIN IMMEDIATE … COMMIT`，`schema_version` INSERT 与脚本同事务；异常 `ROLLBACK` 后抛 `MigrationError`（带脚本名与原因）；重建表脚本（DROP/RENAME/`PRAGMA foreign_keys`）在事务外关外键、结束恢复 `ON` |
| `apps/backend/app/shared/db/db.py` | `_apply_pending_migrations()`：先查 `pending_versions`，**既有库有待迁移时先调用现有 `backup_database()` 生成快照**，快照失败抛 `MigrationError` 拒绝迁移（带“数据库未改动”）；迁移失败时把快照路径附在错误里 |
| `apps/backend/tests/test_db_migration_transaction.py` | 新增 6 个用例（原子性、版本同事务、重建表回滚、76 脚本全量、旧库升级先快照、快照失败拒绝迁移） |

关键实现点（`migrations.py`）：

- 事务必须写在脚本正文里：`conn.executescript(f"BEGIN IMMEDIATE;\n{sql}\n")` —— `executescript` 会先提交挂起事务，所以不能先 `conn.execute("BEGIN")`。
- `PRAGMA foreign_keys` 是连接级设置且在事务内为 no-op，所以必须在事务外切换；`0008/0009/0014/0018/0053` 五个重建表脚本依赖这一点。
- 崩溃窗口处理：脚本 + 版本号同事务后，进程被杀 / 连接断开时 SQLite 自动回滚未提交事务，重启后脚本从干净状态重放，不再出现 `duplicate column`。

## 2. 验收命令与关键输出

### 2.1 新增测试

```bash
cd apps/backend
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest tests/test_db_migration_transaction.py -q
# 6 passed in 1.19s
```

用例对应验收项：

| 用例 | 断言 | 结果 |
| --- | --- | --- |
| `test_failed_script_rolls_back_and_retry_succeeds` | 0002 首条 ALTER 已执行后遇坏语句 → 失败：`cols={id}`、`versions=[1]`；修好重试成功：`cols={id,b}`（即“重放不再 duplicate column”） | PASS |
| `test_version_write_failure_rolls_back_script` | 第 2 个脚本写版本号失败 → 表 `u` 不存在（脚本与版本同事务） | PASS |
| `test_rebuild_script_rolls_back_as_a_whole` | 重建表（DROP/RENAME + 失败 SELECT，FK=ON）整段回滚：`parent=[1,2]`、`child pid=1`、`foreign_key_check` 空、`PRAGMA foreign_keys` 恢复 1 | PASS |
| `test_full_migration_set_applies_atomically` | 真实 76 脚本空库一次成功、二次运行 `=0`、`foreign_key_check` 空、`integrity_check=ok` | PASS |
| `test_upgrade_of_existing_db_takes_snapshot_first` | 旧库（删 `private` 列 + 删 version 77）启动 → `ensure_db()=False`，`backups/library-*.db` 恰 1 个且版本数 = 总脚本数−1（补跑前状态）；升级后 version 77 回来、`private` 列回来 | PASS |
| `test_upgrade_refused_when_snapshot_fails` | patch `backup_database` 抛 `OSError("disk full")` → `MigrationError` 含“快照失败/disk full”，无 backups 目录，版本仍 76、`private` 列仍缺（未带病迁移） | PASS |

### 2.2 迁移相关既有测试（不回归）

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest \
  tests/test_category_migration.py tests/test_search_fts.py tests/test_infra_comics.py \
  tests/test_db_migration_transaction.py -q
# 25 passed in 17.89s
```

`test_category_migration.py` 用手工建旧库（脚本 1..17）再调 `migrate()` 的路径仍然通过。

### 2.3 启动链路回归（健康检查 / 设置 / 备份 / 性能）

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m pytest \
  tests/test_health_deep.py tests/test_health_fix.py tests/test_library_health.py \
  tests/test_settings.py tests/test_app_performance.py -q
# 28 passed in 21.79s（1 warning 为既有 aiosqlite 线程 teardown，与本改动无关）
```

### 2.4 端到端演示（临时库 + 真实库副本，均不触碰仓库内数据库）

`D:/tmp/b2_demo.py`：

```text
2026-12-12 16:42:33 - [backend] - INFO - 迁移前自动快照：...\Temp\tmpp8yd9qel\backups\library-20261212-164233.db
total scripts = 76
[fresh] 76 scripts in 87ms
[fresh] second run=0
[crash-window] replayed=1 version=77 private=True
[real-copy] is_new=False versions (77, 76)->(77, 76) backup=library-20261212-164233.db backup_size=5824512 private=True
[real-copy] second start backups 1->1
```

逐条解读：

- `[fresh]` 76 个脚本 87ms 全量建库，二次运行 0（幂等）。
- `[crash-window]` 模拟“0077 已执行但版本未记”的崩溃：连接不提交直接断开 → 回滚 → 重启只重放 1 个脚本、version=77、`private` 列存在，无 `duplicate column`。
- `[real-copy]` 真实 `data/library.db` 的副本删除 version 77/`private` 列后启动：先产出 5.8MB 快照，升级后版本与列恢复，`ensure_db()` 返回 False（既有库）；再启动一次不再产生备份。
- 演示日志为 GBK 控制台输出，中文“迁移前自动快照”在 UTF-8 终端正常显示。

## 3. 已知边界（如实说明）

1. **历史漂移库**：若某库是在旧实现下“脚本已执行、版本未记”的漂移状态，新执行器重放仍会撞 `duplicate column`——但现在会整体回滚、附上快照路径并给出可读错误，且不会再产生新的漂移。本机 `data/library.db` 实测 `version=77 / integrity_check=ok`，无此情况。
2. **并发启动**：两进程同时启动时 `BEGIN IMMEDIATE` 会让后者拿到 `database is locked` 并转为 `MigrationError`（附快照），不会双写；桌面端单实例启动场景不触发。
3. **快照体积**：每次“有待迁移”的启动都会新建一个快照（沿用 `backup_database` 的命名/保留策略），首次升级大库会有一次性 ~库体积的磁盘占用。
4. **外部脚本不被回滚**：迁移里的 `SELECT load_extension` 等副作用不受事务保护（本项目脚本无此用法，静态确认）。

## 4. 变更文件清单

- `apps/backend/app/shared/db/migrations.py`（修改）
- `apps/backend/app/shared/db/db.py`（修改）
- `apps/backend/tests/test_db_migration_transaction.py`（新增）
- 未修改任何 `apps/backend/app/shared/db/migrations/*.sql`（76 个脚本内容零改动）
