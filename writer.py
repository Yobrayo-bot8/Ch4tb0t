"""Baseline evidence-template writer. Not a substitute for AI-assisted editorial drafting."""
from database import ResearchDB
from analyzer import analyze
DEFAULT_OUTLINE=[
("Introduction","Explain the topic, intended reader, scope and how to use the guide."),
("Foundations and key concepts","Define essential terms and explain the system behind the topic."),
("Getting started","Describe prerequisites, documents and preparation."),
("Step-by-step process","Present the main workflow using supported evidence."),
("Common situations and examples","Explain common cases and practical examples."),
("Problems, mistakes and solutions","Cover errors, limitations and troubleshooting."),
("Updates and good practice","Explain responsibilities and time-sensitive details."),
("Conclusion and reference guide","Summarize actions, unresolved issues and sources.")]
def create_outline(db:ResearchDB,pid:int):
    db.project(pid)
    for number,(title,objective) in enumerate(DEFAULT_OUTLINE,1):
        db.execute("INSERT OR IGNORE INTO chapters(project_id,number,title,objective) VALUES(?,?,?,?)",(pid,number,title,objective))
    db.save_checkpoint(pid,"outline","Baseline practical-guide outline created")
    return db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number",(pid,))
def draft_chapters(db:ResearchDB,pid:int):
    report=analyze(db,pid); findings=report["findings"]
    chapters=db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number",(pid,))
    if not findings:raise RuntimeError("No extracted evidence yet. Research sources first.")
    for chapter in chapters:
        selected=findings[(chapter["number"]-1)::max(1,len(chapters))]
        paragraphs=[f"## {chapter['title']}\n\n{chapter['objective']}\n\nWORKING DRAFT — evidence candidates below require editorial and factual review."]
        for item in selected:
            sid=item["source_id"]
            paragraphs.append(f"### Evidence candidate\n{item['detail'] or item['claim']} [S{sid}]")
        if not selected:paragraphs.append("RESEARCH GAP: no evidence candidate has been assigned to this chapter.")
        body="\n\n".join(paragraphs)
        db.execute("UPDATE chapters SET body=?,status='drafted' WHERE id=?",(body,chapter["id"]))
        db.save_checkpoint(pid,"drafting",f"Working draft created for chapter {chapter['number']}")
    return len(chapters)
