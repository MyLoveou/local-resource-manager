from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from unittest.mock import patch

from app.library.application import bookmark_icons
from app.main import app
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate


class BookmarkImportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / "bookmarks.db"
        settings.token = ""
        bookmark_icons.clear_lookup_state()
        db_module._engine = None
        db_module._async_session_factory = None
        conn = db_module.connect(settings.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        settings.db_path = self._previous_db
        settings.token = self._previous_token
        db_module._engine = None
        db_module._async_session_factory = None
        self._tmpdir.cleanup()

    def test_import_deduplicates_by_url(self) -> None:
        body = [
            {"title": "a", "url": "https://example.com/a", "folder": "x"},
            {"title": "a again", "url": "https://example.com/a", "folder": "y"},
            {"title": "b", "url": "http://example.com/b", "folder": ""},
        ]
        first = self.client.post("/library/bookmarks/import", json=body)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["data"], {"added": 2, "skipped": 1})
        second = self.client.post("/library/bookmarks/import", json=body)
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json()["data"], {"added": 0, "skipped": 3})
        listed = self.client.get("/library/bookmarks").json()["data"]
        self.assertEqual(len(listed), 2)
        self.assertTrue(any(item["url"].startswith("http://") for item in listed))

    def test_rejects_credentials(self) -> None:
        body = [{"title": "x", "url": "https://user:pass@example.com/x", "folder": ""}]
        response = self.client.post("/library/bookmarks/import", json=body)
        self.assertEqual(response.status_code, 422)

    def test_batch_delete_removes_selected_only(self) -> None:
        body = [
            {"title": "a", "url": "https://example.com/a", "folder": ""},
            {"title": "b", "url": "https://example.com/b", "folder": ""},
        ]
        self.client.post("/library/bookmarks/import", json=body)
        listed = self.client.get("/library/bookmarks").json()["data"]
        target = listed[0]["id"]
        response = self.client.post("/library/bookmarks/batch-delete", json={"ids": [target]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["data"], {"removed": 1})
        remaining = self.client.get("/library/bookmarks").json()["data"]
        self.assertEqual([item["id"] for item in remaining], [item["id"] for item in listed[1:]])
    def test_rename_and_delete_folder(self) -> None:
        body = [
            {"title": "a", "url": "https://example.com/a", "folder": "A"},
            {"title": "b", "url": "https://example.com/b", "folder": "A/C"},
            {"title": "c", "url": "https://example.com/c", "folder": "B"},
        ]
        self.client.post("/library/bookmarks/import", json=body)
        renamed = self.client.post(
            "/library/bookmarks/folders/rename", json={"path": "A", "new_name": "X"}
        )
        self.assertEqual(renamed.status_code, 200, renamed.text)
        self.assertEqual(renamed.json()["data"], {"affected": 2})
        listed = {item["url"]: item["folder"] for item in self.client.get("/library/bookmarks").json()["data"]}
        self.assertEqual(listed["https://example.com/a"], "X")
        self.assertEqual(listed["https://example.com/b"], "X/C")
        removed = self.client.post("/library/bookmarks/folders/delete", json={"path": "X"})
        self.assertEqual(removed.status_code, 200, removed.text)
        self.assertEqual(removed.json()["data"], {"affected": 2})
        listed = {item["url"]: item["folder"] for item in self.client.get("/library/bookmarks").json()["data"]}
        self.assertEqual(listed["https://example.com/a"], "")
        self.assertEqual(listed["https://example.com/b"], "")
        self.assertEqual(listed["https://example.com/c"], "B")

    def test_folder_crud_move_and_import_upsert(self) -> None:
        self.client.post(
            "/library/bookmarks/import",
            json=[
                {"title": "a", "url": "https://example.com/a", "folder": "A"},
                {"title": "b", "url": "https://example.com/b", "folder": "A/C"},
            ],
        )
        folders = self.client.get("/library/bookmarks/folders").json()["data"]
        self.assertEqual({item["path"] for item in folders}, {"A", "A/C"})
        self.assertEqual(next(item for item in folders if item["path"] == "A")["count"], 1)

        created = self.client.post("/library/bookmarks/folders", json={"path": "Empty"})
        self.assertEqual(created.status_code, 201, created.text)
        moved = self.client.post(
            "/library/bookmarks/folders/move", json={"path": "Empty", "parentPath": "A"}
        )
        self.assertEqual(moved.status_code, 200, moved.text)
        self.assertIn(
            "A/Empty",
            {item["path"] for item in self.client.get("/library/bookmarks/folders").json()["data"]},
        )

        listed = self.client.get("/library/bookmarks").json()["data"]
        target = next(item for item in listed if item["url"].endswith("/a"))
        moved = self.client.post(
            "/library/bookmarks/move", json={"ids": [target["id"]], "folder": "A/Empty"}
        )
        self.assertEqual(moved.json()["data"], {"moved": 1})

        again = self.client.post(
            "/library/bookmarks/import",
            json=[{"title": "a2", "url": "https://example.com/a", "folder": "B"}],
        )
        self.assertEqual(again.json()["data"]["added"], 0)
        listed = {item["url"]: item for item in self.client.get("/library/bookmarks").json()["data"]}
        self.assertEqual(listed["https://example.com/a"]["title"], "a2")
        self.assertEqual(listed["https://example.com/a"]["folder"], "B")

    def test_icon_endpoint_serves_cached_icon(self) -> None:
        self.client.post(
            "/library/bookmarks/import",
            json=[{"title": "a", "url": "https://example.com/a", "folder": ""}],
        )
        target = self.client.get("/library/bookmarks").json()["data"][0]["id"]
        with patch.object(bookmark_icons, "_fetch_remote", return_value=b"\x00\x00\x01\x00icon"):
            response = self.client.get(f"/library/bookmarks/{target}/icon")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["content-type"], "image/x-icon")
        self.assertEqual(response.content, b"\x00\x00\x01\x00icon")
        self.assertTrue(bookmark_icons.cache_path("example.com").is_file())

    def test_icon_endpoint_returns_404_for_unknown_bookmark(self) -> None:
        response = self.client.get("/library/bookmarks/999999/icon")
        self.assertEqual(response.status_code, 404)

    def test_browser_sources_endpoint_returns_list(self) -> None:
        response = self.client.get('/library/bookmarks/browser-sources')
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()['data']
        self.assertIsInstance(payload, list)
        for item in payload:
            self.assertEqual(set(item), {'id', 'browser', 'profile', 'count'})

    def test_deleting_bookmarks_prunes_empty_auto_folders_but_keeps_manual(self) -> None:
        imported = self.client.post(
            '/library/bookmarks/import',
            json=[
                {'title': 'a', 'url': 'https://example.com/a', 'folder': 'A/B'},
                {'title': 'b', 'url': 'https://example.com/b', 'folder': 'A/C'},
                {'title': 'c', 'url': 'https://example.com/c', 'folder': 'D'},
            ],
        )
        self.assertEqual(imported.status_code, 200, imported.text)
        created = self.client.post('/library/bookmarks/folders', json={'path': 'Keep'})
        self.assertEqual(created.status_code, 201, created.text)
        listed = {x['url']: x['id'] for x in self.client.get('/library/bookmarks').json()['data']}

        single = self.client.delete(f"/library/bookmarks/{listed['https://example.com/a']}")
        self.assertEqual(single.status_code, 204)
        paths = {x['path'] for x in self.client.get('/library/bookmarks/folders').json()['data']}
        self.assertNotIn('A/B', paths)
        self.assertIn('A/C', paths)
        self.assertIn('D', paths)
        self.assertIn('Keep', paths)

        batch = self.client.post(
            '/library/bookmarks/batch-delete',
            json={'ids': [listed['https://example.com/b'], listed['https://example.com/c']]},
        )
        self.assertEqual(batch.status_code, 200, batch.text)
        paths = {x['path'] for x in self.client.get('/library/bookmarks/folders').json()['data']}
        # 导入产生的空分组整棵清理；显式新建的分组即使为空也保留（count=0）。
        self.assertEqual(paths, {'Keep'})
        keep = next(x for x in self.client.get('/library/bookmarks/folders').json()['data'] if x['path'] == 'Keep')
        self.assertEqual(keep['count'], 0)

    def test_icon_negative_cache_avoids_refetch_per_host(self) -> None:
        self.client.post(
            '/library/bookmarks/import',
            json=[
                {'title': 'a', 'url': 'https://no-icon.example/a', 'folder': ''},
                {'title': 'b', 'url': 'https://no-icon.example/b', 'folder': ''},
            ],
        )
        ids = [x['id'] for x in self.client.get('/library/bookmarks').json()['data']]
        with patch.object(bookmark_icons, '_fetch_remote', return_value=None) as fetch:
            for bookmark_id in ids:
                self.assertEqual(self.client.get(f'/library/bookmarks/{bookmark_id}/icon').status_code, 404)
        self.assertEqual(fetch.call_count, 1)

