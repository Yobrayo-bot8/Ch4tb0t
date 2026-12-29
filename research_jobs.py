"""Persistent SQLite-backed research worker. Active requests run off the Streamlit UI thread."""
from __future__ import annotations
import json
import threading
import time
from database import ResearchDB
from researcher import research_project
from collaboration import collaborate_after_research
from writer import create_adaptive_outline
from pathlib import Path
import os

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
                # Prefer the autonomous tool-using agent when private provider credentials
                # are configured. The worker reads the same 0600 settings file as the UI;
                # secrets are never copied into the research job payload or database.
                settings_path = Path(os.getenv("AI_CONFIG_PATH", str(Path.home()/".config"/"ebook_studio"/"providers.json")))
                try:
                    ai_settings = json.loads(settings_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    ai_settings = {}
                provider_configs = {name: value for name, value in ai_settings.items()
                                    if name in {"gemini", "openai", "aimlapi", "openrouter"} and isinstance(value, dict)}
                task_routes = ai_settings.get("_task_routes", {}) if isinstance(ai_settings.get("_task_routes", {}), dict) else {}
                ready = any(str((cfg or {}).get("api_key", "")).strip() for cfg in provider_configs.values())
                if ready and payload.get("mode", "autonomous") == "autonomous":
                    from autonomous_research import run_autonomous_research
                    preferred = next((name for name in ("openrouter", "gemini", "openai", "aimlapi")
                                      if str((provider_configs.get(name) or {}).get("api_key", "")).strip()), "openrouter")
                    result = run_autonomous_research(
                        db, job["project_id"], provider_configs,
                        preferred_provider=preferred, task_routes=task_routes,
                        max_steps=payload.get("agent_steps", 10),
                        max_sources=payload.get("max_sources", 24),
                        research_request=payload.get("query", ""))
                else:
                    result = research_project(
                        db, job["project_id"], payload.get("query", ""),
                        urls=payload.get("urls"), limit=payload.get("limit", 12),
                        queries=payload.get("queries"), max_rounds=payload.get("max_rounds", 2))
                # A pass that found no usable material must never be reported as a successful research run.
                processed=int(result.get("processed",0) or 0)
                failed=int(result.get("failed",0) or 0)
                candidates=int(result.get("candidates",0) or 0)
                reused=int(result.get("already_processed",0) or 0)
                if processed==0 and reused==0:
                    errors=result.get("connector_errors",[]) or []
                    detail=("No source candidates were discovered." if candidates==0
                            else f"{candidates} candidates were found, but none could be extracted ({failed} failed).")
                    if errors:
                        detail+=" Connector errors: "+" | ".join(str(x) for x in errors[:6])
                    db.fail_job(job["id"],detail)
                    db.log(job["project_id"],"Research did not produce usable sources: "+detail,"error")
                else:
                    # After extraction, independent model roles inspect the same saved evidence.
                    # Their outputs are persisted as review material, never treated as verified facts.
                    try:
                        collaboration = collaborate_after_research(db, job["project_id"])
                    except Exception as exc:
                        collaboration = {"status": "failed", "error": str(exc)[:1200]}
                        db.log(job["project_id"], f"Multi-model collaboration could not complete: {exc}", "warning")
                    result["model_collaboration"] = collaboration
                    # One bounded reviewer-driven research pass closes the highest-priority
                    # evidence gaps without creating an unending model/search loop.
                    followup_queries = collaboration.get("followup_queries", []) if isinstance(collaboration, dict) else []
                    if followup_queries:
                        db.log(job["project_id"], f"Independent review requested {len(followup_queries)} targeted follow-up searches.")
                        try:
                            followup_result = research_project(
                                db, job["project_id"], payload.get("query", ""),
                                limit=min(int(payload.get("limit", 12)), 10),
                                queries=followup_queries, max_rounds=1,
                                include_academic=True, include_official=True, include_video=True)
                            result["reviewer_followup_research"] = followup_result
                            collaboration["followup_research"] = {
                                "processed": followup_result.get("processed", 0),
                                "failed": followup_result.get("failed", 0),
                                "candidates": followup_result.get("candidates", 0),
                            }
                            db.save_checkpoint(job["project_id"], "reviewer_followup_research",
                                "One targeted research pass based on independent reviewer questions completed.",
                                {"queries": followup_queries, **collaboration["followup_research"]})
                        except Exception as exc:
                            collaboration["followup_research"] = {"status": "failed", "error": str(exc)[:800]}
                            db.log(job["project_id"], f"Reviewer follow-up research failed: {exc}", "warning")
                    result["model_collaboration"] = collaboration
                    # Prepare a provisional chapter structure immediately; factual drafting
                    # remains behind the explicit evidence-review gate in the chat workflow.
                    try:
                        outline = create_adaptive_outline(db, job["project_id"])
                        result["outline"] = {"status": "created", "chapter_count": len(outline)}
                        db.log(job["project_id"], f"Provisional chapter structure prepared automatically: {len(outline)} chapters.")
                    except Exception as exc:
                        result["outline"] = {"status": "failed", "error": str(exc)[:800]}
                        db.log(job["project_id"], f"Automatic outline preparation failed: {exc}", "warning")
                    db.finish_job(job["id"], result)
                    db.log(job["project_id"],
                        f"Research job {job['id']} finished: {processed} sources extracted, {failed} failed, {reused} already processed. Model collaboration: {collaboration.get('status', 'unknown')}.")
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
