"""Autonomous, brief-driven research agent with a generic, dynamically selected toolbelt.

The model decides which discovery and retrieval tools to use for each brief. Tools are
capabilities, not a hard-coded list of niche-specific sources. All retrieved material is
public and access-respecting; search snippets are leads, never evidence.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

from ai_providers import complete_for_task, AIUnavailable
from source_registry import normalize

SYSTEM = """You are the autonomous research director for a nonfiction ebook project.
You must research the actual brief, not assume a niche or use a fixed source list.
Choose tools dynamically based on what each unanswered question needs.
Return JSON only, exactly one object with keys: thought, tool_calls, done, report.
tool_calls is an array of objects with keys name and arguments. Search calls must use a non-empty query string inside arguments, e.g. {"name":"search_web","arguments":{"query":"official Python Django tutorial","limit":6}}. Do not omit query or place it outside arguments.
Available tools:
- search_web(query, limit): broad public web discovery.
- search_academic(query, limit): scholarly metadata discovery; metadata is not full text.
- search_video(query, limit): discover relevant public videos; transcripts may be unavailable.
- open_url(url): retrieve and extract an accessible public page/document.
- follow_links(url, limit): discover relevant same-site public links from an already opened page.
- finish(report): no arguments; use done=true and a concise report.
Use only tools that help answer the current brief. You may call different tools across turns.
Search queries should be precise, varied, and reflect country, date, audience and subtopic when relevant.
Prefer primary/official sources for rules, procedures, specifications and current facts; use scholarly
research for scientific claims; use reputable independent sources for practical context.
Cross-check important claims. Follow citations/references when useful. Do not invent URLs,
source contents, publication dates, or findings. Search results are discovery leads only.
Do not repeatedly search the same query. Open promising sources and inspect their actual content.
Stop only when the key questions are sufficiently supported or clearly report remaining gaps.
Respect robots.txt, public access limits, copyright and rate limits. Never bypass logins, paywalls,
CAPTCHAs or technical restrictions. Do not claim a source was read unless open_url succeeded.
Limit each response to at most 3 tool calls. Keep the research focused and evidence-led.
"""

def _json_object(raw: str) -> dict:
    text = (raw or "").strip()
    text = re.sub(r"^\`\`\`(?:json)?\s*|\s*\`\`\`$", "", text, flags=re.I)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise ValueError("Research agent returned invalid JSON.")
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("Research agent response must be a JSON object.")
    return value

def _search_query(args):
    query = args.get("query") or args.get("search_query") or args.get("q")
    query = str(query or "").strip()
    if not query:
        raise ValueError("query is mandatory; pass a non-empty query field.")
    return query

def _tool_search_web(args):
    from web_search import search_web
    return search_web(_search_query(args), min(max(int(args.get("limit", 8)), 1), 12))

def _tool_search_google(args, provider_configs):
    """Use Google's hosted search grounding, avoiding direct outbound search-engine access."""
    cfg = provider_configs.get("gemini") or {}
    key = str(cfg.get("api_key", "")).strip()
    model = str(cfg.get("model", "")).strip() or "gemini-3.5-flash-lite"
    if not key:
        raise RuntimeError("Google Search grounding needs the configured Gemini API key.")
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=key)
    response = client.models.generate_content(
        model=model,
        contents=("Find public web sources for this research query. Return a concise answer and use Google Search. Query: "
                  + _search_query(args)),
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.1,
        ),
    )
    found = []
    candidates = getattr(response, "candidates", None) or []
    metadata = getattr(candidates[0], "grounding_metadata", None) if candidates else None
    chunks = getattr(metadata, "grounding_chunks", None) or []
    for chunk in chunks[:min(max(int(args.get("limit", 8)), 1), 12)]:
        web = getattr(chunk, "web", None)
        uri = getattr(web, "uri", None) if web else None
        title = getattr(web, "title", "") if web else ""
        if uri:
            found.append({"url": uri, "title": title or uri, "snippet": "",
                          "source_type": "web"})
    if not found:
        raise RuntimeError("Gemini returned no Google Search grounding source links.")
    return found

def _tool_search_academic(args):
    from academic_research import search_academic
    return search_academic(_search_query(args), min(max(int(args.get("limit", 6)), 1), 10))

def _tool_search_video(args):
    from youtube_research import search_youtube
    return search_youtube(_search_query(args), min(max(int(args.get("limit", 5)), 1), 8))

