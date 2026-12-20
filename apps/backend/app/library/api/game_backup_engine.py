"""游戏存档备份/恢复的文件层：带进度/取消的流式 zip，事务化（staging）恢复。

恢复不原地逐文件覆盖：先把备份解压到目标同父目录的临时目录/文件（同卷，rename 原子），
全部成功后才逐路径替换；任一步失败逆序回滚到恢复前状态。本模块不碰 DB/FastAPI。
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import threading
import uuid
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

logger = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024
_PREFIX = re.compile(r"^(\d+)-(.+)$")

# (phase, 已处理文件, 总文件, 已处理字节, 总字节)
ProgressFn = Callable[[str, int, int, int, int], None]


class JobCancelled(Exception):
    """用户请求取消；调用方负责清理半成品，原存档/原备份不动。"""


def _check_cancel(cancel: threading.Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise JobCancelled()


def _move(src: Path, dst: Path) -> None:
    """同卷 rename（目录/文件都用 os.replace；目标不存在时 Windows 也支持目录）。"""
    os.replace(src, dst)


def _remove_path(path: Path) -> None:
    try:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
    except FileNotFoundError:
        pass


def _failures_message(failures: list[str]) -> str:
    shown = "；".join(failures[:3])
    suffix = f"（另有 {len(failures) - 3} 个）" if len(failures) > 3 else ""
    return f"以下存档文件无法读取：{shown}{suffix}"


def _collect_backup_entries(
    paths: list[str], cancel: threading.Event | None
) -> tuple[list[tuple[Path, str, int]], list[dict], list[str]]:
    """列出要打包的文件 (源路径, zip 内名, 大小)、manifest 路径项与错误。"""
    entries: list[tuple[Path, str, int]] = []
    manifest_paths: list[dict] = []
    failures: list[str] = []
    for index, raw in enumerate(paths):
        _check_cancel(cancel)
        root = Path(raw)
        if not root.exists():
            continue
        kind = "file" if root.is_file() else "dir"
        manifest_paths.append({"index": index, "path": raw, "kind": kind})
        if kind == "file":
            try:
                size = root.stat().st_size
            except OSError as exc:
                failures.append(f"{root}: {exc}")
                continue
            entries.append((root, f"{index}-{root.name}", size))
            continue
        base = root.name or f"save-{index}"
        try:
            files = [file for file in root.rglob("*") if file.is_file()]
        except OSError as exc:
            failures.append(f"{root}: {exc}")
            continue
        for file in files:
            _check_cancel(cancel)
            try:
                size = file.stat().st_size
            except OSError as exc:
                failures.append(f"{file}: {exc}")
                continue
            entries.append((file, f"{index}-{base}/{file.relative_to(root).as_posix()}", size))
    return entries, manifest_paths, failures


def zip_paths_progress(
    paths: list[str],
    target: Path,
    *,
    resource_id: int | None = None,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
) -> int:
    """流式写 zip：按块累计字节/文件进度并检查取消；返回写入的文件数。

    zip 内命名与 manifest 结构与旧的 `_zip_paths` 保持一致（恢复引擎可读）。
    单个文件读失败会继续尝试其余文件，最后统一抛 OSError（调用方删除半成品）。
    """
    _check_cancel(cancel)
    entries, manifest_paths, failures = _collect_backup_entries(paths, cancel)
    total_files = len(entries)
    total_bytes = sum(size for _, _, size in entries)
    manifest = {
        "version": 1,
        "createdAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "resourceId": resource_id,
        "paths": manifest_paths,
    }
    written = 0
    bytes_done = 0
    if progress is not None:
        progress("scanning", 0, total_files, 0, total_bytes)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for source_path, arcname, _size in entries:
            _check_cancel(cancel)
            try:
                info = zipfile.ZipInfo.from_file(source_path, arcname)
                info.compress_type = zipfile.ZIP_DEFLATED
                with source_path.open("rb") as source, archive.open(info, "w") as destination:
                    while chunk := source.read(CHUNK_SIZE):
                        bytes_done += len(chunk)
                        _check_cancel(cancel)
                        destination.write(chunk)
                        if progress is not None:
                            progress("archiving", written, total_files, bytes_done, total_bytes)
            except JobCancelled:
                raise
            except OSError as exc:
                failures.append(f"{source_path}: {exc}")
                continue
            written += 1
            if progress is not None:
                progress("archiving", written, total_files, bytes_done, total_bytes)
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
    if failures:
        raise OSError(_failures_message(failures))
    return written


def _manifest(archive: zipfile.ZipFile, save_paths: list[str]) -> dict[int, dict]:
    try:
        raw = json.loads(archive.read("manifest.json"))
        entries = raw.get("paths")
        if isinstance(entries, list):
            return {
                int(item["index"]): item
                for item in entries
                if isinstance(item, dict) and isinstance(item.get("index"), int)
            }
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return {
        index: {"index": index, "kind": "dir" if Path(path).is_dir() else "file", "path": path}
        for index, path in enumerate(save_paths)
    }


def _safe_target(root: Path, parts: tuple[str, ...]) -> Path | None:
    if any(part in {"..", ""} or part.startswith(("/", "\\")) for part in parts):
        return None
    base = root.resolve()
    target = (base / Path(*parts)).resolve()
    try:
        target.relative_to(base)
    except ValueError:
        return None
    return target


@dataclass
class _RestorePlan:
    kind: str  # "dir"（整个根目录替换）| "file"（单文件替换）
    target: Path
    members: list[tuple[zipfile.ZipInfo, tuple[str, ...]]] = field(default_factory=list)
    stage: Path | None = None
    old: Path | None = None
    had_old: bool = False


def _norm_key(path: Path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def _within(child: Path, parent: Path) -> bool:
    try:
        c = os.path.normcase(str(child.resolve()))
        p = os.path.normcase(str(parent.resolve()))
    except OSError:
        return False
    return c == p or c.startswith(p.rstrip("\\/") + os.sep)


def _plan_restore(
    infos: list[zipfile.ZipInfo], manifest: dict[int, dict], save_paths: list[str]
) -> list[_RestorePlan]:
    plans: dict[str, _RestorePlan] = {}
    ordered: list[_RestorePlan] = []
    for info in infos:
        if info.is_dir() or info.filename == "manifest.json":
            continue
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            continue
        name = info.filename.replace("\\", "/")
        match = _PREFIX.match(name.split("/", 1)[0])
        if match is None:
            continue
        index = int(match.group(1))
        entry = manifest.get(index)
        if entry is None or index >= len(save_paths):
            continue
        root = Path(save_paths[index]).expanduser()
        relative = name.split("/")[1:]
        kind = str(entry.get("kind") or "dir")
        if kind == "dir":
            if root.is_file():
                continue
            target = _safe_target(root, tuple(relative))
            if target is None or target == root.resolve():
                continue
            parts = target.relative_to(root.resolve()).parts
            key = "dir:" + _norm_key(root.resolve())
            plan = plans.get(key)
            if plan is None:
                plan = _RestorePlan(kind="dir", target=root.resolve())
                plans[key] = plan
                ordered.append(plan)
            plan.members.append((info, tuple(parts)))
            continue
        # kind == "file"：沿用旧目标推导规则
        if not relative:
            target = root if not root.is_dir() else root / match.group(2)
        else:
            target = root if not root.is_dir() else root / Path(relative[-1]).name
        target = Path(os.path.abspath(str(target)))
        key = "file:" + _norm_key(target)
        plan = plans.get(key)
        if plan is None:
            plan = _RestorePlan(kind="file", target=target)
            plans[key] = plan
            ordered.append(plan)
        plan.members.append((info, ()))
    return ordered


def _assert_no_overlap(plans: list[_RestorePlan]) -> None:
    for index, plan in enumerate(plans):
        if plan.kind != "dir":
            continue
        if plan.target == plan.target.parent:
            raise ValueError("不能替换磁盘根目录")
        for other_index, other in enumerate(plans):
            if index == other_index:
                continue
            if _within(other.target, plan.target) or _within(plan.target, other.target):
                raise ValueError("存档路径互相重叠，无法安全恢复")


def _pick_sibling(parent: Path, name: str, tag: str, tx: str) -> Path:
    candidate = parent / f".{name}.restore-{tag}-{tx}"
    counter = 0
    while candidate.exists() or candidate.is_symlink():
        counter += 1
        candidate = parent / f".{name}.restore-{tag}-{tx}-{counter}"
    return candidate


def _rollback(committed: list[_RestorePlan]) -> list[str]:
    errors: list[str] = []
    for plan in reversed(committed):
        try:
            if plan.target.exists() or plan.target.is_symlink():
                _remove_path(plan.target)
            if plan.had_old and plan.old is not None and (
                plan.old.exists() or plan.old.is_symlink()
            ):
                _move(plan.old, plan.target)
        except OSError as exc:
            errors.append(f"{plan.target}: {exc}")
    return errors


def _discard_old(plan: _RestorePlan) -> None:
    if plan.old is None:
        return
    try:
        if plan.old.exists() or plan.old.is_symlink():
            _remove_path(plan.old)
    except OSError as exc:  # 旧副本清理失败不影响已成功的新存档
        logger.warning("恢复后清理旧存档副本失败 %s：%s", plan.old, exc)


def restore_archive_staged(
    archive_path: Path,
    save_paths: list[str],
    *,
    max_files: int,
    max_bytes: int,
    progress: ProgressFn | None = None,
    cancel: threading.Event | None = None,
) -> int:
    """事务化恢复：staging 全部成功后替换；失败/取消回滚或清理，返回恢复文件数。"""

    def report(phase: str, files_done: int, files_total: int, bytes_done: int, bytes_total: int) -> None:
        if progress is not None:
            progress(phase, files_done, files_total, bytes_done, bytes_total)

    tx = uuid.uuid4().hex[:12]
    restored = 0
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        if len(infos) > max_files:
            raise ValueError("备份文件数量过多")
        if sum(info.file_size for info in infos) > max_bytes:
            raise ValueError("备份解压后超过 2 GB")
        plans = _plan_restore(infos, _manifest(archive, save_paths), save_paths)
        if not plans:
            return 0
        _assert_no_overlap(plans)
        members = [(plan, info, parts) for plan in plans for info, parts in plan.members]
        total_files = len(members)
        total_bytes = sum(info.file_size for _, info, _ in members)
        report("extracting", 0, total_files, 0, total_bytes)
        for plan in plans:
            plan.target.parent.mkdir(parents=True, exist_ok=True)
            plan.stage = _pick_sibling(plan.target.parent, plan.target.name, "stage", tx)
            plan.old = _pick_sibling(plan.target.parent, plan.target.name, "old", tx)
            if plan.kind == "dir":
                plan.stage.mkdir(parents=True, exist_ok=False)
        try:
            bytes_done = 0
            for plan, info, parts in members:
                _check_cancel(cancel)
                destination = plan.stage.joinpath(*parts) if plan.kind == "dir" else plan.stage
                assert destination is not None
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, destination.open("wb") as sink:
                    while chunk := source.read(CHUNK_SIZE):
                        bytes_done += len(chunk)
                        if bytes_done > max_bytes:
                            raise ValueError("备份解压后超过 2 GB")
                        _check_cancel(cancel)
                        sink.write(chunk)
                        report("extracting", restored, total_files, bytes_done, total_bytes)
                restored += 1
                report("extracting", restored, total_files, bytes_done, total_bytes)
            _check_cancel(cancel)
            report("replacing", restored, total_files, bytes_done, total_bytes)
            committed: list[_RestorePlan] = []
            try:
                for plan in plans:
                    assert plan.stage is not None and plan.old is not None
                    plan.had_old = plan.target.exists() or plan.target.is_symlink()
                    if plan.had_old:
                        _move(plan.target, plan.old)
                    try:
                        _move(plan.stage, plan.target)
                    except OSError as exc:
                        if plan.had_old:
                            try:
                                _move(plan.old, plan.target)
                            except OSError as undo_exc:
                                raise OSError(
                                    f"{exc}；原存档暂存于 {plan.old}，还原失败：{undo_exc}"
                                ) from exc
                        raise
                    committed.append(plan)
            except Exception as exc:
                report("rolling-back", restored, total_files, bytes_done, total_bytes)
                errors = _rollback(committed)
                if errors:
                    raise OSError(
                        f"回滚不完整：{exc}；回滚错误：{'；'.join(errors)}"
                    ) from exc
                raise OSError(f"已还原原存档：{exc}") from exc
            for plan in committed:
                _discard_old(plan)
            report("done", restored, total_files, bytes_done, total_bytes)
            return restored
        finally:
            for plan in plans:
                if plan.stage is not None and (plan.stage.exists() or plan.stage.is_symlink()):
                    try:
                        _remove_path(plan.stage)
                    except OSError:
                        logger.warning("清理恢复暂存区失败 %s", plan.stage, exc_info=True)
