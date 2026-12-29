"""Generate simple, clearly labelled instructional flow diagrams from authored steps."""
from __future__ import annotations

import re
import textwrap
from pathlib import Path


def _steps(body: str) -> list[str]:
    found = []
    for line in (body or "").splitlines():
        match = re.match(r"^\s*(?:[-*]\s*)?(?:Step\s+\d+[:.)-]?\s*|\d+[.)]\s+)(.+)$", line.strip(), re.I)
        if match:
            value = re.sub(r"[*_`]", "", match.group(1)).strip()
            if len(value) > 12:
                found.append(value)
    return found[:8]


def _render(path: Path, title: str, steps: list[str]) -> None:
    from PIL import Image, ImageDraw, ImageFont

    width = 1400
    box_height = 142
    gap = 62
    top = 210
    height = top + len(steps) * (box_height + gap) + 100
    image = Image.new("RGB", (width, height), "#101a2b")
    draw = ImageDraw.Draw(image)
    try:
        title_font = ImageFont.load_default(size=42)
        body_font = ImageFont.load_default(size=31)
        small_font = ImageFont.load_default(size=24)
    except TypeError:
        title_font = body_font = small_font = ImageFont.load_default()
    draw.rounded_rectangle((55, 45, width - 55, 150), radius=26, fill="#1d304b", outline="#d6bd83", width=3)
    draw.text((90, 78), title[:65], fill="#f4e7c7", font=title_font)
    for index, step in enumerate(steps):
        y = top + index * (box_height + gap)
        x1, x2 = 150, width - 150
        draw.rounded_rectangle((x1, y, x2, y + box_height), radius=24,
                               fill="#1b2d45", outline="#54cfe0", width=4)
        draw.ellipse((x1 + 25, y + 35, x1 + 92, y + 102), fill="#d6bd83")
        label = str(index + 1)
        bounds = draw.textbbox((0, 0), label, font=title_font)
        draw.text((x1 + 58 - (bounds[2] - bounds[0]) / 2,
                   y + 68 - (bounds[3] - bounds[1]) / 2),
                  label, fill="#111b2b", font=title_font)
        lines = textwrap.wrap(step, width=66)[:2]
        for line_index, line in enumerate(lines):
            draw.text((x1 + 125, y + 39 + line_index * 43), line, fill="#edf4ff", font=body_font)
        if index < len(steps) - 1:
            cx = width // 2
            start_y = y + box_height + 7
            end_y = y + box_height + gap - 9
            draw.line((cx, start_y, cx, end_y), fill="#d6bd83", width=7)
            draw.polygon([(cx - 17, end_y - 18), (cx + 17, end_y - 18), (cx, end_y + 7)], fill="#d6bd83")
    draw.text((60, height - 55), "YOBRIX AI  ·  ILLUSTRATIVE LEARNING DIAGRAM  ·  Follow the chapter instructions and source notes.",
              fill="#9db3cc", font=small_font)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)


def generate_chapter_diagrams(db, project_id: int) -> list[dict]:
    """Create diagrams only from explicit ordered steps already present in chapter drafts."""
    chapters = db.rows(
        "SELECT id,number,title,body FROM chapters WHERE project_id=? ORDER BY number",
        (project_id,),
    )
    visuals = db.rows("SELECT filename,caption,file_path FROM visual_evidence WHERE project_id=?", (project_id,))
    existing_captions = {str(item.get("caption", "")).lower() for item in visuals if Path(item.get("file_path", "")).is_file()}
    output = []
    folder = Path("data") / "visual_evidence" / str(project_id)
    for chapter in chapters:
        steps = _steps(chapter.get("body") or "")
        if len(steps) < 3:
            continue
        caption = f"Step-by-step flow diagram for {chapter['title']}"
        if caption.lower() in existing_captions:
            continue
        target = folder / f"chapter-{chapter['number']}-learning-flow.png"
        try:
            _render(target, chapter["title"], steps)
            db.add_visual(project_id, target.name, str(target), caption, "")
            body = chapter.get("body") or ""
            marker = f"[VISUAL: {caption}]"
            if marker not in body:
                body = body.rstrip() + "\n\n" + marker
                db.execute("UPDATE chapters SET body=? WHERE id=?", (body, chapter["id"]))
            db.log(project_id, f"Generated an illustrative process diagram for chapter {chapter['number']}: {chapter['title']}.")
            output.append({"chapter": chapter["number"], "title": chapter["title"], "path": str(target)})
        except Exception as exc:
            db.log(project_id, f"Could not generate diagram for chapter {chapter['number']}: {exc}", "warning")
    if output:
        db.save_checkpoint(project_id, "instructional_diagrams",
                           f"Generated {len(output)} chapter process diagram(s) from authored step sequences.",
                           {"diagrams": output})
    return output
