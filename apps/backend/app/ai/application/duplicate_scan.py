"""Group images by near-duplicate hashes."""
from collections import defaultdict
from pathlib import Path

from app.ai.infrastructure.image_hash import dhash


def scan(rows, threshold):
    """Group rows whose dHash distance is within ``threshold``.

    Pairs inside the threshold are unioned, so a chain A~B~C forms one group
    even when A and C are farther apart than the threshold.
    """
    bands = threshold + 1
    buckets = defaultdict(list)
    hashes: list[int] = []
    entries: list[tuple[int, str, int]] = []
    parent: list[int] = []
    rank: list[int] = []

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left, right = find(left), find(right)
        if left == right:
            return
        if rank[left] < rank[right]:
            left, right = right, left
        parent[right] = left
        if rank[left] == rank[right]:
            rank[left] += 1

    failed = 0
    for rid, title, fid, raw_path in rows:
        value = dhash(Path(raw_path))
        if value is None:
            failed += 1
            continue
        number = int(value, 16)
        index = len(hashes)
        hashes.append(number)
        entries.append((rid, title, fid))
        parent.append(index)
        rank.append(0)
        keys = []
        for band in range(bands):
            start, end = band * 64 // bands, (band + 1) * 64 // bands
            keys.append((band, (number >> start) & ((1 << (end - start)) - 1)))
        for key in keys:
            for other in buckets.get(key, ()):
                if (number ^ hashes[other]).bit_count() <= threshold:
                    union(index, other)
        for key in keys:
            buckets[key].append(index)

    grouped = defaultdict(list)
    for index in range(len(entries)):
        grouped[find(index)].append(index)

    groups = []
    for members in grouped.values():
        if len(members) < 2:
            continue
        items = []
        for index in members:
            distance = min(
                (hashes[index] ^ hashes[other]).bit_count()
                for other in members
                if other != index
            )
            rid, title, fid = entries[index]
            items.append({"id": rid, "title": title, "fileId": fid, "distance": distance})
        groups.append(items)
    return {"scanned": len(rows), "failed": failed, "groups": groups}
