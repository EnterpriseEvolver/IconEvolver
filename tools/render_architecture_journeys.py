"""Render the architecture guide from Markdown and explicit technology flows."""

from html import escape
from io import BytesIO
from pathlib import Path
import re

from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    Flowable, KeepTogether, LongTable, PageBreak, Paragraph, SimpleDocTemplate,
    Spacer, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/ICONEVOLVER_ARCHITECTURE_JOURNEYS.md"
ARCHITECTURE = ROOT / "docs/diagrams/IconEvolver-logical-architecture.pdf"
OUTPUT = ROOT / "output/pdf/06-understand-iconevolver-architecture.pdf"
PAGE = (1560, 1000)
MARGIN = 44
WIDTH = PAGE[0] - MARGIN * 2 - 12
INK, NAVY, TEAL = "#213A4C", "#16354B", "#176D74"
PALETTE = {
    "local": ("#E8F1F4", "#31617A"),
    "public": ("#E4F3F0", "#176D74"),
    "ai": ("#FFF0D6", "#A35A13"),
    "host": ("#EEEAF7", "#6958A2"),
    "delivery": ("#F1F3F5", "#526A79"),
}

# Each lane follows a distinct control/data path. Node order is the arrow order.
FLOWS = {
    1: [("Configure and authorize a provider", [
        ("local", "AI settings", "Tkinter: select provider and model"),
        ("public", "Provider portal", "Browser: API key and billing"),
        ("local", "Credential store", "Python key validation / session"),
        ("local", "Optional OS vault", "keyring / Windows Credential Manager"),
        ("ai", "Later AI operation", "Chosen provider; BYOK credential used")])],
    2: [("Standard image search", [
        ("local", "Find & modify", "Tkinter: query, scope, license preference"),
        ("local", "Search plan", "Python: keywords, variants, bounds"),
        ("public", "Discovery APIs", "Openverse / MediaWiki over HTTPS"),
        ("public", "Source evidence", "Commons file / revision corroboration"),
        ("local", "Decision + preview", "Policy engine / Pillow / Tkinter")]),
        ("Browse already retrieved records or request another catalog page", [
        ("local", "Filter results", "Local policy status / visible records"),
        ("local", "Load more", "Saved continuation / deduplication"),
        ("public", "Catalog API", "Next page and source checks"),
        ("local", "Updated results", "Python policy / Tkinter; no model request")])],
    3: [("AI interprets the description once", [
        ("local", "Search with AI", "Description; selected BYOK text provider"),
        ("ai", "LangChain prompt", "Gemini / OpenAI / Claude text operation"),
        ("local", "Structured response", "JSON Schema / dataclass validation"),
        ("local", "Keywords in UI", "Subject, style and alternate terms")]),
        ("Handoff: review keywords if selected, otherwise automatically search", [
        ("local", "Review or continue", "Tkinter / ordinary Find & modify"),
        ("local", "Search variants", "Python search planner"),
        ("public", "Openverse / Commons", "HTTPS keyword queries and pagination"),
        ("local", "Results", "Deterministic policy, ranking and Pillow")])],
    4: [("Deterministic verification and acceptance", [
        ("local", "Verify license", "Tkinter: selected image"),
        ("public", "Commons evidence", "HTTPS canonical file / terms"),
        ("local", "Policy engine", "Exact license, use and obligations"),
        ("local", "User acceptance", "Explicit credit / ShareAlike; eligible or blocked")]),
        ("Optional text-only review", [
        ("local", "AI review consent", "Public evidence and intended use"),
        ("ai", "LangChain text model", "Structured advisory assessment; BYOK"),
        ("local", "Validate grant / evidence", "Python compares supported exact rights text"),
        ("local", "Decision + saved report", "Policy engine and Tkinter")])],
    5: [("Local edit", [
        ("local", "Edit & export", "Selected eligible result"),
        ("public", "Source guard", "Fresh Commons evidence / original bytes"),
        ("local", "Pillow style", "Crop, shape and transform on PC"),
        ("local", "Review and save", "Pillow PNG / ICO / Teams; notices / hashes")]),
        ("Explicit paid image edit", [
        ("local", "Provider + prompt", "Tkinter / BYOK key; source guard"),
        ("ai", "LangChain image call", "Google Gen AI SDK / OpenAI Images API"),
        ("local", "Validated result", "Pillow / model metadata / provenance"),
        ("public", "Recheck source", "HTTPS source authorization for export"),
        ("local", "Export", "Pillow / JSON / SHA-256; no new model call")])],
    6: [("Text-to-image creation", [
        ("local", "Create from scratch", "Tkinter: prompt and provider/model"),
        ("local", "User clicks Generate", "BYOK, request validation"),
        ("ai", "LangChain image runnable", "Google Gen AI or OpenAI Images API"),
        ("local", "Decode and review", "Pillow / model and image hashes"),
        ("local", "Save or My Images", "Pillow export / SQLite / provenance")])],
    7: [("Private local image", [
        ("local", "Import file", "Tkinter / local Windows file picker"),
        ("local", "Decode photo", "Pillow JPEG / MPO primary / EXIF"),
        ("local", "Permission + apply", "Python permission record / local edits"),
        ("local", "Private preview / draft", "Pillow and SQLite; internal export")]),
        ("Optional paid private edit", [
        ("local", "AI edit / consent", "Review edited preview and approve upload"),
        ("local", "Prepare preview", "Pillow clears hidden pixels / metadata"),
        ("ai", "Image adapter", "LangChain → Google / OpenAI; BYOK"),
        ("local", "Separate private result", "Pillow / hashes / private record")])],
    8: [("Library to printable collage", [
        ("local", "Save to My Images", "Tkinter / SQLite image records"),
        ("local", "Select and order", "SQLite named list and ordering"),
        ("local", "Create collage", "Python validates layout and permission"),
        ("local", "Preview", "Pillow raster compositor"),
        ("local", "Export PNG + JPEG", "Pillow / provenance / local files")])],
    9: [("Brand asset and filing preparation", [
        ("local", "Save as Brand Asset", "Tkinter: artwork, brand name, owner"),
        ("public", "Check source terms", "Verified-source Commons CC0 check"),
        ("local", "Claim mark if chosen", "User-approved TM indication"),
        ("local", "Prepare filing package", "Pillow JPG / ICO / notice / provenance"),
        ("local", "Protect local artwork", "SQLite/hash reservation blocks sharing")])],
    10: [("Administrator: build the official guidance corpus", [
        ("public", "Official USPTO pages", "Eight curated source URLs"),
        ("local", "Extract and chunk", "Python HTMLParser / 280 words, overlap"),
        ("host", "Pinecone Documents API", "46 records / integrated embeddings")]),
        ("User: Find guidance or Ask AI; each reserves one retrieval attempt", [
        ("local", "Trademark Advisor", "Tkinter: question / allowance"),
        ("host", "Azure gateway", "Nginx / Gunicorn / SQLite budget"),
        ("host", "Pinecone retrieval", "Hosted key / semantic top five passages"),
        ("local", "Validate passages", "Python validates source URLs and text"),
        ("ai", "If Ask AI selected", "LangChain BYOK: passages + cited answer")])],
    11: [("Browse Community", [
        ("local", "Search Community", "Tkinter: public catalog query"),
        ("public", "GitHub catalog", "Anonymous read over HTTPS"),
        ("host", "Azure freshness check", "Publisher catalog generation"),
        ("local", "Display or open", "Python filters / browser opens itch.io")]),
        ("Publish eligible Community artwork", [
        ("local", "Save / Copy to Community", "Policy + CC0 consent / hashed ZIP"),
        ("public", "itch.io project", "Explicit browser upload / creator OAuth"),
        ("host", "Azure publisher", "Nginx / Gunicorn / SQLite verification"),
        ("public", "Scoped GitHub App", "RSA JWT / catalog metadata sync"),
        ("local", "Other desktops", "Browse current public catalog")])],
    12: [("Development and release delivery", [
        ("delivery", "Code and dependencies", "Git / Codex / VS Code / uv"),
        ("delivery", "Verification", "pytest / synthetic fixtures / smoke tests"),
        ("delivery", "Package", "PyInstaller / Python / Tcl-Tk"),
        ("delivery", "Sign and verify", "Azure Artifact Signing / SignTool"),
        ("delivery", "Distribute", "GitHub Releases / MakeAppx / Microsoft Store")]),
        ("Operate shared services", [
        ("delivery", "Operator deployment", "Azure CLI / Run Command / Bash"),
        ("host", "Ubuntu services", "systemd / Nginx / Gunicorn / TLS"),
        ("host", "Restricted state", "SQLite / server-held credentials"),
        ("local", "Desktop support", "ReportLab Help PDFs / local viewer")])],
}


