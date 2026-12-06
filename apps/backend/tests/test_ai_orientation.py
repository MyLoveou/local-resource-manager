"""Unit tests for the shared image-orientation classifier."""

from __future__ import annotations

import unittest

from app.ai.application.orientation import (
    LANDSCAPE,
    PORTRAIT,
    SQUARE,
    orientation_label,
    orientation_of,
)


class OrientationTests(unittest.TestCase):
    def test_landscape_at_exact_ratio_boundary(self) -> None:
        self.assertEqual(orientation_of(105, 100), LANDSCAPE)
        self.assertEqual(orientation_of(1920, 1080), LANDSCAPE)

    def test_near_square_is_not_forced_into_landscape(self) -> None:
        self.assertEqual(orientation_of(104, 100), SQUARE)
        self.assertEqual(orientation_of(100, 104), SQUARE)
        self.assertEqual(orientation_of(100, 100), SQUARE)

    def test_portrait_at_exact_ratio_boundary(self) -> None:
        self.assertEqual(orientation_of(100, 105), PORTRAIT)
        self.assertEqual(orientation_of(1080, 1920), PORTRAIT)

    def test_single_pixel_image(self) -> None:
        self.assertEqual(orientation_of(1, 1), SQUARE)

    def test_rejects_non_positive_dimensions(self) -> None:
        for width, height in ((0, 100), (100, 0), (-1, 100), (100, -1)):
            with self.subTest(width=width, height=height):
                with self.assertRaises(ValueError):
                    orientation_of(width, height)

    def test_labels_cover_known_orientations(self) -> None:
        self.assertEqual(orientation_label(LANDSCAPE), "横图")
        self.assertEqual(orientation_label(PORTRAIT), "竖图")
        self.assertEqual(orientation_label(SQUARE), "方图")

    def test_unknown_labels_pass_through(self) -> None:
        self.assertEqual(orientation_label("panorama"), "panorama")
        self.assertIsNone(orientation_label(None))
        self.assertEqual(orientation_label(""), "")
