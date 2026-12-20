"""Helpers for system-settings fields that describe library storage."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.shared.fs.file_ops import normalize_import_storage_mode, volume_serial


def library_extra_fields(stored: dict, library: Path) -> dict[str, Any]:
    """Read-only display fields; a missing disk is a status, never an exception."""
    serial = stored.get("library_volume_serial")
    try:
        available = library.is_dir()
    except OSError:
        available = False
    return {
        "library_available": available,
        "library_volume_serial": (
            serial.strip() if isinstance(serial, str) and serial.strip() else None
        ),
        "import_storage_mode": normalize_import_storage_mode(
            stored.get("import_storage_mode")
        ),
    }


def apply_import_storage_patch(
    stored: dict, merged: dict, incoming: dict
) -> str:
    """Record the selected placement mode and return the process default to apply."""
    requested = incoming.get("import_storage_mode")
    if requested is None:
        requested = stored.get("import_storage_mode")
    mode = normalize_import_storage_mode(requested)
    merged["import_storage_mode"] = mode
    return mode


def record_library_volume(merged: dict, library_path: str) -> None:
    """Attach the volume serial when readable; absence is not an error."""
    serial = volume_serial(Path(library_path))
    if serial is None:
        merged.pop("library_volume_serial", None)
    else:
        merged["library_volume_serial"] = serial
