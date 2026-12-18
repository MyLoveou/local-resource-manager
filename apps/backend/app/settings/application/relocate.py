"""数据目录迁移：把库与资源复制到新位置，并改写副本里的绝对路径。

在线迁移只做「复制 + 改写」：当前进程继续用旧库，重启后桌面端读取
`userData/data-location.json` 指向新目录。旧数据保持原样，确认新位置可用后
由用户自行删除——任何一步失败都只清理目标目录，不碰源数据。

目录约定（与 `system_from_store` 的默认值一致）：
`<数据目录>/library.db`、`library/`、`models/`、`ai-failures/`、`backups/`、
`downloads/`、`prompt-library.json`。

路径改写与校验在 `relocate_paths`：那边同时处理真实路径与库里存着的字面路径。
"""

from __future__ import annotations

import shutil
import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from app.settings.application.errors import SettingsError
from app.settings.application.relocate_paths import (
    assert_rewritten,
    path_mappings,
    read_system_settings,
    rewrite_paths,
)
from app.shared.log import logger
from app.shared.maintenance import finish_relocation, reserve_relocation
from app.shared.runtime_paths import library_root

DB_NAME = "library.db"
DATA_DIRS = ("library", "models", "ai-failures", "backups", "downloads")
# `.secrets.key` 必须随库迁移，否则新位置解密旧凭证会静默失败。
DATA_FILES = ("prompt-library.json", ".secrets.key")
_ACTIVE_TASKS_SQL = "SELECT COUNT(*) FROM tasks WHERE state IN ('queued', 'running')"
_ACTIVE_AI_JOBS_SQL = "SELECT COUNT(*) FROM ai_jobs WHERE status IN ('queued', 'running')"
_CHUNK = 4 * 1024 * 1024
_FREE_MARGIN = 256 * 1024 * 1024

_state_lock = threading.Lock()
_release_token: str | None = None
_state: dict[str, object] = {
    "phase": "idle",
    "copied_bytes": 0,
    "total_bytes": 0,
    "current": None,
    "message": None,
}


def relocation_status() -> dict[str, object]:
    """当前迁移进度（供前端轮询）。"""
    with _state_lock:
        return dict(_state)


def _update(**fields: object) -> None:
    with _state_lock:
        _state.update(fields)


def _add_bytes(count: int) -> None:
    with _state_lock:
        _state["copied_bytes"] = int(_state["copied_bytes"]) + count  # type: ignore[arg-type]


@dataclass
class _Plan:
    db: Path
    source_root: Path
    target_root: Path
    library: Path
    total_bytes: int
    dirs: list[tuple[Path, Path]] = field(default_factory=list)
    files: list[tuple[Path, Path]] = field(default_factory=list)

    @property
    def target_library(self) -> Path:
        return self.target_root / "library"

    @property
    def target_db(self) -> Path:
        return self.target_root / DB_NAME


def relocate_data(db_path: Path, target_dir: str | Path) -> dict[str, object]:
    """复制数据目录到 target_dir 并改写路径；返回新位置信息。"""
    if not reserve_relocation():
        raise SettingsError("已有后台写入或迁移正在进行，请等它结束", 409)
    return run_reserved_relocation(db_path, target_dir)


def run_reserved_relocation(
    db_path: Path, target_dir: str | Path, *, wait_for_switch: bool = False,
) -> dict[str, object]:
    global _release_token
    hold = False
    try:
        _update(phase="preparing", copied_bytes=0, total_bytes=0, current=None, message=None)
        try:
            result = _relocate(Path(db_path), Path(target_dir))
            if wait_for_switch:
                with _state_lock:
                    _release_token = uuid4().hex
                    result["release_token"] = _release_token
                    hold = True
            return result
        except SettingsError as exc:
            _update(phase="error", message=str(exc))
            raise
    finally:
        if not hold:
            finish_relocation()


def release_relocation(token: str) -> None:
    """Abandon the completed copy while continuing to use the source directory."""
    global _release_token
    with _state_lock:
        if _release_token is None or token != _release_token:
            raise SettingsError("迁移交接已过期", 409)
        _release_token = None
        _state["phase"] = "idle"
        finish_relocation()


def _relocate(db_path: Path, raw_target: Path) -> dict[str, object]:
    source_root = db_path.resolve().parent
    target, existed = _validate_target(source_root, raw_target)
    try:
        _assert_database(db_path)
        _assert_no_active_tasks(db_path)
        plan = _build_plan(db_path, source_root, target)
        _assert_free_space(plan)
        _update(phase="copying", total_bytes=plan.total_bytes)
        _copy_database(plan.db, plan.target_db)
        for src, dest in plan.dirs:
            _copy_entry(src, dest)
        for src, dest in plan.files:
            _copy_entry(src, dest)
        _update(phase="rewriting", copied_bytes=plan.total_bytes, current=None)
        mappings = path_mappings(
            library=plan.library,
            source_root=source_root,
            target_root=plan.target_root,
            target_library=plan.target_library,
            stored=read_system_settings(plan.db),
        )
        changed = rewrite_paths(
            plan.target_db,
            mappings,
            db_path=plan.target_db,
            library=plan.target_library,
        )
        assert_rewritten(plan.target_db, [old for old, _ in mappings], plan.target_library)
        _update(phase="done", message=str(plan.target_root), copied_bytes=plan.total_bytes)
        logger.info(
            "relocate done: %s -> %s (paths rewritten=%s)",
            source_root,
            plan.target_root,
            changed,
        )
        return {
            "data_root": str(plan.target_root),
            "db_path": str(plan.target_db),
            "library_path": str(plan.target_library),
            "copied_bytes": plan.total_bytes,
        }
    except Exception as exc:
        logger.exception("relocate failed: %s -> %s", source_root, target)
        _cleanup(target, existed)
        _update(phase="error", message=str(exc))
        if isinstance(exc, SettingsError):
            raise
        raise SettingsError(f"迁移失败：{exc}", 500) from exc


