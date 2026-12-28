"""Multi-source research coordinator with resumable source-level checkpoints."""
from __future__ import annotations
import re
from urllib.parse import urlparse
from database import ResearchDB
from extractor import extract_url
from source_registry import normalize

def discover(query,limit=12):
    """Use the replaceable public-web search connector."""
    from web_search import search_web
    return search_web(query, limit)

def _summary(text,max_chars=2400):
    parts=[re.sub(r"\s+"," ",p).strip() for p in re.split(r"(?<=[.!?])\s+|\n+",text) if len(p.strip())>65]
    return " ".join(parts[:14])[:max_chars]

def discover_all(query,limit=12,include_academic=True,include_official=True,include_video=True):
    """Collect from independent free discovery endpoints; connector failures are recorded, not fatal."""
    results=[]; errors=[]
    try: results.extend(discover(query,limit))
    except Exception as exc: errors.append("web search: "+str(exc))
    if include_academic:
        try:
            from academic_research import search_academic
            results.extend(search_academic(query,min(limit,10)))
        except Exception as exc: errors.append("Crossref: "+str(exc))
    if include_official:
        try:
            from official_sources import search_official
            results.extend(search_official(query,min(limit,10)))
        except Exception as exc: errors.append("official search: "+str(exc))
    if include_video:
        try:
            from youtube_research import search_youtube
            results.extend(search_youtube(query,min(limit,8)))
        except Exception as exc: errors.append("YouTube discovery: "+str(exc))
    unique={}
    for item in results:
        clean=normalize(item)
        if clean and clean["url"] not in unique:unique[clean["url"]]=clean
    return list(unique.values()),errors

def _research_pass(db:ResearchDB,pid:int,query:str,urls=None,limit=12,queries=None,
                     crawl_pages=12,crawl_depth=1,include_academic=True,include_official=True,include_video=True):
    """Search, expand public same-site links, extract accessible material and checkpoint every source."""
    db.project(pid)
    search_queries=list(dict.fromkeys(q.strip() for q in (queries or [query]) if q and q.strip()))
    candidates=[]
    errors=[]
    for url in urls or []:
        lower=url.lower().split("?")[0]
        if lower.endswith((".rss",".xml")) or "/feed" in lower or "rss" in lower:
            try:
                from rss_research import read_feed
                candidates.extend(read_feed(url,limit=40))
            except Exception as exc:errors.append("RSS feed "+url+": "+str(exc))
            continue
        item=normalize({"url":url,"title":url})
        if item:candidates.append(item)
    for q in search_queries:
        db.log(pid,"Starting source discovery for research question: "+q)
        db.log(pid,"Checking public web search results.")
        if include_academic: db.log(pid,"Searching Crossref academic metadata.")
        if include_official: db.log(pid,"Searching official and government sources.")
        if include_video: db.log(pid,"Searching YouTube for relevant public videos and accessible transcripts.")
        found,connector_errors=discover_all(q,limit,include_academic,include_official,include_video)
        candidates.extend(found);errors.extend(connector_errors)
        # Record each discovered source with its domain and URL so the activity feed
        # can show where the research is actually looking, not just a generic status.
        for item in found:
            url=item.get("url","")
            domain=urlparse(url).netloc.lower().removeprefix("www.")
            title=(item.get("title") or url).strip()
            kind=item.get("source_type","web")
            db.log(pid,f"Found candidate [{kind}] {title} · {domain} · {url}")
        for error in connector_errors:
            db.log(pid,"Connector issue: "+str(error),"warning")
        db.save_checkpoint(pid,"discovery",f"Discovered {len(found)} candidate sources for one research question",{"query":q,"connector_errors":connector_errors})
    # Bounded same-domain crawl from a small set of initial website URLs.
    seeds=[x["url"] for x in candidates if x.get("source_type") in {"website","official"}][:5]
    if seeds and crawl_pages:
        try:
            from website_crawler import crawl
            crawled=crawl(seeds,max_pages=min(int(crawl_pages),40),max_depth=min(int(crawl_depth),2))
            candidates.extend(normalize(x) for x in crawled if normalize(x))
        except Exception as exc:errors.append("website crawler: "+str(exc))
    unique={}
    for item in candidates:
        clean=normalize(item)
        if clean:unique.setdefault(clean["url"],clean)
    db.save_checkpoint(pid,"discovery_complete",f"Collected {len(unique)} unique candidate URLs",{"queries":search_queries,"connector_errors":errors})
    attempted=processed=failed=skipped=0
    for url,item in unique.items():
        existing=db.row("SELECT id,status FROM sources WHERE project_id=? AND url=? ORDER BY id DESC LIMIT 1",(pid,url))
        if existing and existing["status"]=="processed":
            skipped+=1;continue
        sid=existing["id"] if existing else db.add_source(pid,item.get("title",""),url,item.get("source_type","website"))
        db.execute("UPDATE sources SET status='processing',error='',source_type=?,accessed_at=CURRENT_TIMESTAMP WHERE id=?",(item.get("source_type","website"),sid))
        attempted+=1
        try:
            if item.get("source_type")=="video":
                from youtube_research import get_transcript
                text=get_transcript(url)
                if len(text)<100:raise ValueError("Accessible transcript is too short to use")
                import hashlib
                doc={"title":item.get("title") or url,"text":text,"hash":hashlib.sha256(text.encode()).hexdigest(),"published_at":None}
            else:doc=extract_url(url)
            summary=_summary(doc["text"])
            db.execute("UPDATE sources SET title=?,status='processed',summary=?,excerpt=?,content_hash=?,error='',published_at=? WHERE id=?",
                       (doc.get("title") or item.get("title") or url,summary,doc["text"][:12000],doc["hash"],doc.get("published_at"),sid))
            sentences=re.split(r"(?<=[.!?])\s+",summary)
            for sentence in sentences:
                sentence=sentence.strip()
                if len(sentence)>75:
                    db.execute("INSERT INTO findings(project_id,source_id,claim,detail,source_url,confidence,evidence) VALUES(?,?,?,?,?,?,?)",
                               (pid,sid,sentence[:300],sentence,url,"low","Extracted candidate; verify in full source before treating as a fact."))
            processed+=1
            domain=urlparse(url).netloc.lower().removeprefix("www.")
            db.log(pid,f"Extracted and saved source [S{sid}]: {doc.get('title') or url} · {domain} · {url}")
        except Exception as exc:
            failed+=1;db.execute("UPDATE sources SET status='failed',error=? WHERE id=?",(str(exc)[:500],sid))
            db.log(pid,f"Could not process {url}: {exc}","warning")
        db.save_checkpoint(pid,"extraction",f"Processed {processed}; failed {failed}; skipped {skipped}",{"last_url":url})
    db.save_checkpoint(pid,"research_run_complete","Source collection and extraction pass finished",{"candidate_count":len(unique),"attempted":attempted,"processed":processed,"failed":failed,"skipped":skipped,"connector_errors":errors})
    return {"candidates":len(unique),"attempted":attempted,"processed":processed,"failed":failed,"already_processed":skipped,"connector_errors":errors}


