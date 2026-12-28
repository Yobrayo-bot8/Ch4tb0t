import re
from database import ResearchDB
def verify(db:ResearchDB,pid:int):
    chapters=db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number",(pid,))
    sources=db.rows("SELECT id,url,status,error FROM sources WHERE project_id=?",(pid,))
    source_ids={s["id"] for s in sources}; issues=[]
    if not sources:issues.append("No sources have been recorded.")
    failed=sum(s["status"]=="failed" for s in sources)
    if failed:issues.append(f"{failed} source(s) failed extraction.")
    citation_counts = {}
    for chapter in chapters:
        body = chapter["body"] or ""
        if not body.strip():
            issues.append(f"Chapter {chapter['number']} has no draft.")
        markers = re.findall(r"\\[S(\\d+)\\]", body)
        citation_counts[chapter["number"]] = len(markers)
        if body.strip() and not markers and "RESEARCH GAP:" not in body:
            issues.append(f"Chapter {chapter['number']} has no source markers; review or add citations.")
        for sid in markers:
            if int(sid) not in source_ids:
                issues.append(f"Chapter {chapter['number']} cites missing source S{sid}.")
            else:
                source = next(item for item in sources if item["id"] == int(sid))
                if source["status"] != "processed":
                    issues.append(f"Chapter {chapter['number']} cites S{sid}, whose source is not processed.")
    return {"passed":not issues,"issues":issues,"chapter_count":len(chapters),"source_count":len(sources),"processed_sources":sum(s["status"]=="processed" for s in sources),"citation_counts":citation_counts,
            "limitation":"Structural checks only; this does not verify factual accuracy, source quality, freshness or citation support."}
