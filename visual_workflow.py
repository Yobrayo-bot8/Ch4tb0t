"""Manage screenshot and diagram requests derived from chapter visual placeholders."""
from __future__ import annotations

import re
from pathlib import Path


_GENERIC_VISUAL_WORDS = {
    "screenshot", "screen", "page", "image", "picture", "visual", "diagram", "flow",
    "step", "steps", "guide", "show", "showing", "needed", "need", "capture",
    "website", "site", "application", "interface", "the", "and", "for", "from",
    "with", "that", "this", "where", "what", "when", "how", "here", "there",
    "into", "onto", "your", "their", "then", "than", "over", "under", "using",
}


def _meaningful_words(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", (value or "").lower())) - _GENERIC_VISUAL_WORDS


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
    known_titles = {str(item.get("title", "")) for item in existing}
    for chapter in chapters:
        for description in re.findall(r"\[VISUAL:\s*(.*?)\]", chapter.get("body") or "", re.I | re.S):
            description = re.sub(r"\s+", " ", description).strip()
            if not description:
                continue
            requested_words=_meaningful_words(description)
            already_illustrated=False
            for visual in visuals:
                caption=str(visual.get("caption","")).lower()
                caption_words=_meaningful_words(caption)
                if len(requested_words & caption_words) >= min(2,max(1,len(requested_words))) and Path(visual.get("file_path","")).is_file():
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
            if title not in known_titles:
                db.add_task(project_id, title, notes)
                known_titles.add(title)
                db.log(project_id, f"Visual request created for chapter {chapter['number']}: {description}")
    return db.rows("SELECT * FROM tasks WHERE project_id=? AND (status='pending' OR title LIKE 'Visual needed:%') ORDER BY id", (project_id,))


def attach_upload_to_request(db, project_id: int, filename: str, file_path: str, user_context: str = "") -> int:
    """Associate a user upload with the most relevant pending visual request."""
    tasks = db.rows(
        "SELECT id,title,notes FROM tasks WHERE project_id=? AND status='pending' AND title LIKE 'Visual needed:%' ORDER BY id",
        (project_id,),
    )
    context = user_context + " " + filename
    context_words = _meaningful_words(context)
    selected = None
    if tasks:
        scored = [
            (len(context_words & _meaningful_words(task["title"] + " " + task["notes"])), task)
            for task in tasks
        ]
        best_score, best_task = max(scored, key=lambda item: item[0])
        required = min(2, max(1, len(_meaningful_words(best_task["title"]))))
        if best_score >= required:
            selected = best_task
    caption = user_context.strip()[:400] or (selected["title"] if selected else "User-provided project visual")
    visual_id = db.add_visual(project_id, filename, file_path, caption, "")
    if selected:
        db.execute("UPDATE tasks SET status='completed',updated_at=CURRENT_TIMESTAMP WHERE id=?", (selected["id"],))
        db.log(project_id, f"User supplied visual attached to request: {selected['title']}")
    return visual_id



def annotate_screenshot(image_path: str, analysis_text: str, output_path: str) -> bool:
    """Overlay cautious, model-suggested callouts when valid high-confidence boxes are returned."""
    import json
    import re
    from PIL import Image, ImageDraw, ImageFont

    raw = (analysis_text or "").strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        return False
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return False
    elements = payload.get("elements", []) if isinstance(payload, dict) else []
    selected = []
    for item in elements:
        if not isinstance(item, dict):
            continue
        box = item.get("box")
        label = str(item.get("label", "")).strip()[:65]
        try:
            confidence = float(item.get("confidence", 0))
            x, y, w, h = [float(value) for value in box]
        except (TypeError, ValueError):
            continue
        if not label or confidence < 0.75 or not all(0 <= value <= 1 for value in (x, y, w, h)):
            continue
        if w <= 0 or h <= 0 or x + w > 1.02 or y + h > 1.02:
            continue
        selected.append((label, x, y, w, h, confidence))
    if not selected:
        return False
    image = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=max(16, image.width // 75))
    except TypeError:
        font = ImageFont.load_default()
    width, height = image.size
    for index, (label, x, y, w, h, confidence) in enumerate(selected[:4], 1):
        left, top = int(x * width), int(y * height)
        right, bottom = int((x + w) * width), int((y + h) * height)
        draw.rounded_rectangle((left, top, right, bottom), radius=10, outline="#e6bd73", width=max(4, width // 350))
        radius = max(18, width // 45)
        cx, cy = left, top
        draw.ellipse((cx-radius, cy-radius, cx+radius, cy+radius), fill="#e6bd73", outline="#17243a", width=3)
        number = str(index)
        bounds = draw.textbbox((0, 0), number, font=font)
        draw.text((cx-(bounds[2]-bounds[0])/2, cy-(bounds[3]-bounds[1])/2), number, fill="#17243a", font=font)
        label_y = min(height - 44, 18 + (index - 1) * 42)
        label_box = (18, label_y, min(width - 18, 18 + int(width * .42)), label_y + 34)
        draw.rounded_rectangle(label_box, radius=8, fill="#17243a", outline="#e6bd73", width=2)
        draw.text((label_box[0] + 10, label_box[1] + 10), f"{index}. {label}"[:55], fill="#fff4d9", font=font)
        draw.line((label_box[2], label_box[1] + 17, cx, cy), fill="#f1c36f", width=max(3, width // 500))
    image.save(output_path, format="PNG", optimize=True)
    return True


def capture_chat_visual_requests(db, project_id: int, response: str) -> str:
    """Persist screenshot requests emitted during a conversation and render them as clear chat prompts."""
    def replace(match):
        description = re.sub(r"\s+", " ", match.group(1)).strip()
        if not description:
            return ""
        title = "Visual needed: " + description[:150]
        notes = (
            "Requested during the YOBRIX conversation.\n"
            f"Exact visual requested: {description}\n"
            "Open the named official website or application page, capture the relevant screen, "
            "hide personal information, then upload the screenshot in this conversation."
        )
        exists = db.row(
            "SELECT id FROM tasks WHERE project_id=? AND title=? AND status='pending'",
            (project_id, title),
        )
        if not exists:
            db.add_task(project_id, title, notes)
            db.log(project_id, "YOBRIX requested a user screenshot: " + description)
        return "**📸 Screenshot needed:** " + description
    return re.sub(r"\[VISUAL:\s*(.*?)\]", replace, response or "", flags=re.I | re.S)
