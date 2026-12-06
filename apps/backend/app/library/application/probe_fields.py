"""Map a ProbeFields snapshot onto add_file columns."""

from __future__ import annotations

from app.library.application.media_probe import ProbeFields


def probe_file_fields(probed: ProbeFields) -> dict[str, str | int | float | None]:
    """add_file 除路径/角色外的全部探测列。"""
    return {
        "duration": probed.duration,
        "width": probed.width,
        "height": probed.height,
        "codec": probed.codec,
        "fps": probed.fps,
        "bitrate": probed.bitrate,
        **probed.audio_fields(),
        "exif_taken_at": probed.exif_taken_at,
        "exif_lat": probed.exif_lat,
        "exif_lng": probed.exif_lng,
        "exif_camera": probed.exif_camera,
        "exif_lens": probed.exif_lens,
        "exif_iso": probed.exif_iso,
        "exif_aperture": probed.exif_aperture,
        "exif_shutter": probed.exif_shutter,
        "icc_profile": probed.icc_profile,
        "color_space": probed.color_space,
        "dominant_color": probed.dominant_color,
    }
