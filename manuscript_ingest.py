"""Import an author's existing manuscript into the project workspace."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path


def _extract(filename: str, payload: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        from pypdf import PdfReader
        import io
        reader = PdfReader(io.BytesIO(payload))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        from docx import Document
        import io
        document = Document(io.BytesIO(payload))
        return "\n".join(
            ("# " if p.style and p.style.name == "Heading 1" else
             "## " if p.style and p.style.name == "Heading 2" else "") + p.text
            for p in document.paragraphs if p.text.strip()
        )
    if suffix in {".txt", ".md", ".markdown"}:
        return payload.decode("utf-8-sig", errors="replace")
    raise ValueError("Supported manuscript formats: PDF, DOCX, TXT and Markdown.")


def _sections(text: str):
    headings = list(re.finditer(r"(?m)^(#{1,3})\s+(.+?)\s*$", text))
    if not headings:
        return [("Imported manuscript draft", text.strip())] if text.strip() else []
    sections = []
    for index, match in enumerate(headings):
        start = match.end()
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        title = match.group(2).strip()
        body = text[start:end].strip()
        if body:
            sections.append((title, body))
    return sections


def ingest_manuscript(db, project_id: int, filename: str, payload: bytes) -> dict:
    text = _extract(filename, payload).strip()
    if len(text) < 120:
        raise ValueError("The uploaded file did not contain enough extractable text. Scanned PDFs may need OCR before import.")
    digest = hashlib.sha256(payload).hexdigest()
    url = "user-upload://" + digest
    existing = db.row("SELECT id FROM sources WHERE project_id=? AND url=?", (project_id, url))
    if existing:
        source_id = existing["id"]
    else:
        source_id = db.add_source(project_id, filename, url, "user_manuscript",
                                  "Author-provided manuscript; not an independent factual source.")
    db.execute(
        "UPDATE sources SET status='processed',summary=?,excerpt=?,content_hash=?,error='',accessed_at=CURRENT_TIMESTAMP WHERE id=?",
        (re.sub(r"\s+", " ", text)[:2400], text[:60000], digest, source_id),
    )
    sections = _sections(text)
    current = db.rows("SELECT number,title,body,status FROM chapters WHERE project_id=? ORDER BY number", (project_id,))
    # If the project only has an empty provisional outline, replace it with the author's
    # real chapter structure instead of appending a duplicate second table of contents.
    if current and not any(str(item.get("body", "")).strip() for item in current):
        db.execute("DELETE FROM chapters WHERE project_id=?", (project_id,))
        current = []
    next_number = max((int(item["number"]) for item in current), default=0) + 1
    added = []
    for title, body in sections:
        match = next((item for item in current if item["title"].strip().lower() == title.strip().lower()), None)
        if match:
            db.execute("UPDATE chapters SET body=?,status='user_draft_needs_review' WHERE project_id=? AND number=?",
                       (body, project_id, match["number"]))
            added.append({"number": match["number"], "title": title, "updated": True})
        else:
            number = next_number
            next_number += 1
            db.execute(
                "INSERT INTO chapters(project_id,number,title,objective,body,status) VALUES(?,?,?,?,?,?)",
                (project_id, number, title[:180], "Imported from the author's manuscript; review structure and evidence.", body, "user_draft_needs_review"),
            )
            added.append({"number": number, "title": title, "updated": False})
    db.save_checkpoint(project_id, "manuscript_imported",
                       f"Imported author manuscript {filename}: {len(text)} characters across {len(added)} section(s).",
                       {"source_id": source_id, "filename": filename, "characters": len(text), "sections": added})
    db.log(project_id, f"Imported the author's existing manuscript: {filename} · {len(text)} characters · {len(added)} section(s).")
    return {"source_id": source_id, "characters": len(text), "sections": added}
