r"""Import the generated dataset through the running backend's real import API.

Start a backend against the target library first, for example:

    cd apps/backend
    $env:BACKEND_DB_PATH='D:\Data\SourceManager\library.db'
    .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765

Then run:

    apps/backend/.venv/Scripts/python.exe scripts/import-testdata.py --api http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import httpx


def unwrap(response: httpx.Response) -> dict:
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and "data" in payload and "code" in payload:
        return payload["data"]
    return payload


def wait(client: httpx.Client, job_id: str) -> dict:
    while True:
        job = unwrap(client.get(f"/library/imports/{job_id}"))
        if job["status"] in {"done", "failed", "cancelled"}:
            return job
        time.sleep(0.5)


def submit(client: httpx.Client, group: dict) -> None:
    if group["type"] == "work_directory":
        ids = []
        for path in group["paths"]:
            created = unwrap(client.post("/library/work-directories", json={"path": path}))
            ids.append(created["id"])
        print(f"{'work_directory':<15} done     ids={ids}")
        return

    plan_id = None
    if group["type"] in {"av", "anime"} and group["sourceKind"] == "directory":
        preview = unwrap(
            client.post(
                "/library/imports/preview",
                json={"type": group["type"], "path": group["paths"][0]},
            )
        )
        if not preview.get("ok") or not preview.get("planId"):
            print(f"skip preview {group['type']} {group['paths'][0]}: {preview.get('message') or preview.get('code')}")
            for detail in preview.get("details") or []:
                print(f"  {detail}")
            return
        plan_id = preview["planId"]

    body = {
        "type": group["type"],
        "sourceKind": group["sourceKind"],
        "paths": group["paths"],
        "tagNames": group.get("tags") or [],
    }
    if plan_id:
        body["planId"] = plan_id
    created = unwrap(client.post("/library/imports", json=body))
    job = wait(client, created["jobId"])
    details = job.get("details") or []
    print(
        f"{group['type']:<15} {job['status']:<8} imported={job['imported']} "
        f"duplicate={job['skippedDuplicate']} error={job['skippedError']}"
    )
    for detail in details[:5]:
        print(f"  {detail}")
    if job.get("error"):
        print(f"  error: {job['error']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:8765")
    parser.add_argument(
        "--manifest",
        default=str(Path(__file__).resolve().parents[1] / "temp" / "testdata" / "manifest.json"),
    )
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    with httpx.Client(base_url=args.api, timeout=120) as client:
        for group in manifest["groups"]:
            submit(client, group)


if __name__ == "__main__":
    main()