def _validate_target(source_root: Path, raw: Path) -> tuple[Path, bool]:
    text = str(raw).strip()
    if not text:
        raise SettingsError("请选择目标文件夹", 400)
    target = Path(text).expanduser()
    if not target.is_absolute():
        raise SettingsError("目标路径必须是绝对路径", 400)
    target = target.resolve()
    if (
        target == source_root
        or target.is_relative_to(source_root)
        or source_root.is_relative_to(target)
    ):
        raise SettingsError("目标目录不能与当前数据目录相同或互相包含", 400)
    existed = target.exists()
    if existed:
        if not target.is_dir():
            raise SettingsError("目标位置已存在同名文件，请换一个文件夹", 400)
        if any(target.iterdir()):
            raise SettingsError("目标目录必须为空，避免覆盖已有文件", 400)
    else:
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise SettingsError(f"无法创建目标目录：{exc}", 400) from exc
    probe = target / ".relocate-write-test"
    try:
        probe.write_bytes(b"ok")
        probe.unlink()
    except OSError as exc:
        raise SettingsError(f"目标目录不可写：{exc}", 400) from exc
    return target, existed


def _assert_database(db_path: Path) -> None:
    if not db_path.is_file() or db_path.stat().st_size <= 0:
        raise SettingsError("当前数据库不存在，无法迁移", 400)


def _assert_no_active_tasks(db_path: Path) -> None:
    """有导入/刮削/AI 任务在跑时拒绝：复制到的库与文件可能不是同一时刻的。"""
    try:
        conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise SettingsError(f"无法读取当前数据库：{exc}", 400) from exc
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        queries = {"tasks": _ACTIVE_TASKS_SQL, "ai_jobs": _ACTIVE_AI_JOBS_SQL}
        active = any(conn.execute(query).fetchone()[0] for table, query in queries.items() if table in tables)
    except sqlite3.Error as exc:
        raise SettingsError(f"无法确认后台任务已停止：{exc}", 409) from exc
    finally:
        conn.close()
    if active:
        raise SettingsError("还有进行中的任务（导入/刮削/AI），请等它们结束后再迁移", 409)


def _build_plan(db_path: Path, source_root: Path, target_root: Path) -> _Plan:
    source_library = library_root(db_path).resolve()
    if not source_library.is_relative_to(source_root):
        raise SettingsError("资源库目录不在当前数据目录内，暂不支持自动迁移", 400)
    dirs: list[tuple[Path, Path]] = []
    seen: set[Path] = set()
    for name in DATA_DIRS:
        src = source_library if name == "library" else source_root / name
        if src in seen or not src.is_dir():
            continue
        seen.add(src)
        dirs.append((src, target_root / name))
    files = [
        (source_root / name, target_root / name)
        for name in DATA_FILES
        if (source_root / name).is_file()
    ]
    total = db_path.stat().st_size
    for src, _ in dirs:
        total += _tree_size(src)
    for src, _ in files:
        total += src.stat().st_size
    return _Plan(
        db=db_path,
        source_root=source_root,
        target_root=target_root,
        library=source_library,
        total_bytes=total,
        dirs=dirs,
        files=files,
    )


def _tree_size(root: Path) -> int:
    size = 0
    for path in root.rglob("*"):
        try:
            if path.is_file():
                size += path.stat().st_size
        except OSError:
            continue
    return size


def _assert_free_space(plan: _Plan) -> None:
    try:
        free = shutil.disk_usage(plan.target_root).free
    except OSError as exc:
        raise SettingsError(f"无法读取目标磁盘可用空间：{exc}", 400) from exc
    if free < plan.total_bytes + _FREE_MARGIN:
        raise SettingsError(
            "目标磁盘空间不足：需要 "
            f"{_human(plan.total_bytes)}，可用 {_human(free)}",
            400,
        )


def _human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def _copy_database(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(f"file:{src.resolve().as_posix()}?mode=ro", uri=True)
    target = sqlite3.connect(str(dest))
    try:
        source.backup(target)
    except sqlite3.Error as exc:
        raise SettingsError(f"复制数据库失败：{exc}", 500) from exc
    finally:
        target.close()
        source.close()
    _add_bytes(src.stat().st_size)


def _copy_entry(src: Path, dest: Path) -> int:
    if src.is_file():
        return _copy_file(src, dest)
    copied = 0
    for path in src.rglob("*"):
        try:
            if not path.is_file():
                continue
        except OSError:
            continue
        copied += _copy_file(path, dest / path.relative_to(src))
    return copied


def _copy_file(src: Path, dest: Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with src.open("rb") as reader, dest.open("wb") as writer:
        while chunk := reader.read(_CHUNK):
            writer.write(chunk)
            written += len(chunk)
            _add_bytes(len(chunk))
    with _state_lock:
        _state["current"] = str(src)
    try:
        shutil.copystat(src, dest)
    except OSError:
        pass
    return written


def _cleanup(target: Path, existed: bool) -> None:
    """失败时只清理目标目录（进入前已确认为空）。"""
    if not target.exists():
        return
    for entry in target.iterdir():
        try:
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("清理迁移目标失败 %s: %s", entry, exc)
    if not existed:
        try:
            target.rmdir()
        except OSError:
            pass
