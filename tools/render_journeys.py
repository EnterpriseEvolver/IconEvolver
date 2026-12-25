"""Render the documented, actually captured customer journeys. No app automation."""
from pathlib import Path
import json
import re
from html import escape
from io import BytesIO
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/journeys"
OUTPUT = ROOT / "output/pdf"
PAGE = landscape(A3)
STYLE = ParagraphStyle("body", fontName="Helvetica", fontSize=14, leading=20, textColor="#243442")

def paragraph(c, text, y, size=14):
    style = ParagraphStyle("current", parent=STYLE, fontSize=size, leading=size * 1.4)
    linked = re.sub(r"https://[^\s]+", lambda m: '<link href="' + m[0] + '" color="#145d83">' + m[0] + '</link>', escape(text))
    p = Paragraph(linked, style)
    _, height = p.wrap(PAGE[0]-88, PAGE[1])
    p.drawOn(c, 44, y-height)
    return y-height-12

def chrome(c, name, page, edition="UPDATED 21 DECEMBER 2026"):
    c.setFillColorRGB(1,1,1); c.rect(0,0,*PAGE,fill=1,stroke=0)
    c.setFillColorRGB(.08,.35,.39); c.setFont("Helvetica-Bold",11)
    c.drawString(44,PAGE[1]-28,"ICONEVOLVER  /  CUSTOMER JOURNEY  /  " + edition)
    c.setFillColorRGB(.3,.35,.4); c.setFont("Helvetica",10)
    c.drawString(44,24,name)
    c.drawRightString(PAGE[0]-44,24,str(page))

def render(spec):
    OUTPUT.mkdir(parents=True,exist_ok=True)
    path=OUTPUT/(spec['slug']+'.pdf')
    c=canvas.Canvas(str(path),pagesize=PAGE)
    c.setTitle(spec['title']); c.setAuthor("EnterpriseEvolver.ai")
    def header(number):
        chrome(c, spec['title'], number, spec.get('edition', 'UPDATED 21 DECEMBER 2026'))

    page=1
    header(page)
    y=paragraph(c,spec['title'],PAGE[1]-65,30)
    y=paragraph(c,spec['summary'],y,16)
    y=paragraph(c,"Journey sequence",y-10,20)
    for i,step in enumerate(spec['steps'],1):
        y=paragraph(c,f"{i}. {step['title']}",y)
        if y<120:
            c.showPage(); page+=1; header(page); y=PAGE[1]-65
    for note in spec.get('notes',[]):
        if y<130:
            c.showPage(); page+=1; header(page); y=PAGE[1]-65
        y=paragraph(c,note,y,12)
    c.showPage()
    md=[f"# {spec['title']}","",spec['summary'],"","## Journey sequence",""]
    md += [f"{i}. {s['title']}" for i,s in enumerate(spec['steps'],1)]
    md += ["",*spec.get('notes',[]),""]
    text_page = False
    for i,step in enumerate(spec['steps'],1):
        md += [f"## {i}. {step['title']}", "", step['text'], ""]
        if step.get('capture_note'):
            md += [step['capture_note'], ""]
        if step.get('flow'):
            md += [" → ".join(step["flow"]), ""]
        if not step.get('image'):
            if not text_page or y < 210:
                if text_page: c.showPage()
                page+=1; header(page); y=PAGE[1]-60
                text_page=True
            y=paragraph(c,f"{i}. {step['title']}",y,22)
            y=paragraph(c,step['text'],y)
            if step.get("flow"):
                # A worked example, clearly separate from the historical application captures.
                items = step["flow"]
                width = (PAGE[0] - 88 - 18 * (len(items) - 1)) / len(items)
                if y < 145:
                    raise ValueError("Brand sequence needs more room")
                for j, title in enumerate(items):
                    x = 44 + j * (width + 18)
                    c.setFillColorRGB(.88,.95,.94)
                    c.roundRect(x,y-63,width,53,7,fill=1,stroke=0)
                    c.setFillColorRGB(.08,.32,.37)
                    c.setFont("Helvetica-Bold",15)
                    c.drawCentredString(x+width/2,y-42,title)
                    if j:
                        c.drawString(x-14,y-42,">")
                y -= 76
            y-=16
            continue
        if text_page:
            c.showPage(); text_page=False
        picture=DOCS/'screenshots'/step['image']
        if not picture.is_file(): raise FileNotFoundError(picture)
        with Image.open(picture) as original:
            im=original.convert('RGB')
            if 'crop' in step: im=im.crop(tuple(step['crop']))
            page+=1; header(page)
            y=paragraph(c,f"{i}. {step['title']}",PAGE[1]-60,24)
            y=paragraph(c,step['text'],y)
            if step.get('capture_note'):
                y=paragraph(c,step['capture_note'],y,11)
            bottom=56
            scale=min((PAGE[0]-88)/im.width,(y-bottom)/im.height)
            width,height=im.width*scale,im.height*scale
            c.drawImage(ImageReader(im),(PAGE[0]-width)/2,bottom+(y-bottom-height)/2,width,height)
            c.showPage()
        md += [f"![{step['title']}](screenshots/{step['image']})",""]
    if text_page: c.showPage()
    page+=1; header(page)
    y=paragraph(c,"Sources and capture notes",PAGE[1]-60,24)
    for line in spec['sources']:
        if y < 140:
            c.showPage(); page+=1; header(page); y=PAGE[1]-65
        y=paragraph(c,line,y,12)
    c.save()
    md += ["## Sources and capture notes","",*spec['sources'],""]
    (DOCS/(spec['slug']+'.md')).write_text('\n'.join(md),encoding='utf-8')
    print(f"{path.name}: {page} pages")

if __name__=='__main__':
    for spec in json.loads((DOCS/'journeys.json').read_text(encoding='utf-8')): render(spec)
