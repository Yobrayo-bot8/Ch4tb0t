"""Bounded public-page crawler. Respects robots.txt; never logs in or bypasses access controls."""
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
from urllib.robotparser import RobotFileParser
from urllib.request import Request,urlopen
from collections import deque
from source_registry import canonical_url
UA="ResearchEbookAssistant/0.1"
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag.lower()=="a":
   href=dict(attrs).get("href")
   if href:self.links.append(href)
def allowed(url,timeout=8):
 p=urlsplit(url); robots=f"{p.scheme}://{p.netloc}/robots.txt"; parser=RobotFileParser()
 try:
  req=Request(robots,headers={"User-Agent":UA})
  with urlopen(req,timeout=timeout) as r:parser.parse(r.read(300000).decode("utf-8","replace").splitlines())
  return parser.can_fetch(UA,url)
 except Exception:return False
def crawl(seed_urls,max_pages=20,max_depth=1,timeout=12):
 queue=deque((canonical_url(u),0) for u in seed_urls); seen=set(); found=[]
 while queue and len(found)<max_pages:
  url,depth=queue.popleft()
  if not url or url in seen:continue
  seen.add(url)
  if not allowed(url):continue
  try:
   req=Request(url,headers={"User-Agent":UA,"Accept":"text/html"})
   with urlopen(req,timeout=timeout) as r:
    if "html" not in r.headers.get("Content-Type","").lower():continue
    data=r.read(2_000_000).decode("utf-8","replace")
   parser=Links();parser.feed(data);found.append({"url":url,"title":url,"source_type":"website"})
   if depth<max_depth:
    host=urlsplit(url).netloc
    for href in parser.links:
     nxt=canonical_url(urljoin(url,href))
     if nxt and urlsplit(nxt).netloc==host and nxt not in seen:queue.append((nxt,depth+1))
  except Exception:continue
 return found