def style(name, size, leading=None, bold=False, color=INK, **kw):
    return ParagraphStyle(name, fontName="Helvetica-Bold" if bold else "Helvetica",
                          fontSize=size, leading=leading or size*1.25,
                          textColor=HexColor(color), **kw)


BODY = style("body", 15, spaceAfter=6)
SECTION = style("section", 28, bold=True, color=NAVY, spaceAfter=10)
SUB = style("subsection", 20, bold=True, color=TEAL, spaceBefore=8, spaceAfter=6)
CELL = style("cell", 14, 18)
HEADER = style("column header", 14, 18, bold=True, color="#FFFFFF")
NODE_TITLE = style("node title", 16, 19, bold=True, color=NAVY)
NODE_BODY = style("node body", 13, 16)
LINK_BASE = "https://github.com/EnterpriseEvolver/IconEvolver/blob/master/"


def markup(text):
    text = escape(text).replace("→", " to ")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+)`", r'<font name="Courier">\1</font>', text)

    def link(match):
        name, target = match.groups()
        path = (SOURCE.parent / target).resolve().relative_to(ROOT).as_posix()
        return f'<link href="{LINK_BASE}{path}" color="{TEAL}">{name}</link>'

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)


class TechnologyFlow(Flowable):
    """Draw the technology paths in horizontal rows, with color-coded boundaries."""

    def __init__(self, lanes):
        super().__init__()
        self.lanes = lanes
        self.height = len(lanes)*107 + 10

    def wrap(self, avail_width, avail_height):
        self.width = avail_width
        return self.width, self.height

    def draw(self):
        c = self.canv
        for index, (title, nodes) in enumerate(self.lanes):
            top = self.height-index*107
            c.setFont("Helvetica-Bold", 13)
            c.setFillColor(HexColor(TEAL))
            c.drawString(0, top-12, title)
            gap = 35
            node_w = (self.width-gap*(len(nodes)-1))/len(nodes)
            for k, (kind, name, text) in enumerate(nodes):
                x, y, height = k*(node_w+gap), top-93, 70
                background, border = PALETTE[kind]
                c.setFillColor(HexColor(background))
                c.setStrokeColor(HexColor(border))
                c.roundRect(x, y, node_w, height, 7, fill=1, stroke=1)
                for value, font, position in ((name, NODE_TITLE, top-30), (text, NODE_BODY, top-53)):
                    para = Paragraph(escape(value).replace("→", " to "), font)
                    _, h = para.wrap(node_w-22, height)
                    para.drawOn(c, x+11, position-h)
                if k < len(nodes)-1:
                    start, end, mid = x+node_w+3, x+node_w+gap-4, y+height/2
                    c.setStrokeColor(HexColor(TEAL))
                    c.setLineWidth(1.7)
                    c.line(start, mid, end, mid)
                    c.line(end-8, mid+5, end, mid)
                    c.line(end-8, mid-5, end, mid)


def table(lines):
    rows = [[x.strip() for x in line.strip().strip("|").split("|")]
            for line in lines if not re.fullmatch(r"[| :\-]+", line)]
    cells = [[Paragraph(markup(value), HEADER if i == 0 else CELL) for value in row]
             for i, row in enumerate(rows)]
    widths = [WIDTH*0.22, WIDTH*0.50, WIDTH*0.28] if len(rows[0]) == 3 else [WIDTH*0.27, WIDTH*0.73]
    t = LongTable(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(NAVY)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, HexColor("#F2F7F8")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, 0), 1, HexColor(NAVY)),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, HexColor("#D3E0E3")),
    ]))
    return t


def chrome(c, doc):
    c.setFillColor(HexColor(NAVY))
    c.rect(0, PAGE[1]-45, PAGE[0], 45, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(MARGIN, PAGE[1]-29, "ICONEVOLVER  /  UNDERSTAND THE ARCHITECTURE")
    c.setFont("Helvetica", 12)
    c.drawRightString(PAGE[0]-MARGIN, PAGE[1]-29, "0.7.7  |  Technical guide")
    colors = [("local", "Local Windows"), ("public", "Public/API"), ("ai", "Optional paid AI"),
              ("host", "Hosted service"), ("delivery", "Development / release")]
    x = MARGIN
    for kind, title in colors:
        background, border = PALETTE[kind]
        c.setFillColor(HexColor(background))
        c.setStrokeColor(HexColor(border))
        c.roundRect(x, 20, 16, 14, 3, fill=1, stroke=1)
        c.setFillColor(HexColor(INK))
        c.setFont("Helvetica", 11)
        c.drawString(x+21, 22, title)
        x += 165
    c.setFillColor(HexColor(INK))
    c.drawRightString(PAGE[0]-MARGIN, 22, f"{doc.page+1}")


def build():
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    story = []
    table_lines = []
    main_section = 0
    for line in lines + [""]:
        if line.startswith("|"):
            table_lines.append(line)
            continue
        if table_lines:
            story.extend([table(table_lines), Spacer(1, 8)])
            table_lines = []
        if line.startswith("## "):
            match = re.match(r"## (\d+)\. (.*)", line)
            if main_section and line != "## Implementation references":
                story.append(PageBreak())
            elif line == "## Implementation references":
                story.append(Spacer(1, 15))
            if match:
                main_section = int(match[1])
                story.append(KeepTogether([Paragraph(markup(line[3:]), SECTION), TechnologyFlow(FLOWS[main_section])]))
            else:
                story.append(Paragraph(markup(line[3:]), SECTION))
        elif line.startswith("### "):
            story.append(Paragraph(markup(line[4:]), SUB))
        elif line.startswith("# "):
            # The existing logical architecture diagram serves as the cover.
            continue
        elif line:
            story.append(Paragraph(markup(line), BODY))

    assert main_section == len(FLOWS)
    body = BytesIO()
    doc = SimpleDocTemplate(body, pagesize=PAGE, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=63, bottomMargin=43, title="Understand the IconEvolver Architecture")
    doc.build(story, onFirstPage=chrome, onLaterPages=chrome)
    writer = PdfWriter()
    writer.append(PdfReader(ARCHITECTURE), import_outline=False)
    writer.append(PdfReader(body), import_outline=False)
    writer.add_metadata({"/Title": "Understand the IconEvolver Architecture", "/Author": "EnterpriseEvolver.ai"})
    with OUTPUT.open("wb") as stream:
        writer.write(stream)
    print(f"{OUTPUT}: {len(writer.pages)} pages")


if __name__ == "__main__":
    build()
