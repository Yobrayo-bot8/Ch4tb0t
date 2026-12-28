"""Public web search connector using DDGS. Search snippets are discovery leads, not evidence."""
from source_registry import normalize


def search_web(query, limit=12):
    try:
        from ddgs import DDGS
    except ImportError as exc:
        raise RuntimeError("Install dependencies with pip install -r requirements.txt") from exc
    results = []
    with DDGS() as ddgs:
        for row in ddgs.text(query, max_results=limit):
            item = normalize({
                "url": row.get("href") or row.get("url"),
                "title": row.get("title", ""),
                "snippet": row.get("body", ""),
                "published_at": row.get("date") or row.get("published"),
            })
            if item:
                results.append(item)
    return results
