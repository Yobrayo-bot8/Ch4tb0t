from pathlib import Path

from database import ResearchDB
from diagram_generator import generate_chapter_diagrams
from ebook_layout import build_pdf
from manuscript_ingest import ingest_manuscript
from research_gate import assess
from visual_workflow import attach_upload_to_request, sync_visual_requests


def _database(tmp_path):
    db = ResearchDB(tmp_path / "test.sqlite3")
    db.init()
    return db


def test_manuscript_import_replaces_empty_outline_and_preserves_sections(tmp_path):
    db = _database(tmp_path)
    pid = db.create_project("Draft review", "Learning guide", "Beginners", "Review an existing draft")
    db.execute("INSERT INTO chapters(project_id,number,title,objective) VALUES(?,?,?,?)",
               (pid, 1, "Old provisional chapter", "Placeholder"))
    manuscript = (
        "# My learning guide\n\nOpening note for the reader.\n\n"
        "## Preparation\n\n" + ("Prepare the required materials and understand the prerequisites. " * 8) +
        "\n\n## Main workflow\n\n" + ("Follow each stage carefully and check the expected result. " * 8)
    ).encode()
    result = ingest_manuscript(db, pid, "my-draft.md", manuscript)
    chapters = db.rows("SELECT number,title,body,status FROM chapters WHERE project_id=? ORDER BY number", (pid,))
    assert result["characters"] > 120
    assert [item["title"] for item in chapters] == ["My learning guide", "Preparation", "Main workflow"]
    assert all(item["status"] == "user_draft_needs_review" for item in chapters)
    assert db.row("SELECT source_type FROM sources WHERE id=?", (result["source_id"],))["source_type"] == "user_manuscript"


def test_author_manuscript_does_not_count_as_independent_research(tmp_path):
    db = _database(tmp_path)
    pid = db.create_project("Evidence check", "Topic", "Beginners", "Purpose")
    sid = db.add_source(pid, "Author draft", "user-upload://draft", "user_manuscript")
    db.execute("UPDATE sources SET status='processed' WHERE id=?", (sid,))
    report = assess(db, pid, {"questions": []})
    assert report["processed_sources"] == 0
    assert not report["checks"]["at_least_five_processed_sources"]


def test_step_diagram_is_generated_and_satisfies_matching_visual_request(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    db = _database(tmp_path)
    pid = db.create_project("Registration guide", "Registration", "Beginners", "Teach the process")
    body = (
        "## Complete the process\n\n"
        "1. Open the official registration website.\n"
        "2. Select the correct registration service.\n"
        "3. Enter the required information and review it.\n"
        "4. Submit and save the confirmation.\n"
        "[VISUAL: Step-by-step flow diagram for Complete the process]"
    )
    db.execute("INSERT INTO chapters(project_id,number,title,objective,body) VALUES(?,?,?,?,?)",
               (pid, 1, "Complete the process", "Teach the workflow", body))
    diagrams = generate_chapter_diagrams(db, pid)
    assert len(diagrams) == 1
    assert Path(diagrams[0]["path"]).is_file()
    pending = sync_visual_requests(db, pid)
    assert not pending


def test_screenshot_request_can_be_fulfilled_by_uploaded_image(tmp_path):
    from PIL import Image

    db = _database(tmp_path)
    pid = db.create_project("KRA guide", "KRA PIN", "Beginners", "Teach registration")
    db.execute("INSERT INTO chapters(project_id,number,title,objective,body) VALUES(?,?,?,?,?)",
               (pid, 1, "Apply for a PIN", "Explain the application", 
                "[VISUAL: Screenshot of the KRA iTax PIN registration application page]"))
    tasks = sync_visual_requests(db, pid)
    assert len(tasks) == 1
    image_path = tmp_path / "kra-screen.png"
    Image.new("RGB", (800, 600), "white").save(image_path)
    attach_upload_to_request(db, pid, "kra-screen.png", str(image_path),
                             "Screenshot of the KRA iTax PIN registration application page")
    task = db.row("SELECT status FROM tasks WHERE id=?", (tasks[0]["id"],))
    assert task["status"] == "completed"


def test_pdf_layout_renders_structured_ebook(tmp_path):
    db = _database(tmp_path)
    pid = db.create_project("Sample learning guide", "A sample topic", "Complete beginners",
                            "Teach a practical skill in clear stages")
    source_id = db.add_source(pid, "Official documentation", "https://example.org/guide", "official")
    db.execute("UPDATE sources SET status='processed' WHERE id=?", (source_id,))
    chapters = [
        {"number": 1, "title": "Foundations", "body":
         "## What you will learn\n\nThis chapter introduces the subject [S1].\n\n"
         "1. Start with the first step.\n2. Check the result.\n3. Continue to the next stage.\n\n"
         "| Item | Purpose |\n|---|---|\n| Preparation | Get ready |\n| Review | Check work |\n\n"
         "[VISUAL: Screenshot of the application screen]"},
        {"number": 2, "title": "Practice", "body":
         "## A worked example\n\nPractice the method and compare your result with the reference [S1]."},
    ]
    for chapter in chapters:
        db.execute("INSERT INTO chapters(project_id,number,title,objective,body,status) VALUES(?,?,?,?,?,?)",
                   (pid, chapter["number"], chapter["title"], "Teach the topic",
                    chapter["body"], "ai_draft_needs_review"))
    destination = tmp_path / "sample.pdf"
    build_pdf(destination, db.project(pid), chapters,
              db.rows("SELECT * FROM sources WHERE project_id=?", (pid,)), [])
    assert destination.is_file()
    assert destination.stat().st_size > 5000
    assert destination.read_bytes().startswith(b"%PDF")
