"""导入忽略规则：路径分段匹配与最小大小。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.library.application.import_rules import ImportRules


class ImportRulesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_pattern_matches_any_path_segment_case_insensitively(self) -> None:
        rules = ImportRules(patterns=["SAMPLE"])
        inside = self.root / "show" / "sample" / "ep1.mkv"
        outside = self.root / "show" / "ep2.mkv"
        ignored = rules.classify([inside, outside], root=self.root)
        self.assertEqual(ignored, {inside: "匹配规则 SAMPLE"})

    def test_wildcard_matches_file_name(self) -> None:
        rules = ImportRules(patterns=["*预告*"])
        names = [self.root / "正片.mp4", self.root / "第1集预告.mp4"]
        ignored = rules.classify(names, root=self.root)
        self.assertEqual(list(ignored), [names[1]])

    def test_min_bytes_skips_small_and_missing_files(self) -> None:
        small = self.root / "small.jpg"
        small.write_bytes(b"abc")
        large = self.root / "large.jpg"
        large.write_bytes(b"x" * 20)
        rules = ImportRules(min_bytes=10)
        ignored = rules.classify(
            [small, large, self.root / "missing.jpg"], root=self.root
        )
        self.assertEqual(list(ignored), [small])
        self.assertIn("小于 10 字节", ignored[small])

    def test_pattern_wins_over_size_and_returns_empty_without_rules(self) -> None:
        rules = ImportRules(patterns=["cache"], min_bytes=100)
        path = self.root / "cache" / "a.jpg"
        self.assertEqual(rules.classify([path], root=self.root)[path], "匹配规则 cache")
        self.assertEqual(ImportRules().classify([path], root=self.root), {})
