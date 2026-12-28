from pathlib import Path
from html import escape
from zipfile import ZipFile,ZIP_DEFLATED
from datetime import datetime,timezone
from urllib.parse import quote
from database import ResearchDB
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"output"
def _content(db,pid):
 return (db.project(pid),db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number",(pid,)),
         db.rows("SELECT * FROM sources WHERE project_id=? ORDER BY id",(pid,)),db.list_visuals(pid))
def _markdown(project,chapters,sources,visuals):
 lines=[f"# {project['name']}",f"\n**Topic:** {project['topic']}  ",f"**Prepared:** {datetime.now(timezone.utc).date().isoformat()}  ",f"**Audience:** {project['audience'] or 'General readers'}\n","> Working research draft. Verify all time-sensitive information before publication.\n"]
 for chapter in chapters:lines.append(chapter["body"] or f"## {chapter['title']}\n\nResearch needed.")
 if visuals:
  lines.append("## Visual evidence register")
  lines.extend(f"- {v['caption'] or v['filename']} (user-provided image; included in PDF/DOCX/EPUB)" for v in visuals)
 lines.append("## Sources")
 lines.extend(f"- [S{s['id']}] {s['title'] or s['url']} — {s['url']} (status: {s['status']})" for s in sources)
 return "\n\n".join(lines)

def _write_epub(dest, project, chapters, sources, visuals, pid):
    title = escape(project["name"])
    chapter_markup = []
    nav_items = []
    for index, chapter in enumerate(chapters, 1):
        paragraphs = []
        for para in (chapter["body"] or "Research needed.").split("\\n\\n"):
            para = para.strip()
            if not para:
                continue
            if para.startswith("### "):
                paragraphs.append(f"<h3>{escape(para[4:])}</h3>")
            elif para.startswith("## "):
                paragraphs.append(f"<h2>{escape(para[3:])}</h2>")
            elif para.startswith("# "):
                paragraphs.append(f"<h2>{escape(para[2:])}</h2>")
            else:
                paragraphs.append(f"<p>{escape(para)}</p>")
        chapter_markup.append(f'<section id="ch{index}"><h1>{escape(chapter["title"])}</h1>{"".join(paragraphs)}</section>')
        nav_items.append(f'<li><a href="content.xhtml#ch{index}">{escape(chapter["title"])}</a></li>')
    image_manifest = []
    image_markup = []
    for index, visual in enumerate(visuals):
        path = Path(visual["file_path"])
        if not path.is_file():
            continue
        ext = path.suffix.lower()
        media = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext)
        if not media:
            continue
        name = f"image{index}{ext}"
        image_manifest.append(f'<item id="img{index}" href="{name}" media-type="{media}"/>')
        image_markup.append(f'<figure><img src="{name}" alt="{escape(visual["caption"] or visual["filename"])}"/><figcaption>{escape(visual["caption"] or visual["filename"])}</figcaption></figure>')
    source_list = "".join(
        f'<li>[S{source["id"]}] <a href="{escape(source["url"], quote=True)}">{escape(source["title"] or source["url"])}</a></li>'
        for source in sources
    )
    xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>' + title +
        '</title></head><body><h1>' + title + '</h1>' + "".join(chapter_markup) +
        '<section><h1>Visual evidence</h1>' + "".join(image_markup) +
        '</section><section><h1>Sources</h1><ol>' + source_list + '</ol></section></body></html>'
    )
    nav = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">'
        '<head><title>Contents</title></head><body><nav epub:type="toc" id="toc">'
        '<h1>Contents</h1><ol>' + "".join(nav_items) +
        '</ol></nav></body></html>'
    )
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    opf = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="bookid">ebook-{pid}</dc:identifier><dc:title>{title}</dc:title>'
        f'<dc:language>en</dc:language><meta property="dcterms:modified">{modified}</meta>'
        '</metadata><manifest><item id="content" href="content.xhtml" media-type="application/xhtml+xml"/>'
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
        + "".join(image_manifest) +
        '</manifest><spine><itemref idref="content"/></spine></package>'
    )
    with ZipFile(dest, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=0)
        archive.writestr("META-INF/container.xml",
            '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        archive.writestr("OEBPS/content.xhtml", xhtml)
        archive.writestr("OEBPS/nav.xhtml", nav)
        archive.writestr("OEBPS/content.opf", opf)
        for index, visual in enumerate(visuals):
            path = Path(visual["file_path"])
            if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                archive.write(path, f"OEBPS/image{index}{path.suffix.lower()}")

def publish(db:ResearchDB,pid:int,formats):
 OUT.mkdir(exist_ok=True); project,chapters,sources,visuals=_content(db,pid)
 base=f"project-{pid}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"; markdown=_markdown(project,chapters,sources,visuals); files=[]
 for fmt in formats:
  dest=OUT/f"{base}.{fmt}"
  if fmt=="md":dest.write_text(markdown,encoding="utf-8")
  elif fmt=="pdf":
   from reportlab.lib.pagesizes import A4
   from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Image,PageBreak
   from reportlab.lib.styles import getSampleStyleSheet
   from reportlab.lib.units import inch
   from PIL import Image as PILImage
   styles=getSampleStyleSheet(); story=[]
   for block in markdown.split("\n\n"):
    block=block.strip()
    if not block:continue
    style=styles["Title"] if block.startswith("# ") else styles["Heading2"] if block.startswith("## ") else styles["Heading3"] if block.startswith("### ") else styles["BodyText"]
    safe=escape(block.lstrip("# ")).replace("\n","<br/>")
    story.extend([Paragraph(safe,style),Spacer(1,8)])
   for v in visuals:
    path=Path(v["file_path"])
    if not path.is_file():continue
    try:
     with PILImage.open(path) as im: w,h=im.size
     scale=min(6.2*inch/max(w,1),7.5*inch/max(h,1),1)
     story.extend([Spacer(1,10),Paragraph(escape(v["caption"] or v["filename"]),styles["Heading3"]),Image(str(path),width=w*scale,height=h*scale),Spacer(1,12)])
    except Exception:continue
   SimpleDocTemplate(str(dest),pagesize=A4,title=project["name"]).build(story)
  elif fmt=="docx":
   from docx import Document
   from docx.shared import Inches
   doc=Document(); doc.add_heading(project["name"],0); doc.add_paragraph(project["topic"])
   for chapter in chapters:
    doc.add_heading(chapter["title"],1)
    for para in (chapter["body"] or "").split("\n\n"):
     if para.strip() and not para.startswith("#"):doc.add_paragraph(para.replace("**",""))
   if visuals:
    doc.add_heading("Visual evidence",1)
    for v in visuals:
     path=Path(v["file_path"])
     if path.is_file():
      doc.add_paragraph(v["caption"] or v["filename"])
      try:doc.add_picture(str(path),width=Inches(5.8))
      except Exception:doc.add_paragraph("[Image could not be embedded]")
   doc.add_heading("Sources",1)
   for source in sources:doc.add_paragraph(f"[S{source['id']}] {source['title']} — {source['url']}",style="List Bullet")
   doc.save(dest)
  elif fmt=="epub":
   _write_epub(dest,project,chapters,sources,visuals,pid)
  else:raise ValueError(f"Unsupported format: {fmt}")
  files.append(str(dest))
 db.record_version(pid,formats)
 db.save_checkpoint(pid,"publishing",f"Generated temporary outputs: {', '.join(formats)}")
 return files
