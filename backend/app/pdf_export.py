"""One paragraph model for PDF and Word, including aligned entry headers."""
import io
import os
import re
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from reportlab.lib.colors import HexColor
from .layouts import resolve_layout
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Table, TableStyle

SECTIONS = {"summary":"SUMMARY","education":"EDUCATION","skills":"SKILLS","experience":"EXPERIENCE",
            "projects":"PROJECTS","achievements":"CERTIFICATES","additional details":"ADDITIONAL DETAILS"}
RIGHT = re.compile(r"\s+(?:\|\s*)?((?:https?://|www\.)\S+|[\w.-]+\.(?:app|com|dev|in|io)(?:/\S*)?|(?:(?:[A-Za-z]{3,9} )?\d{4})\s*[-–]\s*(?:Present|(?:[A-Za-z]{3,9} )?\d{4}))$",re.I)

def paragraphs(name, contact, bullets, template="classic"):
    yield "name", name.upper(), "", ""
    if contact.strip():
        yield "contact", "", contact.strip(), ""
    for section in ("summary", *resolve_layout(template).order, "additional details"):
        heading = SECTIONS[section]
        entries = [b for b in bullets if b.get("section")==section and b.get("state")!="INVALID" and b["text"].strip()]
        if not entries:
            continue
        yield "heading", heading, "", ""
        for entry in entries:
            lines=[s.strip() for s in entry["text"].splitlines() if s.strip()]
            if section in {"education","experience","projects"}:
                left=lines.pop(0)
                left,tab,right=left.partition("\t")
                match=RIGHT.search(left) if not tab else None
                if match:
                    right=match[1];left=left[:match.start()]
                parts=re.split(r"(\s[-–]\s|,\s|\s\()",left,maxsplit=1)
                yield "entry",parts[0],"".join(parts[1:]),right
            for line in lines:
                if section=="achievements":
                    title,separator,date=line.rpartition("|")
                    if separator and re.fullmatch(r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{4}|\d{4}",date.strip(),re.I):
                        yield "body","","\u2022 "+title.strip(),date.strip()
                        continue
                if section=="skills" and ":" in line:
                    label,value=line.split(":",1)
                    yield "body",label+":",value,""
                else:
                    bullet=section in {"projects","experience","achievements"}
                    yield "body","","• "+line.lstrip("• ") if bullet else line,""

def render_resume_word(name, contact, bullets, template="classic"):
    layout = resolve_layout(template)
    accent = layout.accent[1:]
    doc=Document()
    sec=doc.sections[0]
    sec.page_height,sec.page_width=Mm(297),Mm(210)
    sec.left_margin=sec.right_margin=Mm(18)
    sec.top_margin=sec.bottom_margin=Mm(15)
    normal=doc.styles["Normal"]
    normal.font.name="Times New Roman"; normal.font.size=Pt(12)
    normal.paragraph_format.space_after=Pt(2)
    normal.paragraph_format.line_spacing=1
    for kind,anchor,body,right in paragraphs(name,contact,bullets,template):
        p=doc.add_paragraph()
        if layout.centered and kind in {"name","contact"}:p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        if kind in {"heading","entry"}:p.paragraph_format.keep_with_next=True
        if kind=="heading":
            p.paragraph_format.space_before = Pt(layout.spacing)
            properties = p._p.get_or_add_pPr()
            if layout.divider == "band":
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "EEF2F4")
                properties.append(shade)
            elif layout.divider != "none":
                border = OxmlElement("w:pBdr")
                bottom = OxmlElement("w:bottom")
                values = {"val":"double" if layout.divider=="double" else "single", "sz":"4", "color":accent}
                for key, value in values.items():
                    bottom.set(qn("w:"+key), value)
                border.append(bottom)
                properties.append(border)
        if anchor:
            run = p.add_run(anchor)
            run.bold = True
            if kind in {"name", "heading"}:
                run.font.color.rgb = RGBColor.from_string(accent)
            if kind == "name":
                run.font.size = Pt(layout.name_size)
        p.add_run(body)
        if right:
            p.paragraph_format.tab_stops.add_tab_stop(Mm(174),WD_TAB_ALIGNMENT.RIGHT)
            p.add_run("\t"+right)
    output=io.BytesIO();doc.save(output);return output.getvalue()

def pdf_fonts():
    for root in [Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts",Path("/usr/share/fonts/truetype/msttcorefonts"),Path("/Library/Fonts")]:
        for regular,bold in [("times.ttf","timesbd.ttf"),("Times_New_Roman.ttf","Times_New_Roman_Bold.ttf"),("Times New Roman.ttf","Times New Roman Bold.ttf")]:
            if (root/regular).is_file() and (root/bold).is_file():
                if "ApplicantTNR" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("ApplicantTNR",str(root/regular)))
                    pdfmetrics.registerFont(TTFont("ApplicantTNRBold",str(root/bold)))
                    pdfmetrics.registerFontFamily("ApplicantTNR",normal="ApplicantTNR",bold="ApplicantTNRBold")
                return "ApplicantTNR","ApplicantTNRBold"
    return "Times-Roman","Times-Bold"

def render_resume_pdf(name,contact,role_title,bullets,template="classic"):
    layout = resolve_layout(template)
    accent = HexColor(layout.accent)
    regular,bold=pdf_fonts()
    output=io.BytesIO()
    doc=SimpleDocTemplate(output,pagesize=A4,leftMargin=45,rightMargin=45,topMargin=34,bottomMargin=34,title=name+" - Resume")
    styles={k:ParagraphStyle(k,fontName=bold if k in {"heading","name"} else regular,
        fontSize=layout.name_size if k=="name" else 12,leading=layout.name_size+3 if k=="name" else 14,
        textColor=accent if k in {"name","heading"} else HexColor("#111111"),
        backColor=HexColor("#EEF2F4") if k=="heading" and layout.divider=="band" else None,
        alignment=TA_CENTER if layout.centered and k in {"name","contact"} else 0,spaceBefore=layout.spacing if k=="heading" else 0,
        spaceAfter=2,keepWithNext=k=="heading") for k in ["heading","name","contact","entry","body"]}
    story=[]
    for kind,anchor,body,right in paragraphs(name,contact,bullets,template):
        markup=("<b>"+escape(anchor)+"</b>" if anchor and kind not in {"heading","name"} else escape(anchor))+escape(body)
        para=Paragraph(markup,styles[kind])
        if right:
            width=doc.width-12
            right_width=min(width*.47,max(65,pdfmetrics.stringWidth(right,regular,12)+4))
            table=Table([[para,Paragraph(escape(right),ParagraphStyle("right",parent=styles["body"],alignment=TA_RIGHT))]],
                        colWidths=[width-right_width,right_width],style=TableStyle([("VALIGN",(0,0),(-1,-1),"TOP")]+[(key,(0,0),(-1,-1),0) for key in ("LEFTPADDING","RIGHTPADDING","TOPPADDING","BOTTOMPADDING")]))
            story.append(table)
        else:story.append(para)
        if kind=="heading" and layout.divider in {"line","double"}:
            for _ in range(2 if layout.divider=="double" else 1):
                rule = HRFlowable(width="100%", thickness=.5, color=accent, spaceAfter=2)
                rule.keepWithNext = True
                story.append(rule)
    doc.build(story);return output.getvalue()
