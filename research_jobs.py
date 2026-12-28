"""Persistent SQLite-backed research worker. Active requests run off the Streamlit UI thread."""
from __future__ import annotations
import json
import threading
import time
from database import ResearchDB
from researcher import research_project

_workers = {}
_guard = threading.Lock()


def _run(db_path):
    db = ResearchDB(db_path)
    while True:
        try:
            job = db.claim_job()
            if job is None:
                time.sleep(2)
                continue
            payload = json.loads(job.get("payload_json") or "{}")
            try:
                result = research_project(
                    db, job["project_id"], payload.get("query", ""),
                    urls=payload.get("urls"), limit=payload.get("limit", 12),
                    queries=payload.get("queries"), max_rounds=payload.get("max_rounds", 2))
                db.finish_job(job["id"], result)
            except Exception as exc:
                db.fail_job(job["id"], exc)
                db.log(job["project_id"], f"Research job {job['id']} failed: {exc}", "error")
        except Exception:
            time.sleep(3)


def start_worker(db_path):
    """Start one daemon worker per database per app process; recover interrupted work."""
    key = str(db_path)
    with _guard:
        if key in _workers and _workers[key].is_alive():
            return
        db = ResearchDB(db_path)
        db.recover_interrupted_jobs()
        worker = threading.Thread(target=_run, args=(key,), daemon=True, name="research-worker")
        worker.start()
        _workers[key] = worker
