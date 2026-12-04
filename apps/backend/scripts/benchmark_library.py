"""Build a throwaway library and time the read paths that gate large libraries.

Usage (from apps/backend):
    python -m scripts.benchmark_library --count 10000
    python -m scripts.benchmark_library --count 50000 --out temp/bench-50k.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import statistics
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.shared.config import settings  # noqa: E402
from app.shared.db.migrations import migrate  # noqa: E402


def seed(db_path: Path, count: int) -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        migrate(conn)
        start = datetime(2025, 1, 1)
        resources = []
        files = []
        for index in range(count):
            created = (start + timedelta(minutes=index)).strftime("%Y-%m-%d %H:%M:%S")
            title = f"资源 {index:06d}" + (" needle" if index % 97 == 0 else "")
            resources.append((index + 1, "image", title, created, created))
            files.append(
                (
                    index + 1,
                    index + 1,
                    f"/bench/library/image/{index + 1}/cover.jpg",
                    f"{index:064x}",
                    1024,
                    "jpg",
                    "primary",
                    created,
                )
            )
        conn.executemany(
            """INSERT INTO resources(id,type,title,status,created_at,updated_at)
               VALUES (?,?,?,'active',?,?)""",
            resources,
        )
        conn.executemany(
            """INSERT INTO files(id,resource_id,path,sha256,size,format,role,exif_taken_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            files,
        )
        conn.commit()
    finally:
        conn.close()


def measure(client, path: str, rounds: int = 7) -> dict:
    for _ in range(2):
        assert client.get(path).status_code == 200, path
    samples = []
    for _ in range(rounds):
        started = time.perf_counter()
        response = client.get(path)
        samples.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 200, (path, response.status_code)
    return {"medianMs": round(statistics.median(samples), 1), "maxMs": round(max(samples), 1)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--rounds", type=int, default=7)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="sm-bench-", ignore_cleanup_errors=True) as tmp:
        db_path = Path(tmp) / "library.db"
        started = time.perf_counter()
        seed(db_path, args.count)
        seed_ms = round((time.perf_counter() - started) * 1000, 1)

        settings.db_path = db_path
        from fastapi.testclient import TestClient  # noqa: PLC0415

        from app.main import app  # noqa: PLC0415
        from app.shared.db.db import dispose_engine  # noqa: PLC0415

        client = TestClient(app)
        deep = max(args.count - 80, 0)
        targets = {
            "firstPage": "/library/resources?type=image&limit=80",
            "deepPage": f"/library/resources?type=image&limit=80&offset={deep}",
            "search": "/library/resources?type=image&limit=80&q=needle",
            "timeline": "/library/photos/timeline?scope=image",
            "timelinePage": "/library/photos/timeline?scope=image&limit=500",
            "map": "/library/photos/timeline?scope=image&mapVisible=true&mapOnly=true",
        }
        try:
            result = {
                "count": args.count,
                "seedMs": seed_ms,
                "dbBytes": db_path.stat().st_size,
                "endpoints": {
                    name: measure(client, path, args.rounds) for name, path in targets.items()
                },
            }
        finally:
            client.close()
            asyncio.run(dispose_engine())
        text = json.dumps(result, ensure_ascii=False, indent=2)
        print(text)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
