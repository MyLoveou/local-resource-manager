"""从本机浏览器直接读取书签，避免先导出文件再导入。"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Iterator

CHROME_FAMILY: tuple[tuple[str, str, str], ...] = (
    ('chrome', 'Chrome', os.path.join('Google', 'Chrome', 'User Data')),
    ('edge', 'Edge', os.path.join('Microsoft', 'Edge', 'User Data')),
    ('brave', 'Brave', os.path.join('BraveSoftware', 'Brave-Browser', 'User Data')),
    ('vivaldi', 'Vivaldi', os.path.join('Vivaldi', 'User Data')),
    ('opera', 'Opera', os.path.join('Opera Software', 'Opera Stable')),
    ('opera-gx', 'Opera GX', os.path.join('Opera Software', 'Opera GX Stable')),
    ('chromium', 'Chromium', os.path.join('Chromium', 'User Data')),
)


def _local_appdata() -> Path | None:
    value = os.environ.get('LOCALAPPDATA')
    return Path(value) if value else None


def _roaming() -> Path | None:
    value = os.environ.get('APPDATA')
    return Path(value) if value else None


def _walk(
    node: dict[str, Any], folder: str = '', used_paths: set[str] | None = None
) -> Iterator[dict[str, Any]]:
    """Yield URL nodes with a unique folder path.

    Browsers allow sibling folders with the same name (and Chrome has several
    roots that we flatten; two roots can contain a same-named folder). Folder
    paths are the storage key here, so disambiguate collisions with " (2)".
    """
    if used_paths is None:
        used_paths = set()
    if node.get('type') == 'url' and node.get('url'):
        yield {'url': str(node['url']), 'title': str(node.get('name') or ''), 'folder': folder}
    for child in node.get('children') or []:
        if not isinstance(child, dict):
            continue
        child_folder = folder
        if child.get('type') == 'folder':
            name = str(child.get('name') or '').strip().replace('/', '／')
            if name:
                base = f'{folder}/{name}' if folder else name
                child_folder = base
                suffix = 2
                while child_folder in used_paths:
                    child_folder = f'{base} ({suffix})'
                    suffix += 1
                used_paths.add(child_folder)
        yield from _walk(child, child_folder, used_paths)


def _chrome_entries(path: Path, icons: dict[str, bytes] | None = None) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding='utf-8'))
    rows: list[dict[str, Any]] = []
    used_paths: set[str] = set()
    for root_name, root in (data.get('roots') or {}).items():
        if isinstance(root, dict):
            for row in _walk(root, '', used_paths):
                if icons:
                    row['icon'] = icons.get(row['url'])
                rows.append(row)
    return rows


def _chromium_icons(profile_dir: Path) -> dict[str, bytes]:
    """Read cached favicons from Chromium's Favicons DB, if it is readable."""
    source = profile_dir / 'Favicons'
    if not source.is_file():
        return {}
    icons: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'Favicons'
        try:
            shutil.copy2(source, copy)
        except OSError:
            return {}
        connection = sqlite3.connect(str(copy))
        try:
            try:
                rows = connection.execute(
                    'SELECT m.page_url, b.image_data FROM icon_mapping m '
                    'JOIN favicon_bitmaps b ON b.icon_id = m.icon_id '
                    'WHERE b.image_data IS NOT NULL ORDER BY b.width DESC'
                )
            except sqlite3.Error:
                rows = connection.execute(
                    'SELECT m.page_url, f.data FROM icon_mapping m '
                    'JOIN favicons f ON f.id = m.icon_id WHERE f.data IS NOT NULL'
                )
            for page_url, data in rows:
                if page_url and data:
                    icons.setdefault(str(page_url), bytes(data))
        except sqlite3.Error:
            return {}
        finally:
            connection.close()
    return icons


