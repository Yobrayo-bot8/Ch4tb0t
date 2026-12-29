"""Evidence-bounded developmental review and one-pass chapter revision."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from ai_providers import complete_for_task, AIUnavailable


def _settings():
    path = Path(os.getenv("AI_CONFIG_PATH", str(Path.home() / ".config" / "ebook_studio" / "providers.json")))
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    configs = {name: value for name, value in data.items()
               if name in {"openai", "gemini", "aimlapi", "openrouter"} and isinstance(value, dict)}
    routes = data.get("_task_routes", {}) if isinstance(data.get("_task_routes", {}), dict) else {}
    preferred = next((name for name in ("openrouter", "gemini", "openai", "aimlapi")
                      if str(configs.get(name, {}).get("api_key", "")).strip()), "openrouter")
    return configs, routes, preferred


def _json_object(text: str):
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            value = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def review_and_revise_book(db, project_id: int, max_revisions: int = 3) -> dict:
    """Review the complete draft, then revise at most three high-priority chapters once."""
    configs, routes, preferred = _settings()
    if not any(str(item.get("api_key", "")).strip() for item in configs.values()):
        db.log(project_id, "Book quality review skipped: no configured AI provider.", "warning")
        return {"status": "skipped", "reason": "no_configured_provider"}

    project = db.project(project_id)
    chapters = db.rows(
        "SELECT id,number,title,objective,body,status FROM chapters WHERE project_id=? ORDER BY number",
        (project_id,),
    )
    chapters = [item for item in chapters if str(item.get("body", "")).strip()]
    if not chapters:
        return {"status": "skipped", "reason": "no_chapter_drafts"}

    sources = db.rows(
        "SELECT id,title,url,source_type,status,published_at,accessed_at,excerpt FROM sources "
        "WHERE project_id=? AND status='processed' AND source_type NOT IN ('user_manuscript','user_screenshot') "
        "ORDER BY id", (project_id,))
    findings = db.rows(
        "SELECT id,source_id,claim,detail,evidence,confidence FROM findings WHERE project_id=? ORDER BY id",
        (project_id,))
    source_ids = {int(item["id"]) for item in sources}
    prompt = (
        "Perform a rigorous developmental, instructional-design and evidence audit of this complete ebook draft. "
        "Return JSON only with keys: overall_readiness, global_gaps, chapter_reviews, citation_problems, "
        "visual_requests. chapter_reviews must contain chapter_number, priority (critical/high/medium/low), "
        "score_0_to_100, what_works, missing_or_unclear, unsupported_claims, revision_instructions. "
        "Be demanding. Check whether a beginner can actually achieve the stated outcome, whether the learning "
        "sequence is progressive, whether prerequisites/tools/materials/safety/expected results/troubleshooting "
        "are present where relevant, whether examples teach rather than decorate, and whether visuals are placed "
        "where they clarify a real task. Check every [S<number>] marker against the supplied source IDs and "
        "evidence. A valid source ID alone does not prove that a claim is supported. Flag unsupported, stale or "
        "overconfident claims. Never invent missing information. Recommend only evidence-backed revisions; "
        "describe unresolved facts as research gaps. Keep visual requests precise and identify actual screenshot "
        "pages or diagrams needed. Do not treat author manuscript text as independent evidence.\n\n"
        + json.dumps({
            "project": {k: project.get(k) for k in ("name", "topic", "audience", "purpose")},
            "chapters": [{"number": c["number"], "title": c["title"], "objective": c["objective"],
                          "body": c["body"][:14000]} for c in chapters],
            "sources": [{k: s.get(k) for k in ("id", "title", "url", "source_type", "published_at", "accessed_at", "excerpt")}
                        for s in sources[:45]],
            "findings": findings[:180],
            "valid_source_ids": sorted(source_ids),
        }, ensure_ascii=False, default=str)
    )
    try:
        raw, reviewer_provider, reviewer_model = complete_for_task(
            "quality_review", configs, prompt, preferred_provider=preferred,
            model_overrides={name: str(cfg.get("model", "")) for name, cfg in configs.items()},
            task_routes=routes,
            system="You are YOBRIX's independent senior editor and evidence auditor. Be specific, skeptical and fair. Return valid JSON only.",
            allow_fallback=True,
        )
    except Exception as exc:
        db.log(project_id, f"Book-level AI review failed: {exc}", "warning")
        return {"status": "failed", "error": str(exc)[:1000]}

    report = _json_object(raw)
    if not report:
        db.save_checkpoint(project_id, "book_quality_review_raw",
                           f"Reviewer {reviewer_provider} · {reviewer_model} returned non-JSON review output.",
                           {"output": raw[:24000]})
        return {"status": "unstructured", "provider": reviewer_provider, "model": reviewer_model,
                "output": raw[:12000]}

    db.save_checkpoint(project_id, "book_quality_review",
                       f"Whole-book quality review completed by {reviewer_provider} · {reviewer_model}.",
                       {"provider": reviewer_provider, "model": reviewer_model, "report": report})
    db.log(project_id, f"Whole-book editorial and evidence review completed using {reviewer_provider} · {reviewer_model}.")

    review_items = report.get("chapter_reviews", [])
    if not isinstance(review_items, list):
        review_items = []
    chapter_by_number = {int(item["number"]): item for item in chapters}
    revisions = []
    for item in review_items:
        if not isinstance(item, dict):
            continue
        try:
            number = int(item.get("chapter_number"))
        except (TypeError, ValueError):
            continue
        priority = str(item.get("priority", "low")).lower()
        instructions = str(item.get("revision_instructions", "")).strip()
        chapter = chapter_by_number.get(number)
        if not chapter or not instructions or priority not in {"critical", "high"}:
            continue
        if len(revisions) >= max(0, min(int(max_revisions), 3)):
            break
        revisions.append((chapter, instructions, priority))

    revised = []
    for chapter, instructions, priority in revisions:
        related = [f for f in findings if f.get("source_id") in source_ids]
        evidence = []
        for finding in related:
            source = next((s for s in sources if s["id"] == finding.get("source_id")), None)
            if not source:
                continue
            evidence.append({
                "source_id": source["id"], "title": source["title"], "url": source["url"],
                "published_at": source.get("published_at"), "claim": finding.get("claim"),
                "detail": finding.get("detail"), "excerpt": str(source.get("excerpt") or "")[:1300],
            })
        allowed = sorted({int(item["source_id"]) for item in evidence})
        if not allowed:
            continue
        revision_prompt = (
            f"PROJECT: {project['name']}\nTOPIC: {project['topic']}\nAUDIENCE: {project['audience']}\n"
            f"CHAPTER {chapter['number']}: {chapter['title']}\nOBJECTIVE: {chapter['objective']}\n"
            f"REVIEW PRIORITY: {priority}\nREVIEW INSTRUCTIONS: {instructions}\n\n"
            "CURRENT CHAPTER DRAFT:\n" + str(chapter["body"])[:18000] +
            "\n\nALLOWED SOURCE EVIDENCE (only these source IDs may be cited):\n" +
            json.dumps(evidence[:35], ensure_ascii=False, default=str) +
            "\n\nRevise this chapter in polished Markdown. Address the review instructions, improve the "
            "learner's step-by-step understanding, preserve accurate content, and use [VISUAL: ...] for "
            "genuinely necessary visuals. Do not add claims unsupported by the evidence. Cite only allowed "
            "source IDs using [S<number>]. If a requested detail is not supported, mark RESEARCH GAP instead "
            "of guessing. Return the revised chapter only."
        )
        try:
            revised_body, writer_provider, writer_model = complete_for_task(
                "chapter_drafting", configs, revision_prompt, preferred_provider=preferred,
                model_overrides={name: str(cfg.get("model", "")) for name, cfg in configs.items()},
                task_routes=routes,
                system="You are YOBRIX's senior educational author revising a manuscript from evidence. Never invent citations or facts.",
                allow_fallback=True,
            )
            markers = [int(value) for value in re.findall(r"\[S(\d+)\]", revised_body)]
            if not markers or any(value not in allowed for value in markers):
                db.log(project_id, f"Revision for chapter {chapter['number']} rejected because its citations were missing or outside the supplied source set.", "warning")
                continue
            db.save_checkpoint(project_id, "chapter_revision_backup",
                               f"Original chapter {chapter['number']} preserved before bounded revision.",
                               {"chapter_id": chapter["id"], "body": chapter["body"]})
            db.execute("UPDATE chapters SET body=?,status='ai_revised_needs_review' WHERE id=?",
                       (revised_body, chapter["id"]))
            revised.append({"chapter_number": chapter["number"], "priority": priority,
                            "provider": writer_provider, "model": writer_model,
                            "characters": len(revised_body)})
            db.log(project_id, f"Chapter {chapter['number']} revised once after independent quality review using {writer_provider} · {writer_model}.")
        except Exception as exc:
            db.log(project_id, f"Chapter {chapter['number']} revision failed; original draft retained: {exc}", "warning")

    result = {
        "status": "completed",
        "reviewer": f"{reviewer_provider} · {reviewer_model}",
        "overall_readiness": report.get("overall_readiness", "not stated"),
        "global_gaps": report.get("global_gaps", []),
        "citation_problems": report.get("citation_problems", []),
        "visual_requests": report.get("visual_requests", []),
        "chapter_reviews": review_items,
        "revised_chapters": revised,
        "note": "One bounded revision pass only. Revisions remain drafts and require source-aware human review.",
    }
    db.save_checkpoint(project_id, "book_quality_result",
                       f"Book review completed; {len(revised)} chapter(s) revised once.",
                       result)
    return result
