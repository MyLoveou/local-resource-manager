"""自动拆章纯算法：页名解析与不重叠范围。"""

from __future__ import annotations

import unittest

from app.library.application.comic_chapters import chunk_chapters, detect_chapters


def _spans(names: list[str]) -> list[tuple[str, int, int, int | None]]:
    chapters, reason = detect_chapters(names)
    assert reason is None
    return [(item.title, item.start_page, item.end_page, item.volume) for item in chapters]


class ComicChapterDetectionTests(unittest.TestCase):
    def test_chinese_chapter_folders(self) -> None:
        names = [
            "cover.jpg",
            "第01话/001.jpg",
            "第01话/002.jpg",
            "第02话/001.jpg",
            "第02话/002.jpg",
        ]
        self.assertEqual(
            _spans(names),
            [("第01话", 1, 2, None), ("第02话", 3, 4, None)],
        )

    def test_volume_and_chapter_are_both_recorded(self) -> None:
        names = [
            "第1卷/第1话/001.jpg",
            "第1卷/第1话/002.jpg",
            "第1卷/第2话/001.jpg",
            "第2卷/第1话/001.jpg",
        ]
        self.assertEqual(
            _spans(names),
            [("第1话", 0, 1, 1), ("第2话", 2, 2, 1), ("第1话", 3, 3, 2)],
        )

    def test_english_markers(self) -> None:
        names = [
            "Ch.01/001.jpg",
            "Ch.01/002.jpg",
            "Chapter 2/001.jpg",
            "EP 3/001.jpg",
        ]
        self.assertEqual(
            _spans(names),
            [("Ch.01", 0, 1, None), ("Chapter 2", 2, 2, None), ("EP 3", 3, 3, None)],
        )

    def test_pure_numeric_folders_are_chapters(self) -> None:
        self.assertEqual(
            _spans(["01/001.jpg", "01/002.jpg", "02/001.jpg"]),
            [("第 1 话", 0, 1, None), ("第 2 话", 2, 2, None)],
        )

    def test_numeric_chapter_inside_a_volume(self) -> None:
        self.assertEqual(
            _spans(["第1卷/01/001.jpg", "第1卷/02/001.jpg"]),
            [("第 1 话", 0, 0, 1), ("第 2 话", 1, 1, 1)],
        )

    def test_volume_without_chapter_markers_is_one_chapter(self) -> None:
        self.assertEqual(
            _spans(["第1卷/001.jpg", "第1卷/002.jpg", "第2卷/001.jpg"]),
            [("第1卷", 0, 1, 1), ("第2卷", 2, 2, 2)],
        )

    def test_volume_with_chapter_markers_keeps_unmarked_annex_in_previous_chapter(self) -> None:
        self.assertEqual(
            _spans(
                [
                    "第1卷/第1话/001.jpg",
                    "第1卷/附录/001.jpg",
                    "第2卷/001.jpg",
                ]
            ),
            [("第1话", 0, 1, 1), ("第2卷", 2, 2, 2)],
        )

    def test_chinese_numerals(self) -> None:
        self.assertEqual(
            _spans(["第一卷/第一话/001.jpg", "第一卷/第二话/001.jpg"]),
            [("第一话", 0, 0, 1), ("第二话", 1, 1, 1)],
        )
        self.assertEqual(_spans(["第十二话/001.jpg"]), [("第十二话", 0, 0, None)])

    def test_filename_markers(self) -> None:
        names = ["第01话-001.jpg", "第01话-002.jpg", "第02话-001.jpg"]
        self.assertEqual(
            _spans(names),
            [("第01话", 0, 1, None), ("第02话", 2, 2, None)],
        )
        self.assertEqual(
            _spans(["ch01_p01.jpg", "Chapter_01_p02.jpg", "ch02_p01.jpg"]),
            [("ch 01", 0, 1, None), ("ch 02", 2, 2, None)],
        )

    def test_backslash_member_names_are_supported(self) -> None:
        self.assertEqual(
            _spans(["第1话\\001.jpg", "第1话\\002.jpg", "第2话\\001.jpg"]),
            [("第1话", 0, 1, None), ("第2话", 2, 2, None)],
        )

    def test_unmarked_pages_report_no_markers(self) -> None:
        self.assertEqual(detect_chapters(["001.jpg", "002.jpg"]), ([], "no_markers"))
        self.assertEqual(detect_chapters([]), ([], "no_markers"))
        self.assertEqual(
            detect_chapters(["folder/001.jpg", "folder/002.jpg"]), ([], "no_markers")
        )

    def test_repeated_non_contiguous_chapter_is_a_conflict(self) -> None:
        self.assertEqual(
            detect_chapters(["第1话/001.jpg", "第2话/001.jpg", "第1话/002.jpg"]),
            ([], "order_conflict"),
        )

    def test_titles_are_trimmed_to_the_manual_limit(self) -> None:
        names = ["第1话_" + "长" * 200 + "/001.jpg"]
        chapters, reason = detect_chapters(names)
        self.assertIsNone(reason)
        self.assertEqual(len(chapters[0].title), 120)

    def test_chunk_fallback_covers_pages_without_overlap(self) -> None:
        chapters = chunk_chapters(5, 2)
        self.assertEqual(
            [(item.title, item.start_page, item.end_page, item.volume) for item in chapters],
            [("第 1 话", 0, 1, None), ("第 2 话", 2, 3, None), ("第 3 话", 4, 4, None)],
        )
        one = chunk_chapters(5, 10)
        self.assertEqual([(item.start_page, item.end_page) for item in one], [(0, 4)])
        self.assertEqual(chunk_chapters(0, 2), [])
        self.assertEqual(chunk_chapters(3, 0), [])


if __name__ == "__main__":
    unittest.main()
