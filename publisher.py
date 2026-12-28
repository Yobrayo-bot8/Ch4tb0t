from pathlib import Path
from html import escape
from zipfile import ZipFile
from datetime import datetime,timezone
from database import ResearchDB
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"output"
def _content(db,pid):
    return db.project(pid),db.rows("SELECT * FROM chapters WHERE project_id=? ORDER BY number",(pid,)),db.rows("SELECT * FROM sources WHERE project_id=? ORDER BY id",(pid,))
def _markdown(project,chapters,sources):
    lines=[f"# {project['name']}",f"\n**Topic:** {project['topic']}  ",f"**Prepared:** {datetime.now(timezone.utc).date().isoformat()}  ",f"**Audience:** {project['audience'] or 'General readers'}\n","> Working research draft. Verify all time-sensitive information before publication.\n"]
    for chapter in chapters:lines.append(chapter["body"] or f"## {chapter['title']}\n\nResearch needed.")
    lines.append("## Sources")
    lines.extend(f"- [S{s['id']}] {s['title'] or s['url']} — {s['url']} (status: {s['status']})" for s in sources)
    return "\n\n".join(lines)
def publish(db:ResearchDB,pid:int,formats):
    OUT.mkdir(exist_ok=True); project,chapters,sources=_content(db,pid)
    base=f"project-{pid}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"; markdown=_markdown(project,chapters,sources); files=[]
    for fmt in formats:
        dest=OUT/f"{base}.{fmt}"
        if fmt=="md":dest.write_text(markdown,encoding="utf-8")
        elif fmt=="pdf":
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
            from reportlab.lib.styles import getSampleStyleSheet
            styles=getSampleStyleSheet(); story=[]
            for block in markdown.split("\n\n"):
                block=block.strip()
                if not block:continue
                style=styles["Title"] if block.startswith("# ") else styles["Heading2"] if block.startswith("## ") else styles["Heading3"] if block.startswith("### ") else styles["BodyText"]
                safe=escape(block.lstrip("# ")).replace("\n","<br/>")
                story.extend([Paragraph(safe,style),Spacer(1,8)])
            SimpleDocTemplate(str(dest),pagesize=A4,title=project["name"]).build(story)
        elif fmt=="docx":
            from docx import Document
            doc=Document(); doc.add_heading(project["name"],0); doc.add_paragraph(project["topic"])
            for chapter in chapters:
                doc.add_heading(chapter["title"],1)
                for para in (chapter["body"] or "").split("\n\n"):
                    if para.strip() and not para.startswith("#"):doc.add_paragraph(para.replace("**",""))
            doc.add_heading("Sources",1)
            for source in sources:doc.add_paragraph(f"[S{source['id']}] {source['title']} — {source['url']}",style="List Bullet")
            doc.save(dest)
        elif fmt=="epub":
            title=escape(project["name"]); body=[]
            for chapter in chapters:
                paras="".join(f"<p>{escape(p)}</p>" for p in (chapter["body"] or "").split("\n\n") if p.strip())
                body.append(f"<h1>{escape(chapter['title'])}</h1>{paras}")
            source_list="".join(f'<li>[S{s["id"]}] <a href="{escape(s["url"],quote=True)}">{escape(s["title"] or s["url"])}</a></li>' for s in sources)
            xhtml=f'<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>{title}</title></head><body><h1>{title}</h1>{"".join(body)}<h1>Sources</h1><ol>{source_list}</ol></body></html>'
            with ZipFile(dest,"w") as archive:
                archive.writestr("mimetype","application/epub+zip",compress_type=0)
                archive.writestr("META-INF/container.xml",'<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
                archive.writestr("OEBPS/content.xhtml",xhtml)
                archive.writestr("OEBPS/content.opf",f'<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">ebook-{pid}</dc:identifier><dc:title>{title}</dc:title><dc:language>en</dc:language></metadata><manifest><item id="content" href="content.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="content"/></spine></package>')
        else:raise ValueError(f"Unsupported format: {fmt}")
        files.append(str(dest))
    db.save_checkpoint(pid,"publishing",f"Generated temporary outputs: {', '.join(formats)}")
    return files
