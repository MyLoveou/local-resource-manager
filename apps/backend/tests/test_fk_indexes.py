"""外键最左索引：全库枚举后缺口必须为空（计算式断言，不绑定具体索引名）。

覆盖规则按 SQLite 对 FK 校验的真实要求：
1. 只有「索引列前缀 == 外键子列（按 FK 定义顺序）」才算覆盖，复合索引首列不是外键列就不算；
2. 部分索引（partial index）不能用于 FK 校验，不算覆盖；
3. 单列 INTEGER PRIMARY KEY 是 rowid 别名，等值查找走 `SEARCH ... USING INTEGER PRIMARY KEY`，
   天生覆盖，不再重复建普通索引（重复只会多一棵 B 树、放大写入）。

断言对象是「枚举结果」，不是迁移脚本里写死的索引清单——加/改索引后仍能独立发现缺口。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.shared.db.db import _apply_sqlite_pragmas
from app.shared.db.migrations import migrate


def _index_columns(conn: sqlite3.Connection, index: str) -> list[str]:
    return [row[2] for row in conn.execute(f'PRAGMA index_info("{index}")') if row[2]]


def _rowid_alias_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    """单列 INTEGER PRIMARY KEY 且非 WITHOUT ROWID 的表，其主键列就是 rowid 别名。"""
    info = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    pk = [(row[1], (row[2] or "").upper()) for row in info if row[5]]
    if len(pk) != 1 or pk[0][1] != "INTEGER":
        return set()
    ddl = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    if ddl and "WITHOUT ROWID" in (ddl[0] or "").upper():
        return set()
    return {pk[0][0]}


def fk_index_gaps(conn: sqlite3.Connection) -> list[tuple[str, list[str]]]:
    """返回仍缺最左索引的外键子列：[(table, [child_col, ...]), ...]。"""
    tables = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' AND sql NOT LIKE 'CREATE VIRTUAL%'"
        )
    ]
    gaps: list[tuple[str, list[str]]] = []
    for table in tables:
        fks: dict[int, list[tuple[int, str]]] = {}
        for row in conn.execute(f'PRAGMA foreign_key_list("{table}")'):
            fks.setdefault(row[0], []).append((row[1], row[3]))

        indexes: list[list[str]] = []
        for row in conn.execute(f'PRAGMA index_list("{table}")'):
            if row[4]:  # partial
                continue
            indexes.append(_index_columns(conn, row[1]))
        rowid_columns = _rowid_alias_columns(conn, table)

        for fk_id in sorted(fks):
            child_columns = [column for _, column in sorted(fks[fk_id])]
            if any(index[: len(child_columns)] == child_columns for index in indexes):
                continue
            if len(child_columns) == 1 and child_columns[0] in rowid_columns:
                continue
            gaps.append((table, child_columns))
    return gaps


def _plan(conn: sqlite3.Connection, sql: str) -> str:
    return " ".join(str(row[3]) for row in conn.execute(f"EXPLAIN QUERY PLAN {sql}"))


class FkIndexMigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "library.db"
        conn = sqlite3.connect(self.path)
        try:
            _apply_sqlite_pragmas(conn)
            migrate(conn)
        finally:
            conn.close()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        _apply_sqlite_pragmas(conn)
        return conn

    def test_full_enumeration_has_no_gap(self) -> None:
        """全库 foreign_key_list × index_list 枚举后，缺口必须是空集。"""
        conn = self._connect()
        try:
            self.assertEqual(fk_index_gaps(conn), [])
        finally:
            conn.close()

    def test_ai_index_version_attributes_resource_id_uses_index(self) -> None:
        """04-H4 量化点：PK=(version_id, resource_id, feature) 不能充当 resource_id 最左索引。"""
        conn = self._connect()
        try:
            plan = _plan(conn, "SELECT 1 FROM ai_index_version_attributes WHERE resource_id = 1")
            self.assertNotIn("SCAN", plan, plan)
            self.assertIn("USING", plan, plan)
            # 级联删除时 SQLite 用的就是按外键子列等值查找这条路径
            plan_del = _plan(conn, "DELETE FROM resources WHERE id = 1")
            self.assertNotIn("SCAN ai_index_version_attributes", plan_del, plan_del)
        finally:
            conn.close()

    def test_representative_fk_lookups_do_not_scan(self) -> None:
        conn = self._connect()
        try:
            for table, column in (
                ("resource_tags", "tag_id"),
                ("novel_rule_hits", "rule_id"),
                ("ai_index_version_hashes", "resource_id"),
                ("ai_index_version_vectors", "resource_id"),
                ("consumption_events", "resource_id"),
                ("timeline_notes", "saved_view_id"),
                ("episodes", "cover_file_id"),
                ("ai_search_feedback", "resource_id"),
            ):
                plan = _plan(conn, f"SELECT 1 FROM {table} WHERE {column} = 1")
                self.assertIn("USING", plan, f"{table}.{column} 仍在全表扫描：{plan}")
                self.assertNotIn("SCAN", plan, f"{table}.{column} 仍在全表扫描：{plan}")
        finally:
            conn.close()

    def test_rowid_alias_fk_uses_primary_key(self) -> None:
        """rule 3 的证据：rowid 别名列走 INTEGER PRIMARY KEY，不需要普通索引。"""
        conn = self._connect()
        try:
            for table, column in (
                ("ai_vectors", "resource_id"),
                ("ai_documents", "resource_id"),
                ("comic_progress", "resource_id"),
                ("novel_progress", "resource_id"),
                ("person_profiles", "person_id"),
                ("playback_progress", "file_id"),
                ("ai_subtitle_sources", "track_id"),
                ("ai_hashes", "resource_id"),
            ):
                plan = _plan(conn, f"SELECT 1 FROM {table} WHERE {column} = 1")
                self.assertIn("INTEGER PRIMARY KEY", plan, f"{table}.{column}: {plan}")
                self.assertNotIn("SCAN", plan, f"{table}.{column}: {plan}")
        finally:
            conn.close()

    def test_migration_replay_is_idempotent(self) -> None:
        conn = self._connect()
        try:
            self.assertEqual(migrate(conn), 0)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
