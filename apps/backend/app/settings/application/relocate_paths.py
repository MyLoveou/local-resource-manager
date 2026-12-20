"""路径改写：把迁移后数据库里的旧绝对路径换成新前缀。

单独成文件的原因：这里同时要处理「解析后的真实路径」和「库里原样存储的字面
路径」。数据目录经过 junction/符号链接时两者不同，只按一种匹配会漏改，迁移
完成后文件就会指向旧盘。改写后还要断言没有残留，宁可失败也不交付死路径。
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.settings.application.errors import SettingsError
from app.settings.domain.constants import KEY_SYSTEM

_PATH_COLUMNS = (
    ("files", "path"),
    ("ai_vectors", "source_path"),
    ("ai_index_version_vectors", "source_path"),
    ("ai_index_stage_vectors", "source_path"),
    ("download_tasks", "save_path"),
)
_TARGET_SUBDIRS = (
    ("library_path", "library"),
    ("db_path", None),
    ("download_dir", "downloads"),
    ("backup_dir", "backups"),
    ("log_dir", "logs"),
)


def read_system_settings(db_path: Path) -> dict[str, object]:
    """读当前库的 system.settings，用来把「库中原样存储的旧路径」也纳入改写。"""
    try:
        conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return {}
    try:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?", (KEY_SYSTEM,)
        ).fetchone()
    except sqlite3.Error:
        return {}
    finally:
        conn.close()
    if not row or not row[0]:
        return {}
    try:
        parsed = json.loads(row[0])
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def path_mappings(
    *,
    library: Path,
    source_root: Path,
    target_root: Path,
    target_library: Path,
    stored: dict[str, object],
) -> list[tuple[Path, Path]]:
    """旧前缀 → 新前缀；具体目录在前，数据根在后。"""
    mappings: list[tuple[Path, Path]] = [(library, target_library)]
    seen = {library, source_root}
    for key, sub in _TARGET_SUBDIRS:
        raw = stored.get(key)
        if not isinstance(raw, str) or not raw.strip():
            continue
        old = Path(raw.strip())
        if key == "db_path":
            old = old.parent
            dest = target_root
        elif sub:
            dest = target_root / sub
        else:
            dest = target_root
        if old in seen or not _inside_data(old, source_root, library):
            # 自定义到数据目录外的备份/下载目录不动：迁移只搬数据目录本身
            continue
        seen.add(old)
        mappings.append((old, dest))
    mappings.append((source_root, target_root))
    return mappings


def _inside_data(path: Path, source_root: Path, library: Path) -> bool:
    """库里存的字面路径是否指向当前数据目录（含 junction 的两种写法）。"""
    if _under(path, source_root) or _under(path, library):
        return True
    try:
        resolved = path.resolve()
    except OSError:
        return False
    return _under(resolved, source_root) or _under(resolved, library)


def _under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def rewrite_paths(
    db: Path,
    mappings: list[tuple[Path, Path]],
    *,
    db_path: Path,
    library: Path,
) -> int:
    """改写副本库里的文件/向量/下载路径与 system.settings，返回改动条数。"""
    conn = sqlite3.connect(str(db))
    try:
        changed = 0
        for table, column in _PATH_COLUMNS:
            changed += _rewrite_column(conn, table, column, mappings)
        changed += _rewrite_settings(conn, mappings, db_path=db_path, library=library)
        conn.commit()
        check = conn.execute("PRAGMA integrity_check").fetchone()
        if not check or check[0] != "ok":
            raise SettingsError("迁移后的数据库完整性检查未通过", 500)
    finally:
        conn.close()
    return changed


def _rewrite_column(
    conn: sqlite3.Connection,
    table: str,
    column: str,
    mappings: list[tuple[Path, Path]],
) -> int:
    try:
        rows = conn.execute(
            f"SELECT rowid, {column} FROM {table} WHERE {column} IS NOT NULL"
        ).fetchall()
    except sqlite3.Error:
        return 0
    updates: list[tuple[str, int]] = []
    for rowid, value in rows:
        if not isinstance(value, str) or not value.strip():
            continue
        mapped = _remap(value, mappings)
        if mapped and mapped != value:
            updates.append((mapped, int(rowid)))
    if updates:
        conn.executemany(f"UPDATE {table} SET {column} = ? WHERE rowid = ?", updates)
    return len(updates)


def _remap(value: str, mappings: list[tuple[Path, Path]]) -> str | None:
    path = Path(value)
    for old, new in mappings:
        try:
            relative = path.relative_to(old)
        except ValueError:
            continue
        return str(new / relative)
    return None


def _rewrite_settings(
    conn: sqlite3.Connection,
    mappings: list[tuple[Path, Path]],
    *,
    db_path: Path,
    library: Path,
) -> int:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (KEY_SYSTEM,)).fetchone()
    data: dict[str, object] = {}
    if row and row[0]:
        try:
            parsed = json.loads(row[0])
        except ValueError:
            parsed = {}
        if isinstance(parsed, dict):
            data = parsed
    changed = 0
    for key, value in list(data.items()):
        if isinstance(value, str) and value.strip():
            mapped = _remap(value, mappings)
            if mapped and mapped != value:
                data[key] = mapped
                changed += 1
    data["db_path"] = str(db_path)
    data["library_path"] = str(library)
    raw = json.dumps(data, ensure_ascii=False)
    if not row:
        conn.execute("INSERT INTO settings (key, value) VALUES (?, ?)", (KEY_SYSTEM, raw))
        changed += 1
    elif row[0] != raw:
        conn.execute("UPDATE settings SET value = ? WHERE key = ?", (raw, KEY_SYSTEM))
        changed += 1
    return changed


def assert_rewritten(db: Path, old_roots: list[Path], new_library: Path) -> None:
    """改写后仍有文件指向旧目录 → 迁移会留下一堆死路径，宁可失败。"""
    conn = sqlite3.connect(str(db))
    try:
        rows = conn.execute("SELECT path FROM files WHERE path IS NOT NULL").fetchall()
    finally:
        conn.close()
    remaining = 0
    for (value,) in rows:
        if not isinstance(value, str) or not value.strip():
            continue
        path = Path(value)
        if _under(path, new_library):
            continue
        if any(_under(path, old) for old in old_roots):
            remaining += 1
    if remaining:
        raise SettingsError(
            f"有 {remaining} 条文件路径未能改写（数据目录可能经过符号链接），已取消迁移",
            500,
        )
