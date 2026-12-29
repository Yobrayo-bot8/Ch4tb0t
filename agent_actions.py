"""Parse and safely apply structured manuscript actions proposed by the conversational agent."""
from __future__ import annotations

import json
import re
from typing import Any

from visual_workflow import capture_chat_visual_requests, sync_visual_requests
from diagram_generator import generate_chapter_diagrams


def parse_agent_response(raw: str) -> tuple[str, list[dict[str, Any]]]:
    text = (raw or "").strip()
    candidate = text
    if candidate.startswith("```"):
        candidate = candidate.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", candidate, re.S)
        if not match:
            return text, []
        try:
            payload = json.loads(match.group(0))
        except json.JSONDecodeError:
            return text, []
    if not isinstance(payload, dict) or not isinstance(payload.get("reply"), str):
        return text, []
    actions = payload.get("actions", [])
    if not isinstance(actions, list):
        actions = []
    return payload["reply"].strip(), [item for item in actions if isinstance(item, dict)][:8]


def _validate_citations(db, project_id: int, body: str) -> tuple[bool, str]:
    markers = [int(value) for value in re.findall(r"\[S(\d+)\]", body or "")]
    allowed = {
        int(item["id"]) for item in db.rows(
            "SELECT id FROM sources WHERE project_id=? AND status='processed' "
            "AND source_type NOT IN ('user_manuscript','user_screenshot')",
            (project_id,),
        )
    }
    invalid = sorted(set(markers) - allowed)
    if invalid:
        return False, "The proposed chapter contains citation markers that are not linked to processed research sources: " + ", ".join("S" + str(value) for value in invalid)
    if not markers and "RESEARCH GAP:" not in (body or "").upper() and "USER-PROVIDED" not in (body or "").upper():
        return False, "The proposed chapter has no source markers or explicit research-gap/user-provided labels. I kept the saved draft unchanged."
    return True, ""


def apply_agent_actions(db, project: dict, actions: list[dict[str, Any]]) -> list[str]:
    project_id = int(project["id"])
    outcomes = []
    for action in actions:
        kind = str(action.get("type", "")).strip().lower()
        if kind == "revise_chapter":
            try:
                number = int(action.get("chapter_number"))
            except (TypeError, ValueError):
                outcomes.append("A chapter revision was skipped because its chapter number was invalid.")
                continue
            chapter = db.row(
                "SELECT * FROM chapters WHERE project_id=? AND number=?",
                (project_id, number),
            )
            body = str(action.get("body", "")).strip()
            if not chapter or len(body) < 100:
                outcomes.append(f"Chapter {number} revision was skipped because the chapter was missing or the proposed text was too short.")
                continue
            valid, reason = _validate_citations(db, project_id, body)
            if not valid:
                outcomes.append(f"Chapter {number} was not changed. {reason}")
                continue
            db.save_checkpoint(project_id, "chat_revision_backup",
                               f"Original chapter {number} preserved before conversational revision.",
                               {"chapter_id": chapter["id"], "body": chapter.get("body", "")})
            db.execute("UPDATE chapters SET body=?,status='ai_revised_needs_review' WHERE id=?",
                       (body, chapter["id"]))
            db.log(project_id, f"Conversational agent revised chapter {number}: {chapter['title']}.")
            outcomes.append(f"Updated chapter {number} — {chapter['title']}. The previous draft is saved in a checkpoint.")
        elif kind == "add_chapter":
            title = str(action.get("title", "")).strip()[:180]
            objective = str(action.get("objective", "")).strip()[:1200]
            body = str(action.get("body", "")).strip()
            if not title or len(body) < 100:
                outcomes.append("A new chapter was not added because its title or draft content was missing.")
                continue
            valid, reason = _validate_citations(db, project_id, body)
            if not valid:
                outcomes.append("The proposed new chapter was not added. " + reason)
                continue
            row = db.row("SELECT COALESCE(MAX(number),0)+1 AS next_number FROM chapters WHERE project_id=?", (project_id,))
            number = int(row["next_number"])
            db.execute(
                "INSERT INTO chapters(project_id,number,title,objective,body,status) VALUES(?,?,?,?,?,?)",
                (project_id, number, title, objective, body, "ai_revised_needs_review"),
            )
            db.log(project_id, f"Conversational agent added chapter {number}: {title}.")
            outcomes.append(f"Added chapter {number} — {title}.")
        elif kind == "research_followup":
            query = str(action.get("query", "")).strip()[:300]
            if len(query) < 12:
                outcomes.append("A follow-up research request was skipped because the query was too vague.")
                continue
            job_id = db.enqueue_job(project_id, "research", {
                "query": project.get("topic", ""),
                "queries": [query],
                "limit": 8,
                "max_rounds": 1,
            })
            db.save_checkpoint(project_id, "chat_followup_research",
                               "A follow-up research pass was queued from the conversation.",
                               {"job_id": job_id, "query": query})
            db.log(project_id, f"Conversational agent queued follow-up research: {query}")
            outcomes.append(f"Queued a focused research pass (job #{job_id}) for: {query}")
        elif kind == "request_visual":
            description = str(action.get("description", "")).strip()[:500]
            if len(description) < 12:
                outcomes.append("A screenshot request was skipped because the requested visual was not specific enough.")
                continue
            capture_chat_visual_requests(db, project_id, "[VISUAL: " + description + "]")
            outcomes.append("Created a screenshot request: " + description)
        else:
            outcomes.append(f"An unsupported proposed action ({kind or 'unnamed'}) was ignored.")
    if any("chapter " in item.lower() and ("updated" in item.lower() or "added" in item.lower()) for item in outcomes):
        generate_chapter_diagrams(db, project_id)
        sync_visual_requests(db, project_id)
    return outcomes
