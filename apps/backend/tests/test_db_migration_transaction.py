"""迁移执行器：脚本 + 版本号同事务（失败整体回滚、可重试），升级前自动快照。"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.shared.config import settings
from app.shared.db.db import _apply_sqlite_pragmas, ensure_db
from app.shared.db.migrations import (
    MIGRATIONS_DIR,
    MigrationError,
    migrate,
    pending_versions,
)


class MigrationAtomicityTests(unittest.TestCase):
    def test_failed_script_rolls_back_and_retry_succeeds(self) -> None:
        """脚本中途失败：前半段 ALTER 也要回滚；修好后重试不再 duplicate column。"""
        with tempfile.TemporaryDirectory() as tmp, sqlite3.connect(":memory:") as conn:
            conn.row_factory = sqlite3.Row
            directory = Path(tmp)
            (directory / "0001_base.sql").write_text("CREATE TABLE t(id INTEGER)")
            (directory / "0002_add_column.sql").write_text(
                "ALTER TABLE t ADD COLUMN b TEXT;\n"
                "CREATE TABLE broken AS SELECT * FROM missing_table;"
            )
            with patch("app.shared.db.migrations.MIGRATIONS_DIR", directory):
                with self.assertRaises(MigrationError) as caught:
                    migrate(conn)
                self.assertIn("0002_add_column.sql", str(caught.exception))
                self.assertIn("已回滚", str(caught.exception))
                self.assertFalse(conn.in_transaction)

            columns = {row["name"] for row in conn.execute("PRAGMA table_info(t)")}
            self.assertEqual(columns, {"id"})  # 部分生效的 ALTER 已回滚
            self.assertEqual(
                [row[0] for row in conn.execute("SELECT version FROM schema_version")],
                [1],
            )

            # 修复同一脚本（首条语句仍是那次 ALTER）：若上次残留，重试会 duplicate column
            (directory / "0002_add_column.sql").write_text(
                "ALTER TABLE t ADD COLUMN b TEXT;\nCREATE TABLE fixed(x INTEGER);"
            )
            with patch("app.shared.db.migrations.MIGRATIONS_DIR", directory):
                self.assertEqual(migrate(conn), 1)
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(t)")}
            self.assertEqual(columns, {"id", "b"})
            self.assertEqual(
                [row[0] for row in conn.execute("SELECT version FROM schema_version")],
                [1, 2],
            )

    def test_version_write_failure_rolls_back_script(self) -> None:
        """脚本成功但版本号写入失败（如磁盘错误）：脚本同样回滚，库不变。"""
        with tempfile.TemporaryDirectory() as tmp, sqlite3.connect(":memory:") as conn:
            directory = Path(tmp)
            (directory / "0001_base.sql").write_text("CREATE TABLE t(id INTEGER)")
            (directory / "0002_second.sql").write_text("CREATE TABLE u(id INTEGER)")
            from app.shared.db import migrations as migrations_module

            real_record = migrations_module._record_version

            def _fail_on_second(conn: sqlite3.Connection, version: int) -> None:
                if version == 2:
                    raise sqlite3.OperationalError("disk I/O error")
                real_record(conn, version)

            with patch("app.shared.db.migrations.MIGRATIONS_DIR", directory):
                with patch(
                    "app.shared.db.migrations._record_version",
                    side_effect=_fail_on_second,
                ):
                    with self.assertRaises(MigrationError):
                        migrate(conn)

            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            self.assertNotIn("u", tables)  # 脚本与版本号同事务
            self.assertIn("t", tables)
            self.assertEqual(
                [row[0] for row in conn.execute("SELECT version FROM schema_version")],
                [1],
            )

    def test_rebuild_script_rolls_back_with_foreign_keys_on(self) -> None:
        """重建表脚本（DROP/RENAME）失败时，父表数据与子表外键关系一起回滚。"""
        with tempfile.TemporaryDirectory() as tmp, sqlite3.connect(":memory:") as conn:
            _apply_sqlite_pragmas(conn)  # foreign_keys=ON
            conn.executescript(
                "CREATE TABLE parent(id INTEGER PRIMARY KEY);\n"
                "CREATE TABLE child(id INTEGER PRIMARY KEY, pid INTEGER REFERENCES parent(id));\n"
                "INSERT INTO parent(id) VALUES(1),(2);\n"
                "INSERT INTO child(id, pid) VALUES(10, 1);\n"
            )
            conn.commit()
            directory = Path(tmp)
            (directory / "0001_rebuild.sql").write_text(
                "PRAGMA foreign_keys=OFF;\n"
                "CREATE TABLE parent_new(id INTEGER PRIMARY KEY);\n"
                "INSERT INTO parent_new(id) SELECT id FROM parent;\n"
                "DROP TABLE parent;\n"
                "ALTER TABLE parent_new RENAME TO parent;\n"
                "SELECT * FROM missing_after_rebuild;\n"
                "PRAGMA foreign_keys=ON;\n"
            )
            with patch("app.shared.db.migrations.MIGRATIONS_DIR", directory):
                with self.assertRaises(MigrationError):
                    migrate(conn)

            self.assertEqual(
                [row[0] for row in conn.execute("SELECT id FROM parent ORDER BY id")],
                [1, 2],
            )
            self.assertEqual(
                [row[0] for row in conn.execute("SELECT pid FROM child")], [1]
            )
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(
                [row[0] for row in conn.execute("SELECT version FROM schema_version")],
                [],
            )
            # 外键开关恢复，且事务已结束
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertFalse(conn.in_transaction)

    def test_full_migration_set_applies_once(self) -> None:
        """全部真实脚本在空库上一次性提交成功，二次执行为 0。"""
        scripts = {p.name for p in MIGRATIONS_DIR.glob("*.sql")}
        expected = len(scripts)
        # 版本号 0001..0087（0056 历史上被合并删除）
        self.assertGreaterEqual(expected, 80)
        self.assertIn("0077_category_privacy.sql", scripts)
        self.assertIn("0078_fk_leftmost_indexes.sql", scripts)
        self.assertIn("0079_ai_scan_state.sql", scripts)
        self.assertIn("0080_fk_leftmost_indexes_2.sql", scripts)
        self.assertIn("0081_game_sessions_open_unique.sql", scripts)
        self.assertIn("0082_comic_reading_depth.sql", scripts)
        self.assertIn("0083_resource_listing_keyset_indexes.sql", scripts)
        self.assertIn("0084_bookmark_folder_manual.sql", scripts)
        self.assertIn("0085_audio_organization.sql", scripts)
        self.assertIn("0086_creators_and_credits.sql", scripts)
        self.assertIn("0087_audio_images.sql", scripts)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "library.db"
            conn = sqlite3.connect(path)
            try:
                _apply_sqlite_pragmas(conn)
                self.assertEqual(migrate(conn), expected)
                self.assertEqual(migrate(conn), 0)
                self.assertEqual(pending_versions(conn), [])
                self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(
                    conn.execute("PRAGMA integrity_check").fetchone()[0], "ok"
                )
            finally:
                conn.close()

    def test_game_sessions_open_unique_dedupes_existing_rows(self) -> None:
        """M5：老库上的重复开放会话先被关闭，再建部分唯一索引并拒绝新的重复行。"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "library.db"
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            try:
                _apply_sqlite_pragmas(conn)
                migrate(conn)
                # 退回到 0081 之前，并人为制造同一资源的两条 ended_at IS NULL 会话
                conn.execute("DROP INDEX uq_game_sessions_open_resource")
                conn.execute("DELETE FROM schema_version WHERE version = 81")
                conn.execute(
                    "INSERT INTO resources(id, type, title) VALUES (1, 'game', 'g')"
                )
                conn.execute(
                    "INSERT INTO game_sessions"
                    " (id, resource_id, started_at, last_seen_at, ended_at, duration_seconds, source)"
                    " VALUES (1, 1, '2026-01-01T00:00:00+00:00', '2026-01-01T00:10:00+00:00',"
                    "         NULL, 0, 'manual')"
                )
                conn.execute(
                    "INSERT INTO game_sessions"
                    " (id, resource_id, started_at, last_seen_at, ended_at, duration_seconds, source)"
                    " VALUES (2, 1, '2026-01-01T00:05:00+00:00', '2026-01-01T00:20:00+00:00',"
                    "         NULL, 0, 'manual')"
                )
                conn.commit()

                self.assertEqual(migrate(conn), 1)
                rows = conn.execute(
                    "SELECT id, ended_at, duration_seconds FROM game_sessions ORDER BY id"
                ).fetchall()
                self.assertEqual(rows[0]["ended_at"], "2026-01-01T00:10:00+00:00")
                self.assertEqual(rows[0]["duration_seconds"], 600)
                self.assertIsNone(rows[1]["ended_at"])

                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO game_sessions"
                        " (resource_id, started_at, last_seen_at, ended_at, duration_seconds, source)"
                        " VALUES (1, '2026-01-01T00:30:00+00:00',"
                        "         '2026-01-01T00:30:00+00:00', NULL, 0, 'launch')"
                    )
                conn.rollback()
                index = conn.execute(
                    "SELECT name, \"unique\" FROM pragma_index_list('game_sessions')"
                ).fetchall()
                self.assertIn(
                    ("uq_game_sessions_open_resource", 1),
                    {(row["name"], row["unique"]) for row in index},
                )
            finally:
                conn.close()


