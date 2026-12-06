"""导入忽略规则扩展：扩展名、目录深度、原因优先级与旧规则兼容。"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.library.api import imports
from app.library.application.import_rules import IgnoreMatch, ImportRules, save_rules
from app.library.application.preview_schemas import ImportPreviewIn
from app.library.domain.models import ResourceType
from app.shared.db.migrations import migrate


class ExtraRulesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, relative: str, payload: bytes = b"x" * 32) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    def test_extensions_are_case_insensitive_and_normalized(self) -> None:
        mp4 = self.write("S01E01.MP4")
        mkv = self.write("S01E02.mkv")
        mov = self.write("S01E03.mov")
        rules = ImportRules(extensions=[" MP4 ", ".mkv", "mp4", ".MKV"])
        self.assertEqual(rules.extensions, ["mp4", "mkv"])

        matches = rules.classify_reasons([mp4, mkv, mov], self.root)
        self.assertEqual(
            {path.name: match.code for path, match in matches.items()},
            {"S01E01.MP4": "extension:mp4", "S01E02.mkv": "extension:mkv"},
        )
        self.assertEqual(matches[mp4].label, "忽略扩展名 mp4")
        self.assertEqual(matches[mkv].label, "忽略扩展名 mkv")

    def test_extension_matches_suffix_not_directory(self) -> None:
        inside = self.write("mp4/S01E01.mkv")
        outside = self.write("S01E02.mp4")
        rules = ImportRules(extensions=["mp4"])
        self.assertEqual(list(rules.classify_reasons([inside, outside], self.root)), [outside])

    def test_max_depth_is_relative_to_root(self) -> None:
        root_file = self.write("S01E01.mkv")
        one_deep = self.write("season1/S01E02.mkv")
        two_deep = self.write("season1/disc2/S01E03.mkv")
        rules = ImportRules(max_depth=1)
        arguments = [root_file, one_deep, two_deep]
        self.assertEqual(
            rules.classify_reasons(arguments, self.root),
            {two_deep: IgnoreMatch("depth", "目录层级超过 1 层")},
        )
        self.assertEqual(ImportRules(max_depth=0).classify_reasons(arguments, self.root), {})
        self.assertEqual(ImportRules(max_depth=2).classify_reasons(arguments, self.root), {})

    def test_depth_only_applies_when_root_is_known(self) -> None:
        deep = self.root / "a" / "b" / "c.mkv"
        self.assertEqual(ImportRules(max_depth=1).classify_reasons([deep], None), {})

    def test_reason_priority_pattern_extension_depth_size(self) -> None:
        path = self.write("sample/disc2/S01E01.mp4", b"ab")
        cases = [
            (ImportRules(patterns=["sample"], extensions=["mp4"], max_depth=1, min_bytes=16), "pattern:sample"),
            (ImportRules(extensions=["mp4"], max_depth=1, min_bytes=16), "extension:mp4"),
            (ImportRules(max_depth=1, min_bytes=16), "depth"),
            (ImportRules(min_bytes=16), "min_bytes"),
        ]
        for rules, expected in cases:
            with self.subTest(expected=expected):
                matches = rules.classify_reasons([path], self.root)
                self.assertEqual(matches[path].code, expected)
        self.assertEqual(ImportRules().classify_reasons([path], self.root), {})

    def test_legacy_rules_keep_old_labels_and_defaults(self) -> None:
        small = self.write("small.jpg", b"abc")
        pattern_hit = self.root / "show" / "SAMPLE" / "ep1.mkv"
        rules = ImportRules(patterns=["SAMPLE"], min_bytes=10)
        self.assertEqual(rules.extensions, [])
        self.assertEqual(rules.max_depth, 0)
        self.assertEqual(
            rules.classify([pattern_hit, small], self.root),
            {pattern_hit: "匹配规则 SAMPLE", small: "小于 10 字节"},
        )
        # 旧调用方不传新字段也能构造；缺失文件的旧行为仍是“不忽略”。
        self.assertEqual(ImportRules(min_bytes=10).classify([self.root / "missing.jpg"], self.root), {})

    def test_old_persisted_payload_loads_with_new_defaults(self) -> None:
        restored = ImportRules.model_validate_json('{"patterns":["cache"],"min_bytes":5}')
        self.assertEqual(
            (restored.patterns, restored.extensions, restored.max_depth, restored.min_bytes),
            (["cache"], [], 0, 5),
        )


class PreviewIgnoredReasonTests(unittest.IsolatedAsyncioTestCase):
    """预览接口把命中原因带给前端，且绝对路径不外泄。"""

    async def asyncSetUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = Path(tmp.name).resolve() / "test.db"
        with sqlite3.connect(db) as conn:
            conn.row_factory = sqlite3.Row
            migrate(conn)
        # 显式关闭同步连接：Windows 上残留句柄会让临时目录清理报 WinError 32。
        conn.close()
        engine = create_async_engine(f"sqlite+aiosqlite:///{db.as_posix()}")
        self.engine = engine
        self.addAsyncCleanup(engine.dispose)
        self.factory = async_sessionmaker(engine, expire_on_commit=False)
        self.root = Path(tmp.name).resolve() / "series"
        self.root.mkdir()
        self.write("S01E01.mkv", b"episode one bytes")
        self.write("S01E02.mp4")
        self.write("S01E04.mkv", b"ab")
        self.write("deep/nested/S01E03.mkv")
        for patcher in (
            patch.object(imports, "get_session_factory", return_value=self.factory),
            patch.object(imports, "ai_title_for", AsyncMock(return_value="预览标题")),
            patch(
                "app.library.application.smart_import.preferences.is_ai_enabled",
                AsyncMock(return_value=False),
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    async def asyncTearDown(self) -> None:
        # Windows 下连接池未释放会让临时目录删除报 WinError 32；先主动收尾。
        await self.engine.dispose()

    def write(self, relative: str, payload: bytes = b"x" * 32) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    async def test_preview_returns_reason_codes_without_absolute_paths(self) -> None:
        rules = ImportRules(extensions=["MP4"], max_depth=1, min_bytes=16)
        async with self.factory() as session:
            await save_rules(session, rules)

        preview = await imports.preview_import(
            ImportPreviewIn(type=ResourceType.ANIME, path=str(self.root))
        )

        self.assertTrue(preview.ok, preview.message)
        self.assertEqual(preview.total_files, 1)
        reasons = {item.file: item.reason for item in preview.ignored}
        self.assertEqual(
            reasons,
            {
                "S01E02.mp4": "extension:mp4",
                "S01E04.mkv": "min_bytes",
                "deep/nested/S01E03.mkv": "depth",
            },
        )
        for item in preview.ignored:
            self.assertFalse(Path(item.file).is_absolute(), item.file)
            self.assertNotIn(str(self.root), item.file)
        # 旧 details 字段保持人话文案，前端可继续兼容。
        self.assertIn("S01E04.mkv · 小于 16 字节", preview.details)
        self.assertIn("S01E02.mp4 · 忽略扩展名 mp4", preview.details)
