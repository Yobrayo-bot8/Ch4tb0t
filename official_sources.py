"""Targeted discovery of official/public-institution sources using the configured web search backend."""
from researcher import discover
from source_registry import normalize
DEFAULT_DOMAINS=("gov","go.ke","int","europa.eu","who.int","worldbank.org","oecd.org")
def search_official(query,limit=12,domains=DEFAULT_DOMAINS):
 out=[]
 for domain in domains:
  for item in discover(query+" site:"+domain,max(2,min(5,limit))):
   normalized=normalize(item,"official")
   if normalized:out.append(normalized)
  if len(out)>=limit:break
 seen=set(); result=[]
 for x in out:
  if x["url"] not in seen:seen.add(x["url"]);result.append(x)
 return result[:limit]
