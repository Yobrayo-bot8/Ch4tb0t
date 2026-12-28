"""RSS/Atom feed discovery with standard-library XML parsing."""
import urllib.request,xml.etree.ElementTree as ET
from source_registry import normalize
def read_feed(url,limit=30,timeout=20):
 req=urllib.request.Request(url,headers={"User-Agent":"ResearchEbookStudio/0.1"})
 with urllib.request.urlopen(req,timeout=timeout) as r: root=ET.fromstring(r.read(3_000_000))
 out=[]
 for node in root.iter():
  tag=node.tag.rsplit("}",1)[-1].lower()
  if tag not in {"item","entry"}:continue
  vals={}
  for child in node:
   k=child.tag.rsplit("}",1)[-1].lower()
   if k=="link": vals["url"]=child.attrib.get("href") or child.text or ""
   elif k in {"title","description","summary","published","pubdate"}: vals[k]=(" ".join(child.itertext())).strip()
  item=normalize({"url":vals.get("url",""),"title":vals.get("title",""),"snippet":vals.get("summary") or vals.get("description",""),"published_at":vals.get("published") or vals.get("pubdate")},"news")
  if item:out.append(item)
  if len(out)>=limit:break
 return out
