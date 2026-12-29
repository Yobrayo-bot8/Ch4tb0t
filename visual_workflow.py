"""Manage screenshot and diagram requests derived from chapter visual placeholders."""
from __future__ import annotations

import re
from pathlib import Path


def sync_visual_requests(db, project_id: int) -> list[dict]:
    """Turn [VISUAL: ...] authoring markers into persistent, actionable tasks."""
    chapters = db.rows(
        "SELECT id,number,title,body FROM chapters WHERE project_id=? ORDER BY number",
        (project_id,),
    )
    existing = db.rows(
        "SELECT id,title,notes,status FROM tasks WHERE project_id=? ORDER BY id",
        (project_id,),
    )
    visuals = db.rows("SELECT caption,file_path FROM visual_evidence WHERE project_id=?", (project_id,))
    known = {(str(item.get("title", "")), str(item.get("notes", ""))) for item in existing}
    for chapter in chapters:
        for description in re.findall(r"\[VISUAL:\s*(.*?)\]", chapter.get("body") or "", re.I | re.S):
            description = re.sub(r"\s+", " ", description).strip()
            if not description:
                continue
            requested_words=set(re.findall(r"[a-z0-9]{3,}",description.lower()))
            already_illustrated=False
            for visual in visuals:
                caption=str(visual.get("caption","")).lower()
                caption_words=set(re.findall(r"[a-z0-9]{3,}",caption))
                if len(requested_words & caption_words) >= min(2,max(1,len(requested_words)//4)) and Path(visual.get("file_path","")).is_file():
                    already_illustrated=True
                    break
            if already_illustrated:
                continue
            title = "Visual needed: " + description[:150]
            notes = (
                f"Chapter {chapter['number']}: {chapter['title']}\n"
                f"Requested visual: {description}\n"
                "If this is a real website/app interface, open the exact page, capture the relevant "
                "screen with personal details hidden, and upload the image in this project. "
                "If the visual is conceptual, YOBRIX can prepare an illustrative diagram instead."
            )
            if (title, notes) not in known:
                db.add_task(project_id, title, notes)
                known.add((title, notes))
                db.log(project_id, f"Visual request created for chapter {chapter['number']}: {description}")
    return db.rows("SELECT * FROM tasks WHERE project_id=? AND (status='pending' OR title LIKE 'Visual needed:%') ORDER BY id", (project_id,))


def attach_upload_to_request(db, project_id: int, filename: str, file_path: str, user_context: str = "") -> int:
    """Associate a user upload with the most relevant pending visual request."""
    tasks = db.rows(
        "SELECT id,title,notes FROM tasks WHERE project_id=? AND status='pending' AND title LIKE 'Visual needed:%' ORDER BY id",
        (project_id,),
    )
    context = (user_context + " " + filename).lower()
    selected = None
    if tasks:
        selected = max(
            tasks,
            key=lambda task: len(set(re.findall(r"[a-z0-9]{4,}", context)) &
                                 set(re.findall(r"[a-z0-9]{4,}", (task["title"] + " " + task["notes"]).lower()))),
        )
    caption = user_context.strip()[:400] or (selected["title"] if selected else "User-provided project visual")
    visual_id = db.add_visual(project_id, filename, file_path, caption, "")
    if selected:
        db.execute("UPDATE tasks SET status='completed',updated_at=CURRENT_TIMESTAMP WHERE id=?", (selected["id"],))
        db.log(project_id, f"User supplied visual attached to request: {selected['title']}")
    return visual_id
