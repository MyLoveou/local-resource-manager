"""Image orientation shared by indexing and query-side insights."""

from __future__ import annotations

LANDSCAPE = "landscape"
PORTRAIT = "portrait"
SQUARE = "square"

ORIENTATION_LABELS = {
    LANDSCAPE: "横图",
    PORTRAIT: "竖图",
    SQUARE: "方图",
}

# Keep the historical 1.05 tolerance, but use integer arithmetic so boundary
# dimensions such as 105x100 are classified consistently on every platform.
_RATIO = 105
_BASE = 100


def orientation_of(width: int, height: int) -> str:
    """Classify an image by its pixel dimensions.

    Raises:
        ValueError: if either dimension is not a positive integer.
    """
    if width <= 0 or height <= 0:
        raise ValueError("image dimensions must be positive")

    if width * _BASE >= height * _RATIO:
        return LANDSCAPE
    if height * _BASE >= width * _RATIO:
        return PORTRAIT
    return SQUARE


def orientation_label(value: str | None) -> str | None:
    """Return the localized label for an orientation value.

    Unknown values are passed through unchanged so that persisted data from an
    older version never disappears from the UI.
    """
    return ORIENTATION_LABELS.get(value or "", value)
