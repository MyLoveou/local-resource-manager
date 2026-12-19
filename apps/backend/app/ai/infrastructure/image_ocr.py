"""Local Chinese/English OCR with EXIF-oriented, normalized text regions."""

# UNVERIFIED: RapidOCR 的实际识别准确率未做标注样本评估（现有测试只看链路与文字框形状）。

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from threading import Lock

from PIL import Image, ImageOps

MODEL_ID = 'rapidocr:3.10.0/pp-ocrv6-ch'
_engine_lock = Lock()


@lru_cache(maxsize=1)
def _engine():
    from rapidocr import RapidOCR

    return RapidOCR(params={'EngineConfig.onnxruntime.intra_op_num_threads': 2})


def recognize(path: Path) -> list[dict]:
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
        return recognize_image(image)


def recognize_image(image: Image.Image) -> list[dict]:
    import numpy as np

    image = image.convert('RGB')
    image.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
    width, height = image.size
    bgr = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])
    with _engine_lock:
        output = _engine()(bgr)
    if output.boxes is None:
        return []
    return [
        {
            'text': value,
            'confidence': float(score),
            'box': [[min(1.0, max(0.0, float(x) / width)), min(1.0, max(0.0, float(y) / height))]
                    for x, y in points],
        }
        for points, value, score in zip(output.boxes, output.txts, output.scores, strict=True)
        if value.strip()
    ]
