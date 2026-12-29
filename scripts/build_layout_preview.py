"""Build a clearly labelled PDF layout preview using the real YOBRIX publisher."""
from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import ResearchDB
from diagram_generator import generate_chapter_diagrams
from ebook_layout import build_pdf


def main():
    root = Path("artifacts")
    root.mkdir(parents=True, exist_ok=True)
    db = ResearchDB(Path("data") / "layout_preview.sqlite3")
    db.initialize()
    project_id = db.create_project(
        "YOBRIX AI — Ebook Layout Preview",
        "A sample learning guide demonstrating the publishing design",
        "Readers evaluating the YOBRIX ebook layout",
        "Illustrative layout preview only. The sample text and example.org source links are placeholders, not researched guidance.",
    )
    sources = [
        ("Illustrative source A", "https://example.org/source-a", "official"),
        ("Illustrative source B", "https://example.org/source-b", "documentation"),
    ]
    for title, url, source_type in sources:
        sid = db.add_source(project_id, title, url, source_type,
                            "Placeholder record used only to demonstrate linked citation layout.")
        db.execute("UPDATE sources SET status='processed',summary=? WHERE id=?",
                   ("Placeholder source summary for layout testing.", sid))
    chapters = [
        (
            "How to use this book",
            "Explain the structure of the preview.",
            "This front-matter section demonstrates how a short introduction appears before the first chapter. "
            "The example citations [S1] are placeholders and do not support real-world instructions."
        ),
        (
            "Start with a clear learning goal",
            "Define the outcome, reader and scope before planning the lessons.",
            "## What a useful goal looks like\n\n"
            "A good learning guide starts with a specific outcome. Readers should know what they will be able to understand or do. [S1]\n\n"
            "1. Describe the outcome in plain language.\n"
            "2. Identify what a beginner already needs to know.\n"
            "3. Decide how the reader will check their progress.\n\n"
            "| Planning item | Example |\n|---|---|\n| Outcome | Complete a small project |\n| Reader | Complete beginner |\n| Evidence | A finished result and checklist |\n\n"
            "[VISUAL: Step-by-step flow diagram for Build a learning plan]"
        ),
        (
            "Prepare the learning materials",
            "Show how preparation, resources and checks can be presented.",
            "## Prepare before starting\n\n"
            "Preparation reduces confusion and helps the reader understand what is needed before the main task. [S2]\n\n"
            "- List required materials.\n- Explain the purpose of each item.\n- Separate essential items from optional extras.\n\n"
            "### Check the setup\n\n"
            "Use a simple checklist and record any missing information. This preview deliberately uses a placeholder screenshot request below.\n\n"
            "[VISUAL: Screenshot of a sample project workspace showing the preparation checklist]"
        ),
        (
            "Check the result and improve",
            "Demonstrate review, troubleshooting and source-linked guidance.",
            "## Review the result\n\n"
            "A learning guide should tell readers what a successful result looks like and what to do when the result differs. [S1] [S2]\n\n"
            "1. Compare the result with the stated goal.\n"
            "2. Record what worked and what did not.\n"
            "3. Repeat the relevant practice step and check again.\n\n"
            "RESEARCH GAP: This is a design preview. Replace this note with verified topic-specific evidence before publication."
        ),
    ]
    for number, (title, objective, body) in enumerate(chapters, 1):
        db.execute(
            "INSERT INTO chapters(project_id,number,title,objective,body,status) VALUES(?,?,?,?,?,?)",
            (project_id, number, title, objective, body, "sample_preview"),
        )
    generate_chapter_diagrams(db, project_id)
    sources_rows = db.rows("SELECT * FROM sources WHERE project_id=? ORDER BY id", (project_id,))
    visuals = db.list_visuals(project_id)
    destination = root / "yobrix-ebook-layout-preview.pdf"
    build_pdf(destination, db.project(project_id),
              db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number", (project_id,)),
              sources_rows, visuals)
    print(f"Created {destination} ({destination.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