def _chrome_sources() -> list[dict[str, Any]]:
    base = _local_appdata()
    if base is None:
        return []
    sources: list[dict[str, Any]] = []
    for key, label, relative in CHROME_FAMILY:
        user_data = base / relative
        if not user_data.is_dir():
            continue
        candidates = [user_data / 'Default', *sorted(user_data.glob('Profile *'))]
        if (user_data / 'Bookmarks').is_file():
            candidates.insert(0, user_data)
        for profile_dir in candidates:
            bookmarks = profile_dir / 'Bookmarks'
            if not bookmarks.is_file():
                continue
            profile = 'Default' if profile_dir == user_data else profile_dir.name
            try:
                count = len(_chrome_entries(bookmarks))
            except (OSError, ValueError, TypeError):
                continue
            sources.append(
                {
                    'id': f'{key}:{profile}',
                    'browser': label,
                    'profile': profile,
                    'count': count,
                    'path': str(bookmarks),
                    'kind': 'chromium',
                }
            )
    return sources


def _firefox_entries(path: Path) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'places.sqlite'
        shutil.copy2(path, copy)
        connection = sqlite3.connect(str(copy))
        try:
            folders = {
                int(row[0]): (int(row[1]) if row[1] is not None else None, str(row[2] or ''))
                for row in connection.execute('SELECT id, parent, title FROM moz_bookmarks WHERE type = 2')
            }
            rows = connection.execute(
                'SELECT b.title, p.url, b.parent FROM moz_bookmarks b '
                'JOIN moz_places p ON p.id = b.fk WHERE b.type = 1 AND p.url IS NOT NULL'
            ).fetchall()
        finally:
            connection.close()

    # Firefox stores the visible groups below internal roots whose titles are
    # literally "toolbar"/"menu"/"unfiled"/"mobile" (child of the root id).
    # Chrome import drops the equivalent root wrapper, so drop those two
    # levels here too: "toolbar/学习" becomes "学习".
    roots = {
        fid
        for fid, (parent, _title) in folders.items()
        if parent is None or parent == 0 or parent not in folders
    }
    transparent = {fid for fid, (parent, _title) in folders.items() if parent in roots}
    path_by_id: dict[int, str] = {}
    used_by_parent: dict[str, set[str]] = {}

    def build_path(fid: int, stack: set[int]) -> str:
        if fid in path_by_id:
            return path_by_id[fid]
        if fid in stack:
            return ''
        parent, title = folders[fid]
        parent_path = (
            build_path(parent, stack | {fid}) if parent in folders and parent not in roots else ''
        )
        if fid in transparent:
            path_by_id[fid] = parent_path
            return parent_path
        name = title.strip().replace('/', '／')
        if not name:
            path_by_id[fid] = parent_path
            return parent_path
        used = used_by_parent.setdefault(parent_path, set())
        unique = name
        suffix = 2
        while unique in used:
            unique = f'{name} ({suffix})'
            suffix += 1
        used.add(unique)
        path = f'{parent_path}/{unique}' if parent_path else unique
        path_by_id[fid] = path
        return path

    # 按 id 顺序分配重名后缀，保证顺序稳定（默认取先出现的同名分组，后面的加 (2)）。
    for fid in sorted(folders):
        build_path(fid, set())

    return [
        {'url': str(url), 'title': str(title or ''), 'folder': path_by_id.get(parent, '') if parent is not None else ''}
        for title, url, parent in rows
    ]


def _firefox_sources() -> list[dict[str, Any]]:
    base = _roaming()
    if base is None:
        return []
    sources: list[dict[str, Any]] = []
    for places in sorted((base / 'Mozilla' / 'Firefox' / 'Profiles').glob('*/places.sqlite')):
        try:
            count = len(_firefox_entries(places))
        except (OSError, sqlite3.Error, ValueError):
            continue
        sources.append(
            {
                'id': f'firefox:{places.parent.name}',
                'browser': 'Firefox',
                'profile': places.parent.name,
                'count': count,
                'path': str(places),
                'kind': 'firefox',
            }
        )
    return sources


def browser_sources() -> list[dict[str, Any]]:
    """列出本机有书签的浏览器配置；读不到时返回空列表，不抛异常。"""
    return [*_chrome_sources(), *_firefox_sources()]


def read_source(source_id: str) -> list[dict[str, Any]]:
    """按 source id 重新读取书签；找不到返回空列表。"""
    for source in browser_sources():
        if source['id'] != source_id:
            continue
        path = Path(source['path'])
        if source['kind'] == 'chromium':
            return _chrome_entries(path, _chromium_icons(path.parent))
        return _firefox_entries(path)
    return []
