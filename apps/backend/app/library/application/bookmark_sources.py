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
)


def _local_appdata() -> Path | None:
    value = os.environ.get('LOCALAPPDATA')
    return Path(value) if value else None


def _roaming() -> Path | None:
    value = os.environ.get('APPDATA')
    return Path(value) if value else None


def _walk(node: dict[str, Any], folder: str = '') -> Iterator[dict[str, Any]]:
    if node.get('type') == 'url' and node.get('url'):
        yield {'url': str(node['url']), 'title': str(node.get('name') or ''), 'folder': folder}
    for child in node.get('children') or []:
        if isinstance(child, dict):
            yield from _walk(child, folder)


def _chrome_entries(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding='utf-8'))
    rows: list[dict[str, Any]] = []
    for root_name, root in (data.get('roots') or {}).items():
        if isinstance(root, dict):
            rows.extend(_walk(root, ''))
    return rows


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
        for profile_dir in candidates:
            bookmarks = profile_dir / 'Bookmarks'
            if not bookmarks.is_file():
                continue
            profile = profile_dir.name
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
            rows = connection.execute(
                'SELECT b.title, p.url FROM moz_bookmarks b '
                'JOIN moz_places p ON p.id = b.fk WHERE b.type = 1 AND p.url IS NOT NULL'
            ).fetchall()
        finally:
            connection.close()
    return [{'url': str(url), 'title': str(title or ''), 'folder': ''} for title, url in rows]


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
            return _chrome_entries(path)
        return _firefox_entries(path)
    return []
