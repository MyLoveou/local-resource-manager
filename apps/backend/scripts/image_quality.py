"""Run from apps/backend: python -m scripts.image_quality scripts/quality/windows-samples.json."""
import argparse
import json
from pathlib import Path

import numpy as np

from app.ai.application.labels import PROMPTS, select_labels
from app.ai.infrastructure.image_ocr import recognize
from app.ai.infrastructure.model_store import MODEL_ID
from app.ai.infrastructure.runtime import runtime


def evaluate(manifest):
    samples = json.loads(manifest.read_text(encoding="utf8"))
    paths = [manifest.parent / row['file'] for row in samples]
    vectors = np.stack(runtime.encode_images(paths))
    queries = runtime.encode_text([row['query'] for row in samples])
    labels = runtime.encode_text(list(PROMPTS))
    rows = []
    for i, sample in enumerate(samples):
        lines = recognize(paths[i])
        words = ''.join(line['text'] for line in lines)
        rank = list(np.argsort(-(vectors @ queries[i]))).index(i) + 1
        tags = [spec.label for spec, _ in select_labels((labels @ vectors[i]).tolist())]
        rows.append(dict(file=paths[i].name, rank=rank, tags=tags, missingTags=sorted(set(sample['tags'])-set(tags)),
                         missingText=[word for word in sample['text'] if word not in words],
                         ocrLines=len(lines), unexpectedText=bool(lines and not sample['text'])))
    return dict(model=MODEL_ID, samples=len(rows), top1=sum(r['rank']==1 for r in rows),
                top3=sum(r['rank']<=3 for r in rows), results=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = json.dumps(evaluate(args.manifest), ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(result+'\n', encoding='utf8')
    print(result)
