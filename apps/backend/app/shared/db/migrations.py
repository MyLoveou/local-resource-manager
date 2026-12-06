"""迁移执行器。

- `schema_version` 逐条记录已应用版本，合并分支后也能补跑中间的独立迁移
- 按文件名 `NNNN_描述.sql` 顺序执行未应用的迁移
"""
import sqlite3
import sys
from pathlib import Path

# 冻结态（PyInstaller onedir）：migrations 作为数据文件打进 sys._MEIPASS
if getattr(sys, "frozen", False):
    MIGRATIONS_DIR = Path(sys._MEIPASS) / "app" / "shared" / "db" / "migrations"
else:
    MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def migrate(conn: sqlite3.Connection) -> int:
    """应用所有版本号高于当前记录的迁移，返回本次执行的条数。"""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL PRIMARY KEY)"
    )
    applied_versions = {row[0] for row in conn.execute("SELECT version FROM schema_version")}

    applied = 0
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        version = int(path.name.split("_", 1)[0])
        if version in applied_versions:
            continue
        conn.executescript(path.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO schema_version (version) VALUES (?)", (version,))
        conn.commit()
        applied += 1
    return applied
