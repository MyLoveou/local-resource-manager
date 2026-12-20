"""通用文件操作（复制/硬链接/移动/重命名）。入库写盘只走此类。"""

import os
from pathlib import Path
import shutil

IMPORT_STORAGE_MODES = ("auto", "hardlink", "copy")
_import_storage_mode = "auto"


def normalize_import_storage_mode(value: object) -> str:
    """Return a supported import storage mode; unknown stored values mean auto."""
    return value if isinstance(value, str) and value in IMPORT_STORAGE_MODES else "auto"


def set_import_storage_mode(value: object) -> str:
    """Set the process-wide default selected by the persisted system setting."""
    global _import_storage_mode
    _import_storage_mode = normalize_import_storage_mode(value)
    return _import_storage_mode


def get_import_storage_mode() -> str:
    return _import_storage_mode


def _existing_ancestor(path: Path) -> Path:
    candidate = Path(path).resolve(strict=False)
    while not candidate.exists() and candidate.parent != candidate:
        candidate = candidate.parent
    return candidate


def volume_serial(path: Path) -> str | None:
    """Windows volume serial for a path's volume, or None when unavailable."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        anchor = _existing_ancestor(Path(path))
        drive = os.path.splitdrive(str(anchor.resolve()))[0]
        if not drive:
            return None
        root = drive if drive.endswith(("\\", "/")) else f"{drive}\\"
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        query = kernel.GetVolumeInformationW
        query.argtypes = [
            wintypes.LPCWSTR,
            wintypes.LPWSTR,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            ctypes.POINTER(wintypes.DWORD),
            ctypes.POINTER(wintypes.DWORD),
            wintypes.LPWSTR,
            wintypes.DWORD,
        ]
        query.restype = wintypes.BOOL
        serial = wintypes.DWORD(0)
        volume_name = ctypes.create_unicode_buffer(261)
        filesystem = ctypes.create_unicode_buffer(261)
        ok = query(
            root,
            volume_name,
            len(volume_name),
            ctypes.byref(serial),
            None,
            None,
            filesystem,
            len(filesystem),
        )
        return f"{serial.value:08X}" if ok else None
    except Exception:  # noqa: BLE001 - identity metadata is best effort
        return None


def same_volume(first: Path, second: Path) -> bool:
    """Whether two (possibly not-yet-existing) paths are on the same volume."""
    try:
        left = _existing_ancestor(Path(first))
        right = _existing_ancestor(Path(second))
        if os.name == "nt":
            left_serial, right_serial = volume_serial(left), volume_serial(right)
            if left_serial is not None and right_serial is not None:
                return left_serial == right_serial
        return os.stat(left).st_dev == os.stat(right).st_dev
    except OSError:
        return False


class FileOps:
    """磁盘写操作入口。"""

    def copy(self, src: Path, dest: Path) -> Path:
        """复制文件到目标（自动建父目录）。"""
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        return dest

    def copy_with_progress(self, src: Path, dest: Path, on_chunk=None, chunk: int = 8 << 20) -> Path:
        """分块复制并回报已写字节；用于大文件进度条。

        比 `shutil.copy2` 少了元数据复制（mtime 等），入库场景不需要。
        """
        dest.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with src.open("rb") as source, dest.open("wb") as target:
            while True:
                block = source.read(chunk)
                if not block:
                    break
                target.write(block)
                written += len(block)
                if on_chunk is not None:
                    on_chunk(written)
        return dest

    def link(self, src: Path, dest: Path) -> Path | None:
        """Try a same-volume hard link; return None on any filesystem/OS failure."""
        src, dest = Path(src), Path(dest)
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.link(src, dest)
        except (OSError, NotImplementedError):
            return None
        return dest

    def place(
        self, src: Path, dest: Path, *, mode: str = "auto", on_chunk=None
    ) -> Path:
        """Place an owned import file: hardlink when safely possible, otherwise copy."""
        src, dest = Path(src), Path(dest)
        mode = normalize_import_storage_mode(mode)
        if mode != "copy" and same_volume(src, dest):
            linked = self.link(src, dest)
            if linked is not None:
                if on_chunk is not None:
                    on_chunk(src.stat().st_size)
                return linked
        if on_chunk is None:
            return self.copy(src, dest)
        return self.copy_with_progress(src, dest, on_chunk)

    def move(self, src: Path, dest: Path) -> Path:
        """移动文件到目标（自动建父目录）。"""
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        return dest

    def remove_tree(self, path: Path) -> None:
        """删除目录树（失败入库回滚时用）。"""
        if path.exists():
            shutil.rmtree(path)

    def rename(self, src: Path, dest: Path) -> Path:
        """同盘重命名。"""
        dest.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dest)
        return dest
