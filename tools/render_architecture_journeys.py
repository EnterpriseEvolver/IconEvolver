"""Render the approved large-print, US Letter landscape architecture Help guide."""

from html import escape
from io import BytesIO
from pathlib import Path
import re

from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle, Spacer, Flowable

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/ICONEVOLVER_ARCHITECTURE_JOURNEYS.md"
ARCHITECTURE = ROOT / "docs/diagrams/IconEvolver-logical-architecture.pdf"
OUTPUT = ROOT / "output/pdf/06-understand-iconevolver-architecture.pdf"
W, H = 792, 612
M = 19
CONTENT_W = W - 2 * M
TOP, BOTTOM = 574, 27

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
    1: [("Build a shortlist on the desktop", [
        ("local", "Describe the product", "Purpose, intended goods and themes"),
        ("local", "Open English Wordnet", "Local lexicon and word combinations"),
        ("ai", "Optional refinement", "Send brief and list after consent"),
        ("local", "Choose candidates", "Add your ideas and select 1 to 5")]),
        ("Check only selected names", [
        ("ai", "Preliminary assessment", "Text model + USPTO summaries"),
        ("local", "Check the response", "Validate category and references"),
        ("public", "If favorable", "Repositories, registries and DNS"),
        ("local", "Compare evidence", "Matches, unknowns and source links")]),
        ("Pick a visual treatment locally, then review the search", [
        ("local", "Pick one name", "LeapFrame: Motion, jumping frog"),
        ("local", "Describe your image", "Review or edit prefilled keywords"),
        ("public", "Find & modify", "Openverse / Wikimedia Commons"),
        ("local", "Review reuse terms", "Source checks and policy engine")])],
    2: [("Configure and authorize a provider", [
        ("local", "AI settings", "Tkinter: select provider and model"),
        ("public", "Provider portal", "Browser: API key and billing"),
        ("local", "Credential store", "Python key validation / session"),
        ("local", "Optional OS vault", "keyring / Windows Credential Manager"),
        ("ai", "Later AI operation", "Chosen provider; BYOK credential used")])],
    3: [("Standard image search", [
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
    4: [("AI interprets the description once", [
        ("local", "Search with AI", "Description; selected BYOK text provider"),
        ("ai", "LangChain prompt", "Gemini / OpenAI / Claude text operation"),
        ("local", "Structured response", "JSON Schema / dataclass validation"),
        ("local", "Keywords in UI", "Subject, style and alternate terms")]),
        ("Handoff: review keywords if selected, otherwise automatically search", [
        ("local", "Review or continue", "Tkinter / ordinary Find & modify"),
        ("local", "Search variants", "Python search planner"),
        ("public", "Openverse / Commons", "HTTPS keyword queries and pagination"),
        ("local", "Results", "Deterministic policy, ranking and Pillow")])],
    5: [("Deterministic verification and acceptance", [
        ("local", "Verify license", "Tkinter: selected image"),
        ("public", "Commons evidence", "HTTPS canonical file / terms"),
        ("local", "Policy engine", "Exact license, use and obligations"),
        ("local", "User acceptance", "Explicit credit / ShareAlike; eligible or blocked")]),
        ("Optional text-only review", [
        ("local", "AI review consent", "Public evidence and intended use"),
        ("ai", "LangChain text model", "Structured advisory assessment; BYOK"),
        ("local", "Validate grant / evidence", "Python compares supported exact rights text"),
        ("local", "Decision + saved report", "Policy engine and Tkinter")])],
    6: [("Local edit", [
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
    7: [("Text-to-image creation", [
        ("local", "Create from scratch", "Tkinter: prompt and provider/model"),
        ("local", "User clicks Generate", "BYOK, request validation"),
        ("ai", "LangChain image runnable", "Google Gen AI or OpenAI Images API"),
        ("local", "Decode and review", "Pillow / model and image hashes"),
        ("local", "Save or My Images", "Pillow export / SQLite / provenance")])],
    8: [("Private local image", [
        ("local", "Import file", "Tkinter / local Windows file picker"),
        ("local", "Decode photo", "Pillow JPEG / MPO primary / EXIF"),
        ("local", "Permission + apply", "Python permission record / local edits"),
        ("local", "Private preview / draft", "Pillow and SQLite; internal export")]),
        ("Optional paid private edit", [
        ("local", "AI edit / consent", "Review edited preview and approve upload"),
        ("local", "Prepare preview", "Pillow clears hidden pixels / metadata"),
        ("ai", "Image adapter", "LangChain → Google / OpenAI; BYOK"),
        ("local", "Separate private result", "Pillow / hashes / private record")])],
    9: [("Library to printable collage", [
        ("local", "Save to My Images", "Tkinter / SQLite image records"),
        ("local", "Select and order", "SQLite named list and ordering"),
        ("local", "Create collage", "Python validates layout and permission"),
        ("local", "Preview", "Pillow raster compositor"),
        ("local", "Export PNG + JPEG", "Pillow / provenance / local files")])],
    10: [("Brand asset and filing preparation", [
        ("local", "Save as Brand Asset", "Tkinter: artwork, brand name, owner"),
        ("public", "Check source terms", "Verified-source Commons CC0 check"),
        ("local", "Claim mark if chosen", "User-approved TM indication"),
        ("local", "Prepare filing package", "Pillow JPG / ICO / notice / provenance"),
        ("local", "Protect local artwork", "SQLite/hash reservation blocks sharing")])],
    11: [("Administrator: build the official guidance corpus", [
        ("public", "Official USPTO pages", "Eight curated source URLs"),
        ("local", "Extract and chunk", "Python HTMLParser / 280 words, overlap"),
        ("host", "Pinecone Documents API", "46 records / integrated embeddings")]),
        ("User: Find guidance or Ask AI; each reserves one retrieval attempt", [
        ("local", "Trademark Advisor", "Tkinter: question / allowance"),
        ("host", "Azure gateway", "Nginx / Gunicorn / SQLite budget"),
        ("host", "Pinecone retrieval", "Hosted key / semantic top five passages"),
        ("local", "Validate passages", "Python validates source URLs and text"),
        ("ai", "If Ask AI selected", "LangChain BYOK: passages + cited answer")])],
    12: [("Browse Community", [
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
    13: [("Development and release delivery", [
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


def style(name, size, bold=False, color=INK, leading=None):
    return ParagraphStyle(
        name, fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size, leading=leading or size * 1.14, textColor=HexColor(color),
    )


def para(text, size, bold=False, color=INK, leading=None):
    return Paragraph(markup(text), style("text", size, bold, color, leading))


class TechnologyFlow(Flowable):
    """Measure each lane's text before drawing its boxes and arrows."""

    def __init__(self, lanes, size):
        super().__init__()
        self.rows = []
        self.gap = 13
        self.label = style("flow label", size, True, TEAL)
        node_title = style("node title", size + 0.1, True, NAVY)
        node_body = style("node body", max(8.4, size - 0.65))
        for label, nodes in lanes:
            node_w = (CONTENT_W - self.gap * (len(nodes) - 1)) / len(nodes)
            data = []
            for kind, title, body in nodes:
                title_p = Paragraph(escape(title), node_title)
                body_p = Paragraph(escape(body).replace("→", " to "), node_body)
                title_height = title_p.wrap(node_w - 12, 100)[1]
                body_height = body_p.wrap(node_w - 12, 100)[1]
                data.append((kind, title_p, body_p, title_height, body_height))
            row_height = max(th + bh + 13 for _, _, _, th, bh in data)
            self.rows.append((label, node_w, row_height, data))
        self.height = sum(row_height + size + 8 for _, _, row_height, _ in self.rows)

    def wrap(self, avail_width, avail_height):
        return CONTENT_W, self.height

    def draw(self):
        c = self.canv
        top = self.height
        for label, node_w, row_height, data in self.rows:
            lp = Paragraph(escape(label), self.label)
            lh = lp.wrap(CONTENT_W, 50)[1]
            lp.drawOn(c, 0, top - lh)
            rowtop = top - lh - 3
            y = rowtop - row_height
            for i, (kind, title, body, th, bh) in enumerate(data):
                x = i * (node_w + self.gap)
                fill, border = PALETTE[kind]
                c.setFillColor(HexColor(fill))
                c.setStrokeColor(HexColor(border))
                c.roundRect(x, y, node_w, row_height, 4, fill=1, stroke=1)
                title.drawOn(c, x + 6, rowtop - 5 - th)
                body.drawOn(c, x + 6, rowtop - 7 - th - bh)
                if i + 1 < len(data):
                    mid = y + row_height / 2
                    start, end = x + node_w + 2, x + node_w + self.gap - 2
                    c.setStrokeColor(HexColor(TEAL))
                    c.setLineWidth(0.8)
                    c.line(start, mid, end, mid)
                    c.line(end - 4, mid + 3, end, mid)
                    c.line(end - 4, mid - 3, end, mid)
            top -= row_height + self.label.fontSize + 8

def make_table(lines, size):
    rows = [[v.strip() for v in line.strip().strip('|').split('|')]
            for line in lines if not re.fullmatch(r'[| :\-]+',line)]
    cells = [[para(v,size,i==0,'#FFFFFF' if i==0 else INK) for v in row] for i,row in enumerate(rows)]
    factors = (0.22,0.51,0.27) if len(rows[0]) == 3 else (0.27,0.73)
    t = Table(cells,colWidths=[CONTENT_W*f for f in factors],hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),HexColor(NAVY)),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[white,HexColor('#F2F7F8')]),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),
        ('TOPPADDING',(0,0),(-1,-1),2),('BOTTOMPADDING',(0,0),(-1,-1),2),
        ('LINEBELOW',(0,1),(-1,-1),0.25,HexColor('#D3E0E3'))]))
    return t

def flowables(lines, size):
    items = []
    table = []
    for line in lines + [""]:
        if line.startswith('|'):
            table.append(line)
            continue
        if table:
            items.extend([make_table(table, size), Spacer(1, 4)])
            table = []
        if line.startswith('## '):
            heading = line[3:]
            match = re.match(r'(\d+)\. ',heading)
            items.extend([para(heading, max(15.2, size + 5), True, NAVY), Spacer(1, 5)])
            if match:
                items.extend([TechnologyFlow(FLOWS[int(match[1])], size), Spacer(1, 3)])
        elif line.startswith('### '):
            items.extend([para(line[4:], size + 1.5, True, TEAL), Spacer(1, 3)])
        elif line.startswith('# ') or not line:
            continue
        else:
            items.extend([para(line, size), Spacer(1, 3)])
    return items


def chrome(c, page_number, version):
    c.setFillColor(HexColor(NAVY))
    c.rect(0, H - 25, W, 25, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(M, H - 16, "ICONEVOLVER  /  UNDERSTAND THE ARCHITECTURE")
    c.setFont("Helvetica", 8)
    c.drawRightString(W - M, H - 16, f"{version}  |  Technical guide")
    x = M
    legend = [("local", "Local Windows"), ("public", "Public/API"), ("ai", "Optional paid AI"),
              ("host", "Hosted service"), ("delivery", "Development / release")]
    for kind, title in legend:
        fill, border = PALETTE[kind]
        c.setFillColor(HexColor(fill))
        c.setStrokeColor(HexColor(border))
        c.roundRect(x, 8, 10, 9, 2, fill=1, stroke=1)
        c.setFillColor(HexColor(INK))
        c.setFont("Helvetica", 8)
        c.drawString(x + 13, 9, title)
        x += 105
    c.drawRightString(W - M, 9, str(page_number))

def add_landscape_cover(writer):
    """Center the original system diagram on the same US Letter landscape page."""
    cover = writer.add_page(PdfReader(ARCHITECTURE).pages[0])
    cover.scale_by(min(780 / float(cover.mediabox.width), 600 / float(cover.mediabox.height)))
    width, height = float(cover.mediabox.width), float(cover.mediabox.height)
    left, bottom = -(W - width) / 2, -(H - height) / 2
    for box in ("mediabox", "cropbox", "trimbox", "bleedbox", "artbox"):
        setattr(cover, box, RectangleObject((left, bottom, left + W, bottom + H)))


def build(output=OUTPUT):
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    version = re.search(r"^\*\*Version ([^|]+)\| Technical guide\*\*$", "\n".join(lines), re.MULTILINE).group(1).strip()
    pages = []
    current = []
    # Keep the introduction with journey one and the references with the cost guide.
    for line in lines:
        if line.startswith("## ") and not line.startswith(("## 1.", "## Implementation references")):
            pages.append(current)
            current = []
        current.append(line)
    pages.append(current)
    assert len(pages) == len(FLOWS) + 1

    body = BytesIO()
    c = canvas.Canvas(body, pagesize=(W, H))
    for page_number, page_lines in enumerate(pages, 2):
        # Fit the largest readable quarter-point font that keeps this scenario on its page.
        for quarter in range(48, 31, -1):
            size = quarter / 4
            items = flowables(page_lines, size)
            dimensions = [item.wrap(CONTENT_W, TOP - BOTTOM) for item in items]
            if sum(height for _, height in dimensions) <= TOP - BOTTOM:
                break
        else:
            raise RuntimeError(f"Page {page_number} contents exceed available height")
        chrome(c, page_number, version)
        y = TOP
        for item, (width, height) in zip(items, dimensions):
            if width > CONTENT_W + 0.1:
                raise RuntimeError(f"Page {page_number} oversized item {width}")
            y -= height
            item.drawOn(c, M, y)
        assert y >= BOTTOM
        print(f"Page {page_number}: {size:.2f} pt text, {y - BOTTOM:.1f} pt free")
        c.showPage()
    c.save()
    body.seek(0)
    writer = PdfWriter()
    add_landscape_cover(writer)
    writer.append(PdfReader(body), import_outline=False)
    writer.add_metadata({"/Title": "Understand the IconEvolver Architecture - Landscape Large Print", "/Author": "EnterpriseEvolver.ai"})
    with output.open("wb") as stream:
        writer.write(stream)
    print(f"{output}: {len(writer.pages)} pages")


if __name__ == "__main__":
    build()