def _tool_open_url(args):
    from extractor import extract_url
    url = str(args.get("url", "")).strip()
    if not url:
        raise ValueError("url is required")
    doc = extract_url(url)
    return {"url": url, "title": doc.get("title", url),
            "published_at": doc.get("published_at"), "content_type": doc.get("content_type"),
            "text": doc["text"][:14000], "hash": doc.get("hash")}

def _tool_follow_links(args):
    from website_crawler import crawl
    url = str(args.get("url", "")).strip()
    if not url:
        raise ValueError("url is required")
    return crawl([url], max_pages=min(max(int(args.get("limit", 5)), 1), 8), max_depth=1)

TOOLS = {
    "search_web": _tool_search_web,
    "search_academic": _tool_search_academic,
    "search_video": _tool_search_video,
    "open_url": _tool_open_url,
    "follow_links": _tool_follow_links,
}

def _result_payload(counts, report, steps, known_urls, reused_existing, **extra):
    return {"mode": "autonomous", **counts, "steps": steps, "report": report,
            "processed": counts["opened"], "failed": counts["failed_tools"],
            "candidates": counts["new_sources"], "already_processed": reused_existing,
            "sources_total": len(known_urls), **extra}

def run_autonomous_research(db, project_id: int, provider_configs: dict,
                            preferred_provider: str = "openrouter",
                            task_routes: dict | None = None,
                            max_steps: int = 10, max_sources: int = 24,
                            research_request: str = "") -> dict:
    """Run a resumable bounded tool-using research loop for one project."""
    project = db.project(project_id)
    brief = "\n".join([
        "Project/topic: " + str(project.get("topic", "")),
        "Intended ebook/project name: " + str(project.get("name", "")),
        "Audience: " + str(project.get("audience", "") or "General readers"),
        "Purpose: " + str(project.get("purpose", "") or "Practical, accurate nonfiction guide"),
        "Current research request: " + str(research_request or "Continue the project research plan."),
    ])
    existing = db.rows("SELECT url,title,status,summary FROM sources WHERE project_id=? ORDER BY id DESC LIMIT 40", (project_id,))
    evidence = db.rows("SELECT s.id AS source_id,s.title,s.url,s.excerpt,s.published_at FROM sources s WHERE s.project_id=? AND s.status='processed' ORDER BY s.id DESC LIMIT 18", (project_id,))
    observations = []
    reused_existing = len(evidence)
    known_urls = {x["url"] for x in existing}
    opened_urls = set()
    counts = {"searches": 0, "opened": 0, "failed_tools": 0, "new_sources": 0}
    tool_map = dict(TOOLS)
    system_prompt = SYSTEM
    if str(((provider_configs.get("gemini") or {}).get("api_key", ""))).strip():
        tool_map["search_google"] = lambda args: _tool_search_google(args, provider_configs)
        system_prompt += "\nAdditional configured tool: search_google(query, limit) uses Gemini-hosted Google Search grounding for source discovery. It discovers URLs but does not replace opening and inspecting each source."
    db.log(project_id, "Autonomous research director started: interpreting brief and selecting tools dynamically.")
    db.save_checkpoint(project_id, "autonomous_research_started",
                       "AI-driven dynamic research started", {"brief": brief, "max_steps": max_steps})

    for step in range(1, max(1, min(int(max_steps), 16)) + 1):
        context = {
            "brief": brief,
            "step": step,
            "existing_sources": [{"title":x["title"],"url":x["url"],"status":x["status"]} for x in existing[:25]],
            "opened_evidence": [{"title":x["title"],"url":x["url"],"published_at":x["published_at"],
                                 "excerpt":x["excerpt"][:2600]} for x in evidence[:12]],
            "recent_tool_observations": observations[-12:],
            "limits": {"remaining_new_sources": max(0, max_sources-counts["new_sources"]),
                       "max_tool_calls_this_turn": 3},
            "instruction": "Choose the most useful next research actions. If evidence is adequate, finish. If a connector fails, try a different appropriate tool/provider or report the limitation."
        }
        raw, used_provider, used_model = complete_for_task(
            "research_planning", provider_configs,
            json.dumps(context, ensure_ascii=False, default=str),
            preferred_provider=preferred_provider,
            task_routes=task_routes,
            system=system_prompt,
            allow_fallback=True,
        )
        decision = _json_object(raw)
        db.save_checkpoint(project_id, "autonomous_agent_step",
                           f"Research director decision {step} · {used_provider} · {used_model}",
                           {"thought": str(decision.get("thought", ""))[:1200],
                            "tool_calls": decision.get("tool_calls", []), "done": bool(decision.get("done"))})
        calls = decision.get("tool_calls", [])
        if not isinstance(calls, list):
            calls = []
        if decision.get("done") or not calls:
            report = str(decision.get("report") or decision.get("thought") or "Research agent stopped without a completion report.")
            db.save_checkpoint(project_id, "autonomous_research_complete", report,
                               {"counts": counts, "remaining_gaps": report})
            db.log(project_id, "Autonomous research director finished its current evidence pass.")
            return _result_payload(counts, report, step, known_urls, reused_existing)

        for call in calls[:3]:
            if not isinstance(call, dict):
                continue
            name = str(call.get("name", "")).strip()
            args = call.get("arguments") if isinstance(call.get("arguments"), dict) else {}
            if name == "finish":
                report = str(args.get("report") or decision.get("report") or "Research completed.")
                db.save_checkpoint(project_id, "autonomous_research_complete", report, {"counts":counts})
                return _result_payload(counts, report, step, known_urls, reused_existing)
            fn = tool_map.get(name)
            if not fn:
                observations.append({"tool":name,"error":"Unknown tool. Select only a listed tool."})
                counts["failed_tools"] += 1
                continue
            try:
                result = fn(args)
                if name.startswith("search_"):
                    counts["searches"] += 1
                    items = result if isinstance(result, list) else []
                    clean_items = []
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        normalized = normalize(item)
                        if normalized and normalized["url"] not in known_urls:
                            clean_items.append(normalized)
                            known_urls.add(normalized["url"])
                    for item in clean_items[:max(0, max_sources-counts["new_sources"])]:
                        sid = db.add_source(project_id, item.get("title", item["url"]), item["url"],
                                            item.get("source_type", "website"))
                        counts["new_sources"] += 1
                        observations.append({"tool":name,"found":{"source_id":sid,"title":item["title"],
                            "url":item["url"],"snippet":item.get("snippet","")[:900],
                            "published_at":item.get("published_at")}})
                    observations.append({"tool":name,"result_count":len(items),"new_candidates":len(clean_items)})
                    db.log(project_id, f"Autonomous agent used {name}: {len(items)} discovery results, {len(clean_items)} new candidates.")
                elif name == "open_url":
                    url = str(result.get("url", ""))
                    opened_urls.add(url)
                    counts["opened"] += 1
                    sid_row = db.row("SELECT id FROM sources WHERE project_id=? AND url=? ORDER BY id DESC LIMIT 1", (project_id, url))
                    sid = sid_row["id"] if sid_row else db.add_source(project_id, result.get("title",url), url, "website")
                    excerpt = result.get("text", "")
                    summary = re.sub(r"\s+", " ", excerpt)[:2200]
                    db.execute("UPDATE sources SET title=?,status='processed',summary=?,excerpt=?,content_hash=?,published_at=?,error='' WHERE id=?",
                               (result.get("title",url),summary,excerpt[:12000],result.get("hash",""),
                                result.get("published_at"),sid))
                    evidence.append({"source_id":sid,"title":result.get("title",url),"url":url,
                                     "excerpt":excerpt[:12000],"published_at":result.get("published_at")})
                    observations.append({"tool":name,"opened":{"source_id":sid,"title":result.get("title"),
                        "url":url,"published_at":result.get("published_at"),"text_excerpt":excerpt[:3600]}})
                    db.log(project_id, f"Autonomous agent opened and extracted [S{sid}]: {result.get('title')} · {url}")
                else:
                    observations.append({"tool":name,"result":result})
                db.save_checkpoint(project_id, "autonomous_tool_result", f"Executed {name}",
                                   {"arguments":args,"result_summary":str(observations[-1])[:3000]})
            except Exception as exc:
                counts["failed_tools"] += 1
                observations.append({"tool":name,"arguments":args,"error":str(exc)[:1000]})
                db.log(project_id, f"Autonomous tool {name} failed: {exc}", "warning")
        if counts["new_sources"] >= max_sources:
            observations.append({"limit":"Candidate source limit reached; assess existing evidence and report gaps."})

    report = "The autonomous research step limit was reached. Review saved sources and unresolved research gaps before drafting."
    db.save_checkpoint(project_id, "autonomous_research_limit", report, {"counts":counts})
    return _result_payload(counts, report, max_steps, known_urls, reused_existing, limit_reached=True)
