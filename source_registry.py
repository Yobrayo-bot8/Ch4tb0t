"""Shared source normalization and deduplication helpers."""
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
TRACKING={"utm_source","utm_medium","utm_campaign","utm_term","utm_content","gclid","fbclid"}
def canonical_url(url):
 p=urlsplit((url or "").strip())
 if p.scheme not in {"http","https"} or not p.netloc: return ""
 q=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if k.lower() not in TRACKING]
 return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or "/",urlencode(q), ""))
def classify_source(url,title=""):
 host=urlsplit(url).netloc.lower()
 if "youtube.com" in host or "youtu.be" in host:return "video"
 if any(x in host for x in ("gov","go.ke","kra.go.ke")):return "official"
 if "doi.org" in host or "crossref.org" in host:return "academic"
 if url.lower().endswith(".pdf"):return "document"
 return "website"
def normalize(item,source_type=None):
 url=canonical_url(item.get("url",""))
 if not url:return None
 return {"url":url,"title":(item.get("title") or url).strip(),"snippet":item.get("snippet",""),"source_type":source_type or item.get("source_type") or classify_source(url,item.get("title","")),"published_at":item.get("published_at")}