class StartupSnapshotTests(unittest.TestCase):
    def _migrated_db(self, root: Path) -> Path:
        path = root / "library.db"
        conn = sqlite3.connect(path)
        try:
            _apply_sqlite_pragmas(conn)
            migrate(conn)
        finally:
            conn.close()
        return path

    def _make_pending(self, path: Path) -> None:
        """构造"待重放 0077"：删版本号并把该迁移加的列删掉。"""
        conn = sqlite3.connect(path)
        try:
            conn.execute("ALTER TABLE categories DROP COLUMN private")
            conn.execute("DELETE FROM schema_version WHERE version = 77")
            conn.commit()
        finally:
            conn.close()

    def test_upgrade_of_existing_db_takes_snapshot_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = self._migrated_db(root)
            self._make_pending(db_path)

            with patch.object(settings, "db_path", db_path):
                self.assertFalse(ensure_db())  # 既有库：只补跑迁移

            backups = sorted((root / "backups").glob("library-*.db"))
            self.assertEqual(len(backups), 1)
            total = len(list(MIGRATIONS_DIR.glob("*.sql")))
            snapshot = sqlite3.connect(backups[0])
            try:
                self.assertEqual(
                    snapshot.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0],
                    total - 1,  # 快照是"补跑前"的状态：0077 尚未应用
                )
            finally:
                snapshot.close()

            conn = sqlite3.connect(db_path)
            try:
                self.assertEqual(
                    [
                        row[0]
                        for row in conn.execute(
                            "SELECT version FROM schema_version WHERE version = 77"
                        )
                    ],
                    [77],
                )
                columns = {row[1] for row in conn.execute("PRAGMA table_info(categories)")}
                self.assertIn("private", columns)
            finally:
                conn.close()

    def test_snapshot_failure_refuses_migration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = self._migrated_db(root)
            self._make_pending(db_path)

            with patch.object(settings, "db_path", db_path), patch(
                "app.settings.application.service.backup_database",
                side_effect=OSError("disk full"),
            ):
                with self.assertRaises(MigrationError) as caught:
                    ensure_db()
            self.assertIn("快照失败", str(caught.exception))
            self.assertIn("disk full", str(caught.exception))
            self.assertFalse((root / "backups").exists())

            conn = sqlite3.connect(db_path)
            try:
                # 迁移未执行：版本号仍是"删掉 0077 后的最高版本"，列仍是删掉的状态
                expected_max = max(
                    int(p.name.split("_", 1)[0])
                    for p in MIGRATIONS_DIR.glob("*.sql")
                    if int(p.name.split("_", 1)[0]) != 77
                )
                self.assertEqual(
                    conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0],
                    expected_max,
                )
                columns = {row[1] for row in conn.execute("PRAGMA table_info(categories)")}
                self.assertNotIn("private", columns)
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
