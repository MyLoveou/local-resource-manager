"""监视/导入排除规则。"""

from __future__ import annotations

from pathlib import Path

from app.library.application.ingest.excludes import (
    is_excluded,
    normalize_excludes,
    set_exclude_globs,
)


def test_normalize_excludes() -> None:
    assert normalize_excludes([" **/node_modules/** ", "*.tmp", "", "*.tmp", "a\\b"]) == [
        "**/node_modules/**",
        "*.tmp",
        "a/b",
    ]


def test_is_excluded_matches_name_and_relative_path(tmp_path: Path) -> None:
    set_exclude_globs(["*.tmp", "**/node_modules/**", "secret/*.jpg"])
    try:
        assert is_excluded(tmp_path / "draft.tmp")
        assert is_excluded(tmp_path / "node_modules" / "pkg" / "index.js", tmp_path)
        assert is_excluded(tmp_path / "secret" / "a.jpg", tmp_path)
        assert not is_excluded(tmp_path / "photo.jpg", tmp_path)
    finally:
        set_exclude_globs([])
