"""Free scholarly metadata discovery via Crossref REST API."""
import json,urllib.parse,urllib.request
from source_registry import normalize
def search_academic(query,limit=10,timeout=20):
 params=urllib.parse.urlencode({"query":query,"rows":min(max(int(limit),1),50),"select":"title,URL,DOI,published,created,author,container-title,type"})
 req=urllib.request.Request("https://api.crossref.org/works?"+params,headers={"User-Agent":"ResearchEbookStudio/0.1 (academic metadata discovery)"})
 with urllib.request.urlopen(req,timeout=timeout) as r: payload=json.load(r)
 out=[]
 for x in payload.get("message",{}).get("items",[]):
  title=(x.get("title") or [""])[0]; url=x.get("URL") or ("https://doi.org/"+x["DOI"] if x.get("DOI") else "")
  if not url:continue
  date=x.get("published",{}).get("date-parts",[[None]])[0]
  item=normalize({"url":url,"title":title,"snippet":"Scholarly metadata record; full text availability is not implied.","published_at":"-".join(map(str,date)) if date and date[0] else None},"academic")
  if item:out.append(item)
 return out
