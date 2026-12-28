import re
from database import ResearchDB
def verify(db:ResearchDB,pid:int):
    chapters=db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number",(pid,))
    sources=db.rows("SELECT id,url,status,error FROM sources WHERE project_id=?",(pid,))
    source_ids={s["id"] for s in sources}; issues=[]
    if not sources:issues.append("No sources have been recorded.")
    failed=sum(s["status"]=="failed" for s in sources)
    if failed:issues.append(f"{failed} source(s) failed extraction.")
    for chapter in chapters:
        if not chapter["body"].strip():issues.append(f"Chapter {chapter['number']} has no draft.")
        for sid in re.findall(r"\[S(\d+)\]",chapter["body"]):
            if int(sid) not in source_ids:issues.append(f"Chapter {chapter['number']} cites missing source S{sid}.")
    return {"passed":not issues,"issues":issues,"chapter_count":len(chapters),"source_count":len(sources),"processed_sources":sum(s["status"]=="processed" for s in sources),
            "limitation":"Structural checks only; this does not verify factual accuracy, source quality, freshness or citation support."}
