"""Designed PDF publishing layer for company ebooks."""
from pathlib import Path
from datetime import datetime, timezone
from html import escape
import re

def build_pdf(dest, project, chapters, sources, visuals):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
        Spacer, PageBreak, Image, Table, TableStyle, HRFlowable, ListFlowable, ListItem)
    from reportlab.platypus.tableofcontents import TableOfContents
    from PIL import Image as PILImage

    navy=colors.HexColor("#172A46"); cyan=colors.HexColor("#087F9C")
    teal=colors.HexColor("#13A6A6"); ink=colors.HexColor("#29384D")
    muted=colors.HexColor("#68778D"); pale=colors.HexColor("#EAF5F8")
    s=getSampleStyleSheet()
    s.add(ParagraphStyle(name="YCover",parent=s["Title"],fontName="Helvetica-Bold",
        fontSize=29,leading=35,textColor=navy,alignment=TA_LEFT,spaceAfter=16))
    s.add(ParagraphStyle(name="YSub",parent=s["Normal"],fontSize=13,leading=19,textColor=muted))
    s.add(ParagraphStyle(name="YChapter",parent=s["Heading1"],fontSize=23,leading=29,
        textColor=navy,spaceBefore=7,spaceAfter=17,keepWithNext=True))
    s.add(ParagraphStyle(name="YH2",parent=s["Heading2"],fontSize=16,leading=21,
        textColor=cyan,spaceBefore=16,spaceAfter=7,keepWithNext=True))
    s.add(ParagraphStyle(name="YH3",parent=s["Heading3"],fontSize=12.5,leading=17,
        textColor=teal,spaceBefore=11,spaceAfter=5,keepWithNext=True))
    s.add(ParagraphStyle(name="YBody",parent=s["BodyText"],fontSize=9.6,leading=15,
        textColor=ink,spaceAfter=8))
    s.add(ParagraphStyle(name="YNote",parent=s["Normal"],fontSize=8,leading=11,
        textColor=muted,spaceAfter=6))
    s.add(ParagraphStyle(name="YCallout",parent=s["BodyText"],fontSize=9.2,leading=14,
        textColor=navy,backColor=pale,borderColor=cyan,borderWidth=.7,
        borderPadding=8,spaceBefore=5,spaceAfter=10))
    s.add(ParagraphStyle(name="YTOC",parent=s["Heading1"],fontSize=24,textColor=navy,spaceAfter=16))
    s.add(ParagraphStyle(name="YSource",parent=s["Normal"],fontSize=8.1,leading=12,
        textColor=ink,spaceAfter=7,wordWrap="CJK"))

    class BookDoc(BaseDocTemplate):
        def __init__(self,filename):
            super().__init__(filename,pagesize=A4,leftMargin=22*mm,rightMargin=20*mm,
                topMargin=21*mm,bottomMargin=20*mm,title=project["name"],author="YB TECH COMPANY")
            self._outline_chapter_started=False
            frame=Frame(self.leftMargin,self.bottomMargin,self.width,self.height,id="main",
                leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
            self.addPageTemplates([PageTemplate(id="book",frames=frame,onPage=self.decorate)])
        def beforeDocument(self):
            super().beforeDocument()
            # multiBuild reuses this document for each TOC pass.
            self._outline_chapter_started=False
        def decorate(self,canvas,doc):
            canvas.saveState()
            if doc.page>1:
                canvas.setStrokeColor(colors.HexColor("#DCE7EF")); canvas.setLineWidth(.5)
                canvas.line(22*mm,A4[1]-14*mm,A4[0]-20*mm,A4[1]-14*mm)
                canvas.setFont("Helvetica-Bold",7.5); canvas.setFillColor(muted)
                canvas.drawString(22*mm,A4[1]-11*mm,project["name"][:75])
                canvas.line(22*mm,14*mm,A4[0]-20*mm,14*mm)
                canvas.setFont("Helvetica",8)
                canvas.drawString(22*mm,9*mm,"YB TECH COMPANY  ·  RESEARCH & LEARNING EDITION")
                canvas.drawRightString(A4[0]-20*mm,9*mm,str(doc.page))
            canvas.restoreState()
        def afterFlowable(self,flowable):
            if isinstance(flowable,Paragraph) and flowable.style.name in ("YChapter","YH2"):
                level=0 if flowable.style.name=="YChapter" else 1
                title=flowable.getPlainText()
                key="yb-%s-%s"%(level,abs(hash(title))%99999999)
                self.canv.bookmarkPage(key)
                # Keep the navigational PDF bookmark tree at chapter level.
                # Subsections remain in the generated contents page; omitting
                # H2 bookmarks avoids invalid orphan levels in front matter.
                if level==0:
                    self.canv.addOutlineEntry(title,key,level=0,closed=True)
                self.notify("TOCEntry",(level,title,self.page,key))

    source_url_map={str(source["id"]):str(source.get("url") or "") for source in sources}
    def inline(text):
        text=escape(text,quote=False)
        text=re.sub(r"\*\*(.+?)\*\*",r"<b>\1</b>",text)
        text=re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)",r"<i>\1</i>",text)
        def citation(match):
            marker=match.group(1)
            url=source_url_map.get(marker,"")
            if url.startswith(("http://","https://")):
                safe_url=escape(url,quote=True)
                return f'<link href="{safe_url}" color="#087F9C"><b>[{marker}]</b></link>'
            return f'<font color="#087F9C"><b>[{marker}]</b></font>'
        text=re.sub(r"\[(S\d+)\]",citation,text)
        return text.replace("\n","<br/>")

    doc=BookDoc(str(dest)); story=[]
    story.append(Spacer(1,24*mm))
    logo_path=Path(__file__).parent/"assets"/"file_000000002248920e959888ace77dedcf.png"
    if logo_path.is_file():
        try:
            with PILImage.open(logo_path) as logo:
                logo_w,logo_h=logo.size
            logo_scale=min(34*mm/max(logo_w,1),24*mm/max(logo_h,1),1)
            logo_flow=Image(str(logo_path),width=logo_w*logo_scale,height=logo_h*logo_scale)
            logo_flow.hAlign="LEFT"
            story += [logo_flow,Spacer(1,10*mm)]
        except Exception:
            pass
    story += [HRFlowable(width="24%",thickness=4,color=teal,hAlign="LEFT"),
        Spacer(1,13*mm),Paragraph(escape(project["name"]),s["YCover"]),
        Paragraph(escape(project.get("topic","")),s["YSub"]),Spacer(1,7*mm),
        Paragraph("A practical, student-friendly research guide",s["YSub"]),Spacer(1,20*mm)]
    details=[["PREPARED FOR",project.get("audience") or "General readers"],
        ["LEARNING PURPOSE",project.get("purpose") or "Understand the subject clearly"],
        ["EDITION",datetime.now(timezone.utc).strftime("%B %Y")]]
    table=Table([[Paragraph("<b>"+escape(str(a))+"</b>",s["YNote"]),
        Paragraph(escape(str(b)),s["YBody"])] for a,b in details],colWidths=[39*mm,111*mm])
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(0,-1),pale),("BOX",(0,0),(-1,-1),.5,colors.HexColor("#D6E6EE")),
        ("INNERGRID",(0,0),(-1,-1),.35,colors.HexColor("#D6E6EE")),("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),9),("RIGHTPADDING",(0,0),(-1,-1),9),
        ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
    story += [table,Spacer(1,24*mm),Paragraph("Published by YB TECH COMPANY",s["YNote"]),PageBreak()]
    story += [Paragraph("Contents",s["YTOC"])]
    toc=TableOfContents()
    toc.levelStyles=[ParagraphStyle(name="YTOC0",fontName="Helvetica-Bold",fontSize=10,
        leading=17,textColor=navy,spaceBefore=5),
        ParagraphStyle(name="YTOC1",fontName="Helvetica",fontSize=9,leading=14,
        textColor=cyan,leftIndent=14)]
    story += [toc,PageBreak(),Paragraph("How to use this book",s["YH2"]),
        Paragraph("Read the chapters in order for a guided introduction, or use the contents to revisit a topic. "
        "Examples and checklists are learning aids. Check original sources whenever rules or facts may have changed.",s["YBody"]),
        Paragraph("Evidence note: markers such as [S12] identify items in the source register at the end of this book.",s["YCallout"])]

    for chapter in chapters:
        story += [Paragraph("CHAPTER %02d"%int(chapter["number"]),s["YNote"]),
            Paragraph(escape(chapter["title"]),s["YChapter"])]
        body=chapter.get("body") or "RESEARCH GAP: this chapter has not yet been drafted."
        for block in re.split(r"\n\s*\n",body.strip()):
            block=block.strip()
            if not block: continue
            if block.startswith("# "): story.append(Paragraph(inline(block[2:]),s["YH2"]))
            elif block.startswith("## "): story.append(Paragraph(inline(block[3:]),s["YH2"]))
            elif block.startswith("### "): story.append(Paragraph(inline(block[4:]),s["YH3"]))
            elif block.startswith(("- ","* ")):
                items=[ListItem(Paragraph(inline(x[2:].strip()),s["YBody"]),bulletColor=teal)
                    for x in block.splitlines() if x.startswith(("- ","* "))]
                story.append(ListFlowable(items,bulletType="bullet",leftIndent=16,bulletFontSize=6,spaceAfter=8))
            elif re.match(r"^\d+[.)]\s+",block):
                items=[]
                for line in block.splitlines():
                    match=re.match(r"^\d+[.)]\s+(.*)$",line.strip())
                    if match:
                        items.append(ListItem(Paragraph(inline(match.group(1)),s["YBody"])))
                if items:
                    story.append(ListFlowable(items,bulletType="1",leftIndent=20,bulletFontSize=8,spaceAfter=9))
            elif block.lstrip().startswith("|") and "\n" in block:
                raw_rows=[]
                for line in block.splitlines():
                    if not line.strip().startswith("|"):
                        continue
                    cells=[cell.strip() for cell in line.strip().strip("|").split("|")]
                    if cells and all(re.fullmatch(r":?-{3,}:?",cell.replace(" ","")) for cell in cells):
                        continue
                    raw_rows.append(cells)
                if raw_rows:
                    width=max(len(row) for row in raw_rows)
                    data=[]
                    for row_index,row in enumerate(raw_rows):
                        row=row+[""]*(width-len(row))
                        data.append([Paragraph(inline(cell),s["YNote"] if row_index==0 else s["YBody"]) for cell in row])
                    col_width=150*mm/max(width,1)
                    table=Table(data,colWidths=[col_width]*width,repeatRows=1,hAlign="LEFT")
                    table.setStyle(TableStyle([
                        ("BACKGROUND",(0,0),(-1,0),pale),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#D6E6EE")),
                        ("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),6),
                        ("RIGHTPADDING",(0,0),(-1,-1),6),("TOPPADDING",(0,0),(-1,-1),5),
                        ("BOTTOMPADDING",(0,0),(-1,-1),5)]))
                    story.append(table)
            elif block.lower().startswith("[visual:"):
                description=re.sub(r"^\[visual:\s*|\]$", "", block, flags=re.I).strip()
                visual_stopwords={
                    "screenshot","screen","page","image","picture","visual","diagram","flow",
                    "step","steps","guide","show","showing","needed","need","capture",
                    "website","site","application","interface","the","and","for","from",
                    "with","that","this","where","what","when","how","here","there",
                    "into","onto","your","their","then","than","over","under","using",
                }
                target_words=set(re.findall(r"[a-z0-9]{3,}",description.lower()))-visual_stopwords
                ranked=[]
                for visual in visuals:
                    caption=(visual.get("caption") or visual.get("filename") or "").strip()
                    caption_words=set(re.findall(r"[a-z0-9]{3,}",caption.lower()))-visual_stopwords
                    score=len(target_words & caption_words)
                    path=Path(visual.get("file_path",""))
                    if score >= min(2,max(1,len(target_words))) and path.is_file():
                        ranked.append((score,visual,path))
                if ranked:
                    _,visual,path=max(ranked,key=lambda item:item[0])
                    try:
                        with PILImage.open(path) as im: w,h=im.size
                        scale=min(145*mm/max(w,1),88*mm/max(h,1),1)
                        story += [Paragraph("<b>VISUAL GUIDE</b>",s["YNote"]),
                            Image(str(path),width=w*scale,height=h*scale),
                            Paragraph(escape(visual.get("caption") or visual.get("filename") or description),s["YNote"])]
                    except Exception:
                        story.append(Paragraph("<b>SCREENSHOT NEEDED</b><br/>"+inline(description),s["YCallout"]))
                else:
                    story.append(Paragraph("<b>SCREENSHOT OR DIAGRAM NEEDED</b><br/>"+inline(description)+
                        "<br/>No matching user-provided visual is attached yet. Add the requested image to this project before final publication.",s["YCallout"]))
            elif block.lower().startswith(("research gap:","evidence limitation:","important:")):
                story.append(Paragraph("<b>EDITORIAL NOTE</b><br/>"+inline(block),s["YCallout"]))
            else: story.append(Paragraph(inline(block),s["YBody"]))

    if chapters:
        story += [PageBreak(),Paragraph("Topic index",s["YChapter"]),
            Paragraph("This topic finder points to chapter titles. Use the contents page for page numbers.",s["YNote"])]
        rows=[[Paragraph("<b>Topic</b>",s["YNote"]),Paragraph("<b>Chapter</b>",s["YNote"])]]
        rows += [[Paragraph(escape(c["title"]),s["YBody"]),Paragraph("Chapter %s"%c["number"],s["YBody"])] for c in chapters]
        idx=Table(rows,colWidths=[112*mm,38*mm],repeatRows=1)
        idx.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),pale),("GRID",(0,0),(-1,-1),.35,colors.HexColor("#DCE7EF")),
            ("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),7),
            ("RIGHTPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),5),
            ("BOTTOMPADDING",(0,0),(-1,-1),5)]))
        story.append(idx)

    story += [PageBreak(),Paragraph("Sources and further reading",s["YChapter"]),
        Paragraph("Use the original source to verify context, publication dates and current validity.",s["YBody"])]
    for source in sources:
        title=escape(source.get("title") or source.get("url") or "Untitled source")
        url=escape(source.get("url") or "",quote=True)
        linked_url=f'<link href="{url}" color="#087F9C">{url}</link>' if url.startswith(("http://","https://")) else url
        story.append(Paragraph("<b>[S%s] %s</b><br/>%s<br/>Research status: %s"%
            (source["id"],title,linked_url,escape(source.get("status") or "unknown")),s["YSource"]))
    doc.multiBuild(story)
