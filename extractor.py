"""Conservative public-page extractor. No login, paywall or bot-check bypass."""
from __future__ import annotations
from html.parser import HTMLParser
from urllib.request import Request,urlopen
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import hashlib,re

USER_AGENT="EbookResearchAssistant/1.0 (respectful public research)"
class TextExtractor(HTMLParser):
    SKIP={"script","style","noscript","svg","nav","footer","header","form"}
    def __init__(self): super().__init__(); self.skip=0; self.parts=[]; self.title=[]; self.in_title=False; self.published_at=None
    def handle_starttag(self,tag,attrs):
        meta = dict(attrs)
        key = (meta.get("property") or meta.get("name") or meta.get("itemprop") or "").lower()
        if key in {"article:published_time", "datepublished", "date", "pubdate", "dc.date"}:
            self.published_at = meta.get("content") or meta.get("datetime") or self.published_at
        if tag in self.SKIP:self.skip+=1
        if tag=="title":self.in_title=True
    def handle_endtag(self,tag):
        if tag in self.SKIP and self.skip:self.skip-=1
        if tag=="title":self.in_title=False
        if tag in {"p","h1","h2","h3","li","br","article","section"}:self.parts.append("\n")
    def handle_data(self,data):
        if self.skip:return
        value=data.strip()
        if not value:return
        if self.in_title:self.title.append(value)
        self.parts.append(value)

def _allowed_by_robots(url):
    parsed=urlparse(url); robots=f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser=RobotFileParser(); parser.set_url(robots)
    try: parser.read(); return parser.can_fetch(USER_AGENT,url)
    except Exception:return False

def fetch_url(url,timeout=25,max_bytes=5_000_000):
    parsed=urlparse(url)
    if parsed.scheme not in ("http","https") or not parsed.netloc:raise ValueError("Only public http(s) URLs are supported")
    if not _allowed_by_robots(url):raise PermissionError("robots.txt disallows this URL")
    request=Request(url,headers={"User-Agent":USER_AGENT,"Accept":"text/html,application/pdf,text/plain;q=0.9"})
    with urlopen(request,timeout=timeout) as response:
        content_type=response.headers.get_content_type(); data=response.read(max_bytes+1)
    if len(data)>max_bytes:raise ValueError("Source exceeds configured download limit")
    return data,content_type

def extract_url(url):
    data, content_type = fetch_url(url)
    digest = hashlib.sha256(data).hexdigest()
    published_at = None
    if content_type == "application/pdf" or url.lower().split("?")[0].endswith(".pdf"):
        try:
            from pypdf import PdfReader
            import io
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
            title = reader.metadata.title if reader.metadata and reader.metadata.title else url
            created = getattr(reader.metadata, "creation_date", None) if reader.metadata else None
            published_at = str(created) if created else None
        except ImportError as exc:
            raise RuntimeError("PDF extraction requires pypdf") from exc
    elif content_type in ("text/plain", "text/markdown", "application/json", "text/csv",
                          "application/csv", "application/xml", "text/xml"):
        text = data.decode("utf-8", "replace")
        title = url
    elif content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" or url.lower().endswith(".docx"):
        import io
        from docx import Document
        document = Document(io.BytesIO(data))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        title = url
    elif content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" or url.lower().endswith(".xlsx"):
        import io
        from openpyxl import load_workbook
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        chunks = []
        for sheet in workbook.worksheets:
            chunks.append("SHEET: " + sheet.title)
            for row in sheet.iter_rows(values_only=True):
                values = [str(value) for value in row if value is not None]
                if values:
                    chunks.append(" | ".join(values))
        text = "\n".join(chunks)
        title = url
    else:
        parser = TextExtractor()
        parser.feed(data.decode("utf-8", "replace"))
        title = " ".join(parser.title).strip() or url
        text = " ".join(parser.parts)
        published_at = parser.published_at
    text = re.sub(r"[ \t\r]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    if len(text) < 150:
        raise ValueError("Very little readable text found; page may be dynamic or restricted")
    return {"title": title, "text": text, "hash": digest,
            "content_type": content_type, "published_at": published_at}
