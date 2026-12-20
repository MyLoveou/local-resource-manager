"""迁移执行器。

- 每个脚本与 `schema_version` 写入放进同一个事务：脚本中途失败整体回滚，
  库停在执行前状态，修复脚本后可直接重试（不会留下"脚本已跑、版本未记"的半应用状态）
- 需要重建表（`DROP TABLE` / `RENAME`）的脚本在事务外临时关闭外键；脚本内自带的
  `PRAGMA foreign_keys` 在事务里是 no-op，由执行器负责真正的开关
- 按文件名 `NNNN_描述.sql` 顺序执行未应用的迁移
"""
from __future__ import annotations

import sqlite3
import sys
from collections.abc import Callable
from pathlib import Path

# 冻结态（PyInstaller onedir）：migrations 作为数据文件打进 sys._MEIPASS
if getattr(sys, "frozen", False):
    MIGRATIONS_DIR = Path(sys._MEIPASS) / "app" / "shared" / "db" / "migrations"
else:
    MIGRATIONS_DIR = Path(__file__).parent / "migrations"


class MigrationError(RuntimeError):
    """迁移中止：当前脚本已整体回滚，数据库仍是执行前的状态。"""


# 业务模块可在导入时注册"某版本之后的幂等回填"，shared 不反向 import 业务。
# 回调由 app.main / 测试在调用 migrate 前通过导入对应基础设施模块完成注册。
_POST_MIGRATE_HOOKS: dict[int, list[Callable[[sqlite3.Connection], object]]] = {}


def register_post_migrate_hook(
    version: int, hook: Callable[[sqlite3.Connection], object]
) -> None:
    hooks = _POST_MIGRATE_HOOKS.setdefault(version, [])
    if hook not in hooks:
        hooks.append(hook)


def _ensure_version_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL PRIMARY KEY)"
    )


def _migration_files() -> list[tuple[int, Path]]:
    """按版本号升序返回 `(version, path)`。"""
    files = []
    for path in MIGRATIONS_DIR.glob("*.sql"):
        files.append((int(path.name.split("_", 1)[0]), path))
    return sorted(files, key=lambda item: item[0])


def applied_versions(conn: sqlite3.Connection) -> set[int]:
    """已应用的版本集合（会按需建 `schema_version` 表）。"""
    _ensure_version_table(conn)
    return {row[0] for row in conn.execute("SELECT version FROM schema_version")}


def pending_versions(conn: sqlite3.Connection) -> list[int]:
    """尚未应用的版本号（升序）。"""
    done = applied_versions(conn)
    return [version for version, _ in _migration_files() if version not in done]


def migrate(conn: sqlite3.Connection) -> int:
    """应用所有版本号高于当前记录的迁移，返回本次执行的条数。"""
    _ensure_version_table(conn)
    done = {row[0] for row in conn.execute("SELECT version FROM schema_version")}
    files = _migration_files()

    applied = 0
    for version, path in files:
        if version in done:
            continue
        _apply_script(conn, version, path)
        applied += 1
    # 已注册的迁移后回填（例如 0086 的 creator_backfill）；每个回调自身幂等。
    versions = {version for version, _ in files}
    for version in sorted(_POST_MIGRATE_HOOKS):
        if version not in versions:
            continue
        for hook in list(_POST_MIGRATE_HOOKS[version]):
            hook(conn)
    return applied


def _record_version(conn: sqlite3.Connection, version: int) -> None:
    conn.execute("INSERT INTO schema_version (version) VALUES (?)", (version,))


def _apply_script(conn: sqlite3.Connection, version: int, path: Path) -> None:
    """执行单个脚本 + 记版本，同一事务；任何异常都回滚到执行前。"""
    sql = path.read_text(encoding="utf-8")
    # 脚本内 `PRAGMA foreign_keys=OFF` 在事务里无效，重建表前必须在事务外关外键，
    # 否则 `DROP TABLE` 父表会触发外键约束错误。
    needs_fk_off = _touches_foreign_keys(sql)
    fk_off_applied = False
    if needs_fk_off and _foreign_keys_enabled(conn):
        conn.execute("PRAGMA foreign_keys=OFF")
        fk_off_applied = True
    try:
        if conn.in_transaction:
            conn.commit()
        # `executescript` 会先提交挂起事务，所以 BEGIN 必须写在脚本文本里。
        conn.executescript(f"BEGIN IMMEDIATE;\n{sql}\n")
        _record_version(conn, version)
        conn.commit()
    except Exception as exc:
        _rollback(conn)
        raise MigrationError(
            f"迁移 {path.name} 失败，已回滚到执行前状态，可修复后重试：{exc}"
        ) from exc
    finally:
        if fk_off_applied:
            try:
                conn.execute("PRAGMA foreign_keys=ON")
            except sqlite3.Error:
                pass


def _touches_foreign_keys(sql: str) -> bool:
    lowered = sql.lower()
    return (
        "pragma foreign_keys" in lowered
        or "drop table" in lowered
        or "rename to" in lowered
    )


def _foreign_keys_enabled(conn: sqlite3.Connection) -> bool:
    row = conn.execute("PRAGMA foreign_keys").fetchone()
    return bool(row and row[0])


def _rollback(conn: sqlite3.Connection) -> None:
    if not conn.in_transaction:
        return
    try:
        conn.rollback()
    except sqlite3.Error:
        pass
