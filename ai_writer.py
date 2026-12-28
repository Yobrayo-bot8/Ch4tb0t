"""Evidence-bounded chapter drafting with explicit source context and limitations."""
from ai_providers import complete, complete_for_task
import re
from database import ResearchDB

SYSTEM="""You are an exacting nonfiction editor. Write a clear, detailed chapter using ONLY the supplied project brief and evidence records.
Do not invent facts, dates, legal requirements, steps, statistics, quotations, URLs or citations.
Every factual paragraph must include one or more source markers exactly as [S123] using supplied IDs.
If evidence is insufficient, insert a clearly labelled RESEARCH GAP and specify what evidence is needed.
Distinguish official requirements from commentary and practical suggestions. Preserve contradictions as unresolved notes.
Do not reproduce long copyrighted passages; synthesize in original language. Never imply a source says something not present in its supplied evidence.
Return Markdown only."""
def _relevant_evidence(chapter,evidence,limit=35):
    stop={"this","that","with","from","what","when","where","which","about","their","there","these","those","into","your","will","should","could","would","using","guide","chapter","explain","cover"}
    target=set(re.findall(r"[a-z0-9]{3,}",(chapter.get("title","")+" "+chapter.get("objective","")).lower()))-stop
    ranked=[]
    for item in evidence:
        words=set(re.findall(r"[a-z0-9]{3,}"," ".join(str(item.get(k,"")) for k in ("claim","detail","excerpt","title")).lower()))
        ranked.append((len(target&words),item))
    ranked.sort(key=lambda pair:pair[0],reverse=True)
    chosen=[item for score,item in ranked if score>0][:limit]
    return chosen or evidence[:min(limit,len(evidence))]

def _generate(prompt,provider,api_key,model,provider_configs,allow_fallback,task_routes=None):
    if provider_configs:
        return complete_for_task("chapter_drafting",provider_configs,prompt,
            preferred_provider=provider,model_overrides={provider:model or ""},
            task_routes=task_routes,system=SYSTEM,allow_fallback=allow_fallback)
    return complete(provider,api_key,prompt,model,SYSTEM),provider,model or ""

def draft_chapter_with_ai(db:ResearchDB,pid:int,chapter_id:int,provider:str,api_key:str="",model:str|None=None,
                          provider_configs=None,allow_fallback=True,task_routes=None):
    project=db.project(pid)
    chapter=db.row("SELECT * FROM chapters WHERE id=? AND project_id=?",(chapter_id,pid))
    if not chapter: raise ValueError("Chapter not found in this project.")
    evidence=db.rows("""SELECT f.id,f.source_id,f.claim,f.detail,f.confidence,f.evidence,s.title,s.url,s.source_type,s.published_at,s.excerpt
                        FROM findings f LEFT JOIN sources s ON s.id=f.source_id
                        WHERE f.project_id=? ORDER BY f.id""",(pid,))
    if not evidence: raise ValueError("No evidence records available.")
    records=[{"source_id":e["source_id"],"claim":e["claim"],"detail":e["detail"],"confidence":e["confidence"],
              "source_title":e["title"],"url":e["url"],"published_at":e["published_at"],"excerpt":(e["excerpt"] or "")[:1800]} for e in evidence]
    compact=_relevant_evidence(chapter,records,limit=35)
    prompt=f"""PROJECT: {project['name']}
TOPIC: {project['topic']}
AUDIENCE: {project['audience']}
PURPOSE: {project['purpose']}
CHAPTER: {chapter['title']}
CHAPTER OBJECTIVE: {chapter['objective']}

EVIDENCE RECORDS (extractive candidates; verify against original pages):
{compact}

Write a comprehensive chapter draft for this objective. Use only the supplied evidence. Add a final section called "Evidence limitations and research still needed". Cite source markers only when supported by the supplied record. Do not fabricate detail."""
    text,used_provider,used_model=_generate(prompt,provider,api_key,model,provider_configs,allow_fallback,task_routes)
    db.execute("UPDATE chapters SET body=?,status='ai_draft_needs_review' WHERE id=?",(text,chapter_id))
    db.save_checkpoint(pid,"ai_drafting",f"AI draft generated for chapter {chapter['number']}",
                       {"provider":used_provider,"model":used_model,"chapter_id":chapter_id})
    return text

def draft_all_chapters_with_ai(db:ResearchDB,pid:int,provider:str,api_key:str="",model:str|None=None,
                               provider_configs=None,allow_fallback=True,task_routes=None):
    chapters=db.rows("SELECT id,number,title,body,status FROM chapters WHERE project_id=? ORDER BY number",(pid,))
    if not chapters: raise ValueError("Create the chapter outline before drafting.")
    completed=[]
    for chapter in chapters:
        if chapter["body"] and chapter["status"]=="ai_draft_needs_review":
            completed.append({"chapter":chapter["number"],"title":chapter["title"],"characters":len(chapter["body"]),"resumed":True})
            continue
        text=draft_chapter_with_ai(db,pid,chapter["id"],provider,api_key,model,provider_configs,allow_fallback,task_routes)
        completed.append({"chapter":chapter["number"],"title":chapter["title"],"characters":len(text),"resumed":False})
    db.save_checkpoint(pid,"ai_book_draft_complete",f"AI draft generated for {len(completed)} chapters",
                       {"provider":provider,"chapters":completed})
    return completed
