"""R3：SCRAPE_JOB_TIMEOUT 非法值不再在 import 期抛 ValueError。"""

from __future__ import annotations

import importlib
import os
import unittest
from unittest import mock

from app.scrape.application import queue as scrape_queue


class ScrapeJobTimeoutEnvTests(unittest.TestCase):
    def tearDown(self) -> None:
        # 还原模块级常量，避免污染同进程的其它测试。
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCRAPE_JOB_TIMEOUT", None)
            importlib.reload(scrape_queue)

    def test_invalid_value_falls_back_to_default(self) -> None:
        with mock.patch.dict(os.environ, {"SCRAPE_JOB_TIMEOUT": "abc"}, clear=False):
            with self.assertLogs(scrape_queue.logger, level="WARNING"):
                module = importlib.reload(scrape_queue)
        self.assertEqual(module.JOB_TIMEOUT_SEC, module.DEFAULT_JOB_TIMEOUT_SEC)

    def test_valid_value_is_applied(self) -> None:
        with mock.patch.dict(os.environ, {"SCRAPE_JOB_TIMEOUT": "45"}, clear=False):
            module = importlib.reload(scrape_queue)
        self.assertEqual(module.JOB_TIMEOUT_SEC, 45)

    def test_zero_disables_job_timeout(self) -> None:
        with mock.patch.dict(os.environ, {"SCRAPE_JOB_TIMEOUT": "0"}, clear=False):
            module = importlib.reload(scrape_queue)
        self.assertEqual(module.JOB_TIMEOUT_SEC, 0)


if __name__ == "__main__":
    unittest.main()
