"""Runtime library root and stored-path conversion.

Managed files are stored as POSIX paths relative to the active library root.
Absolute paths (old library rows and external indexed files) stay absolute.
Resolution is deliberately strict: a relative row may never escape its root.
"""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath, PureWindowsPath

_library_root: Path | None = None


class LibraryPathError(ValueError):
    """A stored library path is empty, malformed, or escapes the library root."""


def set_library_root(path: Path | None) -> None:
    global _library_root
    _library_root = Path(path).resolve() if path else None


def library_root(db_path: Path) -> Path:
    if _library_root is not None:
        return _library_root
    return Path(db_path).parent / "library"


def _is_absolute_path(raw: str) -> bool:
    """Absolute on this host, including legacy POSIX-rooted rows on Windows."""
    return Path(raw).is_absolute() or PurePosixPath(raw).is_absolute()


class LibraryPaths:
    """Path mapping for one resolved library root (independent of process state)."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()

    def _resolve_relative(self, raw: str) -> Path:
        text = raw.strip()
        if not text:
            raise LibraryPathError("empty library-relative path")
        normalized = text.replace("\\", "/")
        win = PureWindowsPath(text)
        if win.drive or win.root:
            raise LibraryPathError(f"non-relative library path: {raw!r}")
        relative = PurePosixPath(normalized)
        if relative.is_absolute() or ".." in relative.parts:
            raise LibraryPathError(f"unsafe library-relative path: {raw!r}")
        parts = tuple(part for part in relative.parts if part not in ("", "."))
        if not parts:
            raise LibraryPathError(f"empty library-relative path: {raw!r}")
        try:
            candidate = (self.root / Path(*parts)).resolve(strict=False)
            candidate.relative_to(self.root)
        except (OSError, ValueError) as exc:
            raise LibraryPathError(f"path escapes library root: {raw!r}") from exc
        return candidate

    def resolve(self, stored: str | Path) -> Path:
        """Resolve a stored path. Absolute legacy/external paths pass through."""
        raw = os.fspath(stored)
        if not isinstance(raw, str) or not raw.strip():
            raise LibraryPathError("empty library path")
        if _is_absolute_path(raw):
            return Path(raw)
        return self._resolve_relative(raw)

    def resolve_text(self, stored: str | Path) -> str:
        """String form for ORM/API reads; legacy absolute spelling stays byte-for-byte."""
        raw = os.fspath(stored)
        if isinstance(raw, str) and raw.strip() and _is_absolute_path(raw):
            return raw
        return str(self.resolve(raw))

    def to_relative(self, path: str | Path) -> str:
        """Return the canonical POSIX relative path for a file under this root."""
        raw = os.fspath(path)
        if not _is_absolute_path(raw):
            raise LibraryPathError(f"expected an absolute path: {raw!r}")
        try:
            candidate = Path(raw).resolve(strict=False)
            relative = candidate.relative_to(self.root)
        except (OSError, ValueError) as exc:
            raise LibraryPathError(f"path is outside library root: {raw!r}") from exc
        if not relative.parts:
            raise LibraryPathError("library root itself is not a store-relative path")
        return relative.as_posix()

    def to_stored(self, path: str | Path) -> str:
        """Store managed paths relatively; leave external/legacy paths untouched."""
        raw = os.fspath(path)
        if not _is_absolute_path(raw):
            candidate = self._resolve_relative(raw)
            return candidate.relative_to(self.root).as_posix()
        try:
            return self.to_relative(raw)
        except LibraryPathError:
            return raw

    def variants(self, path: str | Path) -> tuple[str, ...]:
        """Stored spellings to compare against when looking a path up by equality."""
        raw = os.fspath(path)
        values = [raw]
        if _is_absolute_path(raw):
            try:
                resolved = str(Path(raw).resolve(strict=False))
                values.append(resolved)
            except OSError:
                pass
            try:
                values.append(self.to_relative(raw))
            except LibraryPathError:
                pass
        else:
            try:
                candidate = self._resolve_relative(raw)
                values.append(candidate.relative_to(self.root).as_posix())
            except LibraryPathError:
                pass
        return tuple(dict.fromkeys(values))


def _active_paths() -> LibraryPaths:
    root = _library_root
    if root is None:
        from app.shared.config import settings

        root = library_root(settings.db_path)
    return LibraryPaths(root)


def resolve_library_path(stored: str | Path) -> Path:
    """Resolve one ``files.path`` value using the active root."""
    return _active_paths().resolve(stored)


def resolve_library_path_text(stored: str | Path) -> str:
    """Resolve for ORM/API without rewriting legacy absolute strings."""
    return _active_paths().resolve_text(stored)


def to_stored_library_path(path: str | Path) -> str:
    """Canonical form to persist once a library root has been activated.

    Without an explicit startup/selection root, callers (mostly isolated tests)
    keep the historical absolute form. Reads always understand both forms.
    """
    if _library_root is None:
        return os.fspath(path)
    return LibraryPaths(_library_root).to_stored(path)


def stored_library_path_variants(path: str | Path) -> tuple[str, ...]:
    """Legacy absolute + new relative forms for path equality lookups."""
    return _active_paths().variants(path)
