"""合集导出 409 的端点级契约（F14）+ 任务中心重启后的失败原因（F8 残留）。

导出 409 的 detail 是结构化 dict（code=export_running），信封不能把它压成
message="error"，否则前端 `ApiRequestError.apiCode` 读不到可恢复语义。
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.library.application import export_progress, ocr_jobs
from app.main import app
from app.shared import tasks
from app.shared.config import settings
from app.shared.db import db as db_module
from app.shared.db.migrations import migrate


class _ApiCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._previous_db = settings.db_path
        self._previous_token = settings.token
        settings.db_path = Path(self._tmpdir.name).resolve() / 'api.db'
        settings.token = ''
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

    def _exec(self, sql: str, params: tuple = ()) -> None:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                conn.execute(sql, params)
        finally:
            conn.close()

    def _add_collection(self, title: str = '导出用合集') -> int:
        conn = sqlite3.connect(settings.db_path)
        try:
            with conn:
                cursor = conn.execute("INSERT INTO collections (title) VALUES (?)", (title,))
            return int(cursor.lastrowid)
        finally:
            conn.close()


class CollectionExportConflictTests(_ApiCase):
    def setUp(self) -> None:
        super().setUp()
        self._collections: list[int] = []

    def tearDown(self) -> None:
        for collection_id in self._collections:
            export_progress.forget(collection_id)
        super().tearDown()

    def _add_collection(self, title: str = '导出用合集') -> int:
        collection_id = super()._add_collection(title)
        self._collections.append(collection_id)
        return collection_id

    def test_export_twice_returns_409_with_structured_detail(self) -> None:
        collection_id = self._add_collection()
        # 占住「同一合集正在导出」的位置，等价于并发的第二次请求
        run = export_progress.begin(collection_id, str(Path(self._tmpdir.name).resolve()))
        try:
            response = self.client.post(
                f'/library/collections/{collection_id}/export',
                json={'target_dir': str(Path(self._tmpdir.name).resolve())},
            )
        finally:
            export_progress.finish(run, export_progress.STATE_DONE)

        self.assertEqual(response.status_code, 409)
        body = response.json()
        self.assertEqual(body['code'], 409)
        self.assertEqual(body['status'], 'error')
        self.assertEqual(body['data']['code'], 'export_running')
        self.assertIn('message', body['data'])
        # message 是给人看的那句，不是被压平的 "error"
        self.assertEqual(body['message'], 'export already running')

    def test_cancel_without_running_export_returns_409(self) -> None:
        collection_id = self._add_collection()
        response = self.client.post(f'/library/collections/{collection_id}/export/cancel')
        self.assertEqual(response.status_code, 409)
        body = response.json()
        self.assertEqual(body['code'], 409)
        self.assertEqual(body['data']['code'], 'export_not_running')

    def test_progress_after_conflict_reports_idle(self) -> None:
        collection_id = self._add_collection()
        response = self.client.get(f'/library/collections/{collection_id}/export/progress')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['state'], export_progress.STATE_IDLE)
        self.assertFalse(data['running'])


class TaskCenterOcrReasonTests(_ApiCase):
    def tearDown(self) -> None:
        ocr_jobs.reset_for_tests()
        super().tearDown()

    def _add_ocr_task(self, *, state: str, error: str | None) -> str:
        task_id = 'ocr-task-0001'
        self._exec(
            "INSERT INTO tasks (id, kind, title, state, done, total, percent, attempts, error,"
            " payload, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                task_id,
                tasks.KIND_OCR_TEXT,
                '识别：扫描书',
                state,
                3,
                3,
                100.0,
                1,
                error,
                '{"engine":"tesseract","sha":"abc","path":"C:/x/scan.pdf"}',
                '2026-12-12 10:00:00',
            ),
        )
        return task_id

    def test_failure_reason_visible_after_restart(self) -> None:
        """「重启」= 新进程读同一张表；列表接口必须还给出原因 + 可重试。"""
        self._add_ocr_task(state=tasks.FAILED, error='RuntimeError: tesseract 崩了')
        response = self.client.get('/tasks')
        self.assertEqual(response.status_code, 200)
        item = next(row for row in response.json()['data']['items'] if row['kind'] == tasks.KIND_OCR_TEXT)
        self.assertEqual(item['state'], tasks.FAILED)
        self.assertEqual(item['error'], 'RuntimeError: tesseract 崩了')
        self.assertTrue(item['retryable'])

    def test_interrupted_reason_visible_after_restart(self) -> None:
        self._add_ocr_task(state=tasks.INTERRUPTED, error=tasks.INTERRUPTED_REASON)
        response = self.client.get('/tasks', params={'state': 'all'})
        item = next(row for row in response.json()['data']['items'] if row['kind'] == tasks.KIND_OCR_TEXT)
        self.assertEqual(item['state'], tasks.INTERRUPTED)
        self.assertEqual(item['error'], tasks.INTERRUPTED_REASON)
        self.assertTrue(item['retryable'])

    def test_retry_from_task_center_requeues_and_clears_reason(self) -> None:
        task_id = self._add_ocr_task(state=tasks.FAILED, error='RuntimeError: tesseract 崩了')
        with patch.object(ocr_jobs, '_spawn', lambda _task_id: None):
            response = self.client.post(f'/tasks/{task_id}/retry')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['state'], tasks.QUEUED)
        self.assertIsNone(data['error'])
        self.assertFalse(data['retryable'])

    def test_done_task_with_partial_failure_is_retryable(self) -> None:
        """部分页失败的任务状态是 done，但 error 有值 → 任务中心也要给重试入口。"""
        self._add_ocr_task(state=tasks.DONE, error='部分页识别失败：1/3 页（第 2 页）')
        response = self.client.get('/tasks')
        item = next(row for row in response.json()['data']['items'] if row['kind'] == tasks.KIND_OCR_TEXT)
        self.assertEqual(item['state'], tasks.DONE)
        self.assertIn('部分页识别失败', item['error'])
        # 判据统一后，任务中心与 ocr_jobs.job_state 对同一行必须同结论
        self.assertTrue(item['retryable'])

    def test_done_with_error_retry_closes_loop(self) -> None:
        """done + error 的重试必须真能跑通：旧实现给按钮却必回 409。"""
        task_id = self._add_ocr_task(state=tasks.DONE, error='部分页识别失败：1/3 页（第 2 页）')
        with patch.object(ocr_jobs, '_spawn', lambda _task_id: None):
            response = self.client.post(f'/tasks/{task_id}/retry')
        self.assertEqual(response.status_code, 200)
        data = response.json()['data']
        self.assertEqual(data['state'], tasks.QUEUED)
        self.assertIsNone(data['error'])
        self.assertEqual(data['done'], 0)
        self.assertFalse(data['retryable'])
        # 落库结果与响应一致
        row = self._one_task(task_id)
        self.assertEqual(row['state'], tasks.QUEUED)
        self.assertIsNone(row['error'])
        self.assertEqual(row['done'], 0)
        self.assertEqual(row['percent'], 0)

    def test_non_ocr_done_with_error_stays_unretryable(self) -> None:
        """非 OCR 的 done 行不受新判据影响：不给重试入口，接口仍回 409。"""
        self._exec(
            "INSERT INTO tasks (id, kind, title, state, done, total, percent, attempts, error,"
            " created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ('scrape-done-1', tasks.KIND_SCRAPE, '抓取：示例', tasks.DONE, 1, 1, 100.0, 1,
             '警告：某字段缺失', '2026-12-12 10:00:00'),
        )
        response = self.client.get('/tasks')
        item = next(row for row in response.json()['data']['items'] if row['id'] == 'scrape-done-1')
        self.assertFalse(item['retryable'])
        self.assertEqual(self.client.post('/tasks/scrape-done-1/retry').status_code, 409)

    def _one_task(self, task_id: str) -> dict:
        conn = sqlite3.connect(settings.db_path)
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
            return dict(row) if row is not None else {}
        finally:
            conn.close()
