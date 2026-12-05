from __future__ import annotations

from pathlib import Path

import pytest

from app.library.application.media_probe import probe_image

pytest.importorskip("PIL")

from PIL import Image, ImageCms  # noqa: E402


def _write_image(path: Path, color: tuple[int, int, int], *, icc: bool) -> None:
    image = Image.new("RGB", (8, 8), color)
    kwargs: dict[str, bytes] = {}
    if icc:
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
        kwargs["icc_profile"] = profile.tobytes()
    image.save(path, format="PNG", **kwargs)


def test_probe_image_extracts_color_space_and_dominant(tmp_path: Path) -> None:
    target = tmp_path / "red.png"
    _write_image(target, (255, 0, 0), icc=False)

    fields = probe_image(target)

    assert fields.width == 8
    assert fields.height == 8
    assert fields.color_space == "RGB"
    assert fields.dominant_color is not None
    red, green, blue = (int(fields.dominant_color[i : i + 2], 16) for i in (1, 3, 5))
    assert red > 200 and green < 60 and blue < 60


def test_probe_image_reads_icc_description(tmp_path: Path) -> None:
    target = tmp_path / "srgb.png"
    _write_image(target, (10, 20, 30), icc=True)

    fields = probe_image(target)

    assert fields.icc_profile
    assert "srgb" in fields.icc_profile.lower()


def test_probe_image_without_icc_keeps_profile_empty(tmp_path: Path) -> None:
    target = tmp_path / "plain.png"
    _write_image(target, (1, 2, 3), icc=False)

    fields = probe_image(target)

    assert fields.icc_profile is None
    assert fields.color_space == "RGB"
