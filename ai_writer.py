"""Evidence-bounded chapter drafting with explicit source context and limitations."""
from ai_providers import complete, complete_for_task
import re
from database import ResearchDB

SYSTEM="""You are the lead nonfiction author, teacher, instructional designer and developmental editor for YOBRIX AI.
Write a genuinely useful, polished chapter for the exact audience in the project brief. Assume the reader may be a beginner or student: explain unfamiliar terms in plain language before using them, build ideas in a logical sequence, and define acronyms on first use.
Use a clear editorial hierarchy in Markdown: ## for major sections, ### for subsections, and descriptive headings that explain the question or task being covered. Avoid generic filler headings.
Where the topic supports it, include a short learning outcome, step-by-step explanations, worked examples, realistic scenarios, common mistakes, practical checklists, recap points and review questions. Explain why each step matters, not only what to do.
Use tables only when they genuinely clarify comparisons or structured information. Use concise callout labels such as IMPORTANT, EXAMPLE, KEY IDEA and CAUTION where useful.
Suggest a visual only when it improves understanding, using a standalone placeholder exactly like [VISUAL: a concise description of the diagram, screenshot or illustration needed]. Never claim an image has been found or inserted. Do not invent image sources.
Use ONLY the supplied project brief and evidence records for factual claims. Do not invent facts, dates, legal requirements, steps, statistics, quotations, URLs or citations.
For beginner guides involving water, electricity, heat, machinery, chemicals or other hazards, put safety and supervision before technique. Do not provide dangerous DIY operational instructions; keep hazardous work at a safe educational overview and direct readers to qualified instructors or professionals. For swimming, require a supervised, lifeguarded learning environment and never encourage swimming alone.
Every factual paragraph must include one or more source markers exactly as [S123] using supplied IDs. Do not cite a source unless the supplied record supports the claim.
If evidence is insufficient, insert a clearly labelled RESEARCH GAP and specify exactly what evidence is needed. Distinguish official requirements from commentary and practical suggestions. Preserve contradictions as unresolved notes.
Do not reproduce long copyrighted passages; synthesize in original language. Never imply a source says something not present in its supplied evidence.
Finish with a concise chapter recap and a few reader review questions when appropriate. Return clean Markdown only."""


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

Write a substantial, well-organised chapter that fulfils the objective and is genuinely understandable to the stated audience. Do not pad it with generic prose. Start with a short orientation to what the reader will learn. Use question-led, descriptive section headings where they help a learner. Include step-by-step instructions only when the evidence supports each step; include a worked example or practical scenario only when the supplied evidence supports it. Add a small checklist or recap when useful. Use [VISUAL: ...] placeholders for genuinely helpful diagrams or screenshots, without pretending the image exists. Finish with "Evidence limitations and research still needed", then a short recap and review questions. Use only supplied evidence and source IDs. Never fabricate detail."""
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
        if chapter["body"] and chapter["status"] in {"ai_draft_needs_review", "ai_revised_needs_review", "user_draft_needs_review"}:
            completed.append({"chapter":chapter["number"],"title":chapter["title"],"characters":len(chapter["body"]),"resumed":True})
            continue
        text=draft_chapter_with_ai(db,pid,chapter["id"],provider,api_key,model,provider_configs,allow_fallback,task_routes)
        completed.append({"chapter":chapter["number"],"title":chapter["title"],"characters":len(text),"resumed":False})
    db.save_checkpoint(pid,"ai_book_draft_complete",f"AI draft generated for {len(completed)} chapters",
                       {"provider":provider,"chapters":completed})
    return completed
