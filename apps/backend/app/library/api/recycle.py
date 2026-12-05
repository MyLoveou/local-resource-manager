"""把作品包内的文件移入系统回收站（Windows），失败时退回直接删除。"""

from __future__ import annotations

import ctypes
import os
import sys
from ctypes import wintypes
from pathlib import Path

from app.shared.log import logger


def _recycle_enabled() -> bool:
    """测试或排查时可用 SM_RECYCLE_FILES=0 关闭壳回收站，改走直接删除。"""
    return os.environ.get('SM_RECYCLE_FILES', '1') != '0'


def _package_file(path: Path, package_root: Path) -> bool:
    try:
        path.resolve().relative_to(package_root.resolve())
    except (OSError, ValueError):
        return False
    return True


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ('hwnd', wintypes.HWND),
        ('wFunc', wintypes.UINT),
        ('pFrom', wintypes.LPCWSTR),
        ('pTo', wintypes.LPCWSTR),
        ('fFlags', ctypes.c_ushort),
        ('fAnyOperationsAborted', wintypes.BOOL),
        ('hNameMappings', ctypes.c_void_p),
        ('lpszProgressTitle', wintypes.LPCWSTR),
    ]


def _to_recycle_bin(path: Path) -> bool:
    if sys.platform != 'win32' or not _recycle_enabled():
        return False
    operation = _SHFILEOPSTRUCTW()
    operation.wFunc = 3  # FO_DELETE
    operation.pFrom = str(path.resolve()) + '\0'
    operation.fFlags = 0x0004 | 0x0010 | 0x0040  # ALLOWUNDO | NOCONFIRMATION | SILENT
    result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))
    return result == 0 and not path.exists()


def recycle_package_files(paths: set[Path], package_root: Path) -> None:
    """提交后把库内文件移入回收站；不在包内或回收失败时退回删除。"""
    for path in paths:
        try:
            if not _package_file(path, package_root) or not path.is_file():
                continue
            if _to_recycle_bin(path):
                continue
            path.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning('回收剧集文件失败 %s: %s', path, exc)
