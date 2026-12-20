"""监视/导入排除规则：相对路径 glob（如 `**/node_modules/**`）。"""

from __future__ import annotations

import fnmatch
from pathlib import Path, PurePosixPath

_EXCLUDES: tuple[str, ...] = ()


def normalize_excludes(raw: list[str] | tuple[str, ...] | None) -> list[str]:
    """去空、去重、统一分隔符；非法模式直接忽略。"""
    out: list[str] = []
    seen: set[str] = set()
    for item in raw or []:
        text = str(item).strip().replace("\\", "/").lstrip("/")
        if not text or len(text) > 240:
            continue
        if "\x00" in text or text in seen:
            continue
        seen.add(text)
        out.append(text)
    return out[:200]


def set_exclude_globs(patterns: list[str] | tuple[str, ...] | None) -> None:
    global _EXCLUDES
    _EXCLUDES = tuple(normalize_excludes(list(patterns or [])))


def exclude_globs() -> tuple[str, ...]:
    return _EXCLUDES


def is_excluded(path: Path, root: Path | None = None) -> bool:
    """按文件名或相对路径匹配排除规则。"""
    if not _EXCLUDES:
        return False
    name = path.name
    candidates = [name, path.as_posix()]
    if root is not None:
        try:
            candidates.append(PurePosixPath(path.relative_to(root)).as_posix())
        except ValueError:
            pass
    return any(fnmatch.fnmatchcase(candidate, pattern) for candidate in candidates for pattern in _EXCLUDES)
