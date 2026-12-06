"""列表页的媒资属性筛选（编码、音轨、分辨率、时长、码率、帧率）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MediaFilters:
    """只作用于资源的主文件；全部为 None 时不产生额外条件。"""

    codec: str | None = None
    audio_codec: str | None = None
    audio_language: str | None = None
    min_width: int | None = None
    max_width: int | None = None
    min_height: int | None = None
    max_height: int | None = None
    min_duration: float | None = None
    max_duration: float | None = None
    min_bitrate: int | None = None
    max_bitrate: int | None = None
    min_fps: float | None = None
    max_fps: float | None = None

    @property
    def active(self) -> bool:
        return any(
            value is not None
            for value in (
                self.codec,
                self.audio_codec,
                self.audio_language,
                self.min_width,
                self.max_width,
                self.min_height,
                self.max_height,
                self.min_duration,
                self.max_duration,
                self.min_bitrate,
                self.max_bitrate,
                self.min_fps,
                self.max_fps,
            )
        )

    def validate(self) -> None:
        """区间上下界颠倒时直接拒绝，避免返回空列表让用户困惑。"""
        pairs = (
            ("width", self.min_width, self.max_width),
            ("height", self.min_height, self.max_height),
            ("duration", self.min_duration, self.max_duration),
            ("bitrate", self.min_bitrate, self.max_bitrate),
            ("fps", self.min_fps, self.max_fps),
        )
        for label, low, high in pairs:
            if low is not None and high is not None and low > high:
                raise ValueError(f"{label} minimum is greater than maximum")