def research_project(db, pid, query, urls=None, limit=12, queries=None,
                     crawl_pages=12, crawl_depth=1, include_academic=True,
                     include_official=True, include_video=True, max_rounds=2):
    """Run a bounded follow-up research pass; each pass checkpoints and reuses saved sources."""
    max_rounds = max(1, min(int(max_rounds), 4))
    base_queries = list(dict.fromkeys(q.strip() for q in (queries or [query]) if q and q.strip()))
    totals = {"candidates": 0, "attempted": 0, "processed": 0, "failed": 0,
              "already_processed": 0, "connector_errors": [], "rounds": 0}
    for round_no in range(1, max_rounds + 1):
        round_queries = base_queries if round_no == 1 else [
            f"{q} official guidance exceptions recent updates practical examples"
            for q in base_queries
        ]
        db.save_checkpoint(pid, "research_round_started",
                           f"Starting bounded research round {round_no} of {max_rounds}",
                           {"round": round_no, "queries": round_queries})
        result = _research_pass(
            db, pid, query, urls=urls if round_no == 1 else None, limit=limit,
            queries=round_queries, crawl_pages=crawl_pages if round_no == 1 else 0,
            crawl_depth=crawl_depth, include_academic=include_academic,
            include_official=include_official, include_video=include_video)
        totals["rounds"] = round_no
        for key in ("candidates", "attempted", "processed", "failed", "already_processed"):
            totals[key] += result.get(key, 0)
        totals["connector_errors"].extend(result.get("connector_errors", []))
        db.save_checkpoint(pid, "research_round_complete",
                           f"Research round {round_no} complete",
                           {"round": round_no, **result})
        if round_no > 1 and result.get("processed", 0) == 0:
            break
    return totals