class BrowserBookmarkSourceTests(unittest.TestCase):
    def test_reads_chrome_default_profile(self) -> None:
        import json
        from unittest import mock

        from app.library.application import bookmark_sources

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / 'Google' / 'Chrome' / 'User Data' / 'Default'
            profile.mkdir(parents=True)
            payload = {
                'roots': {
                    'bookmark_bar': {
                        'children': [
                            {'type': 'url', 'name': 'Example', 'url': 'https://example.com/'},
                            {'type': 'folder', 'name': 'F', 'children': [
                                {'type': 'url', 'name': 'Nested', 'url': 'https://example.com/n'}
                            ]},
                        ]
                    }
                }
            }
            (profile / 'Bookmarks').write_text(json.dumps(payload), encoding='utf-8')
            with mock.patch.dict('os.environ', {'LOCALAPPDATA': tmp, 'APPDATA': tmp}):
                sources = bookmark_sources.browser_sources()
                self.assertEqual(len(sources), 1)
                self.assertEqual(sources[0]['id'], 'chrome:Default')
                self.assertEqual(sources[0]['count'], 2)
                rows = bookmark_sources.read_source('chrome:Default')
                self.assertEqual({row['url'] for row in rows}, {'https://example.com/', 'https://example.com/n'})
                folders = {row['url']: row['folder'] for row in rows}
                self.assertEqual(folders['https://example.com/'], '')
                self.assertEqual(folders['https://example.com/n'], 'F')

    def test_chrome_duplicate_folder_names_get_distinct_paths(self) -> None:
        import json

        from app.library.application import bookmark_sources

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Bookmarks'
            payload = {
                'roots': {
                    'bookmark_bar': {
                        'children': [
                            {'type': 'folder', 'name': 'F', 'children': [
                                {'type': 'url', 'name': 'a', 'url': 'https://example.com/a'}
                            ]},
                            {'type': 'folder', 'name': 'F', 'children': [
                                {'type': 'url', 'name': 'b', 'url': 'https://example.com/b'}
                            ]},
                        ]
                    },
                    'other': {
                        'children': [
                            {'type': 'folder', 'name': 'F', 'children': [
                                {'type': 'url', 'name': 'c', 'url': 'https://example.com/c'}
                            ]},
                        ]
                    },
                }
            }
            path.write_text(json.dumps(payload), encoding='utf-8')
            rows = bookmark_sources._chrome_entries(path)
            folders = {row['url']: row['folder'] for row in rows}
            self.assertEqual(folders['https://example.com/a'], 'F')
            self.assertEqual(folders['https://example.com/b'], 'F (2)')
            self.assertEqual(folders['https://example.com/c'], 'F (3)')

    def test_firefox_flattens_internal_roots_and_keeps_duplicate_sibling_folders(self) -> None:
        import sqlite3

        from app.library.application import bookmark_sources

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'places.sqlite'
            conn = sqlite3.connect(path)
            try:
                conn.executescript(
                    'CREATE TABLE moz_places (id INTEGER PRIMARY KEY, url TEXT);'
                    'CREATE TABLE moz_bookmarks (id INTEGER PRIMARY KEY, type INTEGER, '
                    'parent INTEGER, title TEXT, fk INTEGER);'
                )
                conn.executemany(
                    'INSERT INTO moz_places(id, url) VALUES (?, ?)',
                    [(1, 'https://example.com/study'), (2, 'https://example.com/g1'),
                     (3, 'https://example.com/g2'), (4, 'https://example.com/root'),
                     (5, 'https://example.com/sub')],
                )
                conn.executemany(
                    'INSERT INTO moz_bookmarks(id, type, parent, title, fk) VALUES (?, ?, ?, ?, ?)',
                    [
                        (1, 2, 0, '', None), (2, 2, 1, 'menu', None), (3, 2, 1, 'toolbar', None),
                        (5, 2, 1, 'unfiled', None), (16, 2, 3, '学习', None),
                        (52, 2, 3, '游戏', None), (393, 2, 3, '游戏', None),
                        (17, 2, 16, '子分组', None),
                        (101, 1, 16, 'study', 1), (102, 1, 52, 'g1', 2),
                        (103, 1, 393, 'g2', 3), (104, 1, 3, 'root', 4), (105, 1, 17, 'sub', 5),
                    ],
                )
                conn.commit()
            finally:
                conn.close()
            rows = bookmark_sources._firefox_entries(path)
            folders = {row['url']: row['folder'] for row in rows}
            self.assertEqual(folders['https://example.com/study'], '学习')
            self.assertEqual(folders['https://example.com/g1'], '游戏')
            self.assertEqual(folders['https://example.com/g2'], '游戏 (2)')
            self.assertEqual(folders['https://example.com/root'], '')
            self.assertEqual(folders['https://example.com/sub'], '学习/子分组')
