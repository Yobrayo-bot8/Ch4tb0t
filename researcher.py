from __future__ import annotations
import re
from urllib.parse import urlparse
from extractor import extract_url
from database import ResearchDB

def discover(query, limit=12):
    """Search public web results; does not bypass access controls."""
    try:
        from ddgs import DDGS
    except ImportError:
        raise RuntimeError("Install search dependencies with pip install -r requirements.txt")
    results=[]
    with DDGS() as ddgs:
        for r in ddgs.text(query,max_results=limit):
            url=r.get("href") or r.get("url")
            if url and urlparse(url).scheme in ("http","https"):
                results.append({"url":url,"title":r.get("title",""),"snippet":r.get("body","")})
    return results

def _summary(text,max_chars=1600):
    parts=[re.sub(r"\s+"," ",p).strip() for p in re.split(r"(?<=[.!?])\s+|\n+",text) if len(p.strip())>65]
    return " ".join(parts[:8])[:max_chars]

def research_project(db:ResearchDB,pid:int,query:str,urls=None,limit=12,queries=None):
    """Resume-safe at source level: processed URLs are not re-fetched; failures can be retried."""
    db.project(pid)
    search_queries=list(dict.fromkeys([q.strip() for q in (queries or [query]) if q and q.strip()]))
    candidates=[{"url":u,"title":"","snippet":""} for u in (urls or [])]
    for q in search_queries:
        db.log(pid,"Searching: "+q)
        candidates.extend(discover(q,limit))
    db.save_checkpoint(pid,"discovery",f"Collected {len(candidates)} candidates",{"queries":search_queries})
    unique={}
    for item in candidates: unique.setdefault(item["url"],item)
    attempted=processed=failed=skipped=0
    for url,item in unique.items():
        existing=db.row("SELECT id,status FROM sources WHERE project_id=? AND url=? ORDER BY id DESC LIMIT 1",(pid,url))
        if existing and existing["status"]=="processed":
            skipped+=1; continue
        sid=existing["id"] if existing else db.add_source(pid,item.get("title",""),url)
        db.execute("UPDATE sources SET status='processing',error='' WHERE id=?",(sid,))
        attempted+=1
        try:
            doc=extract_url(url); summary=_summary(doc["text"])
            db.execute("UPDATE sources SET title=?,status='processed',summary=?,excerpt=?,content_hash=?,error='' WHERE id=?",
                       (doc["title"],summary,doc["text"][:2200],doc["hash"],sid))
            # Extractive snippets are evidence candidates, not independently verified facts.
            for sentence in re.split(r"(?<=[.!?])\s+",summary):
                sentence=sentence.strip()
                if len(sentence)>75:
                    db.execute("INSERT INTO findings(project_id,source_id,claim,detail,confidence,evidence) VALUES(?,?,?,?,?,?)",
                               (pid,sid,sentence[:240],sentence,"low",f"Extracted text; review against source {url}"))
            processed+=1; db.log(pid,f"Extracted source {sid}: {doc['title']}")
        except Exception as exc:
            failed+=1
            db.execute("UPDATE sources SET status='failed',error=? WHERE id=?",(str(exc)[:500],sid))
            db.log(pid,f"Could not process {url}: {exc}","warning")
        db.save_checkpoint(pid,"extraction",f"Processed {processed}; failed {failed}; skipped {skipped}",{"last_url":url})
    return {"candidates":len(unique),"attempted":attempted,"processed":processed,"failed":failed,"already_processed":skipped}
