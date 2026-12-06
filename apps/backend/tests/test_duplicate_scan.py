"""全库近重复图片扫描：分组、失败计数。"""

from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from app.ai.application.duplicate_scan import scan


class DuplicateScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _image(self, name: str, seed: int) -> Path:
        rng = random.Random(seed)
        pixels = [(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(64)]
        image = Image.new("RGB", (8, 8))
        image.putdata(pixels)
        path = self.root / name
        image.save(path)
        return path

    def test_groups_identical_images_and_counts_failures(self) -> None:
        first = self._image("a.png", 1)
        copy = self.root / "b.png"
        copy.write_bytes(first.read_bytes())
        other = self._image("c.png", 2)

        result = scan(
            [
                (1, "a", 11, str(first)),
                (2, "b", 12, str(copy)),
                (3, "c", 13, str(other)),
                (4, "broken", 14, str(self.root / "missing.png")),
            ],
            threshold=2,
        )

        self.assertEqual(result["scanned"], 4)
        self.assertEqual(result["failed"], 1)
        sizes = sorted(len(group) for group in result["groups"])
        self.assertEqual(sizes, [2])
        ids = {item["id"] for group in result["groups"] for item in group}
        self.assertEqual(ids, {1, 2})

    def test_single_image_has_no_groups(self) -> None:
        only = self._image("only.png", 3)
        result = scan([(1, "only", 11, str(only))], threshold=4)
        self.assertEqual(result["groups"], [])
        self.assertEqual(result["failed"], 0)

    def test_chain_groups_transitively(self) -> None:
        hashes = {
            "a.png": "0000000000000000",
            "b.png": "0000000000000001",
            "c.png": "0000000000000003",
        }

        def fake(path: Path) -> str:
            return hashes[Path(path).name]

        with patch("app.ai.application.duplicate_scan.dhash", fake):
            result = scan(
                [(1, "a", 11, "a.png"), (2, "b", 12, "b.png"), (3, "c", 13, "c.png")],
                threshold=1,
            )

        self.assertEqual(len(result["groups"]), 1)
        self.assertEqual({item["id"] for item in result["groups"][0]}, {1, 2, 3})
        self.assertEqual(len({item["distance"] for item in result["groups"][0]}), 1)

    def test_threshold_keeps_clusters_apart(self) -> None:
        hashes = {
            "a.png": "0000000000000000",
            "b.png": "0000000000000001",
            "c.png": "0000000000000064",
            "d.png": "0000000000000065",
        }

        def fake(path: Path) -> str:
            return hashes[Path(path).name]

        with patch("app.ai.application.duplicate_scan.dhash", fake):
            result = scan(
                [
                    (1, "a", 11, "a.png"),
                    (2, "b", 12, "b.png"),
                    (3, "c", 13, "c.png"),
                    (4, "d", 14, "d.png"),
                ],
                threshold=1,
            )

        self.assertEqual(sorted(len(group) for group in result["groups"]), [2, 2])
