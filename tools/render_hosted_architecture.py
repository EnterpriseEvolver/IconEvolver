"""Render the current IconEvolver logical system and trust boundaries."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/diagrams/IconEvolver-hosted-architecture.pdf"
W, H = 1440, 900
c = canvas.Canvas(str(OUT), pagesize=(W, H))
c.setTitle("IconEvolver logical system architecture | Hosted Trademark Advisor")
NAVY, INK, TEAL, GREY = "#153246", "#20394A", "#126E75", "#526675"


def label(x, y, text, size=17, bold=False, color=INK):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.drawString(x, y, text)


def box(x, y, w, h, title, lines, color="#FFFFFF"):
    c.setFillColor(HexColor(color)); c.setStrokeColor(HexColor("#B5CED3"))
    c.roundRect(x, y, w, h, 8, fill=1, stroke=1)
    label(x+14, y+h-26, title, 17, True, TEAL)
    for i, line in enumerate(lines):
        label(x+14, y+h-51-i*22, line, 14)


def boundary(x, y, w, h, title):
    c.setFillColor(HexColor("#F2F7F9")); c.setStrokeColor(HexColor("#63818B"))
    c.setDash(7, 5); c.roundRect(x, y, w, h, 10, fill=1, stroke=1); c.setDash()
    label(x+14, y+h-30, title, 19, True, NAVY)


def arrow(x, y1, y2, text=None):
    c.setStrokeColor(HexColor(TEAL)); c.setLineWidth(2)
    c.line(x, y1, x, y2)
    c.line(x-5, y2+9, x, y2); c.line(x+5, y2+9, x, y2)
    if text:
        label(x+9, (y1+y2)/2-4, text, 12, True, GREY)


c.setFillColor(HexColor(NAVY)); c.rect(0, 792, W, 108, fill=1, stroke=0)
label(36, 856, "ICONEVOLVER  /  SYSTEM ARCHITECTURE", 15, True, "#AFDFDD")
label(36, 815, "Local naming, public research and hosted guidance", 31, True, "#FFFFFF")
boundary(26, 577, 1388, 195, "Windows desktop trust boundary  ·  Python 3.12 / Tkinter / PyInstaller")
box(43, 617, 320, 103, "Image License Advisor", ["Search & verify / deterministic policy", "Local edit and export"])
box(388, 617, 320, 103, "Trademark Advisor", ["Local WordNet / selected name checks", "Hosted USPTO guidance + optional AI"])
box(733, 617, 320, 103, "Community", ["Browse published catalog", "Browser sharing / ZIP export"])
box(1078, 617, 320, 103, "AI providers · BYOK", ["LangChain reasoning / image editing", "Explicit paid model calls"])
label(44, 590, "Local storage: Windows Credential Manager (AI keys), image library, exports and provenance", 15, color=GREY)
arrow(203, 577, 531, "Direct HTTPS")
arrow(548, 577, 546, "Guidance")
arrow(893, 577, 546, "HTTPS")
arrow(1238, 577, 405, "HTTPS")
boundary(376, 218, 690, 329, "Azure Community VM  ·  East US  ·  Ubuntu")
box(394, 438, 654, 66, "Nginx HTTPS / TLS (443)", ["80 redirects to HTTPS · IP limits · no public SSH"], "#FFFFFF")
arrow(548, 438, 405, "loopback 8082")
arrow(893, 438, 405, "loopback 8081")
box(394, 290, 310, 115, "Trademark retrieval gateway", ["Gunicorn / Python WSGI", "Fixed corpus, max five passages", "100 attempts/day · SQLite"])
box(738, 290, 310, 115, "Community publisher", ["Gunicorn / Python WSGI", "itch.io OAuth / ZIP verification", "Catalog sync + moderation"])
label(408, 263, "systemd credential: Pinecone project key", 13, True)
label(408, 243, "root-owned file; no desktop key", 13, color=GREY)
label(752, 263, "systemd GitHub App credential", 13, True)
label(752, 243, "Private SQLite state", 13, color=GREY)
boundary(26, 218, 339, 313, "Public sources")
box(43, 377, 306, 108, "Name variants", ["GitHub / SourceForge / RDAP", "Google DNS for .edu delegation", "Follows favorable AI screening"])
box(43, 238, 306, 123, "Openverse / Wikimedia", ["User-entered search keywords", "License and provenance evidence", "Verified image bytes"])
box(1078, 280, 320, 125, "External model APIs", ["Google Gemini · OpenAI · Anthropic", "User-owned API credential (BYOK)", "Text and image request as configured"])
arrow(548, 218, 175, "HTTPS")
arrow(893, 218, 175, "HTTPS")
box(394, 56, 310, 119, "Pinecone · managed vector DB", ["USPTO corpus: 8 pages / 46 chunks", "NVIDIA 1,024-dim embeddings", "Cosine rank · data-plane search"], "#E7F4F2")
box(738, 56, 310, 119, "itch.io and GitHub", ["Artwork hosting / OAuth identity", "Scoped App mirrors public catalog", "Desktop can browse catalog anonymously"], "#E7F4F2")
label(43, 20, "Trust boundaries are dashed. Outbound network calls use HTTPS. The AI answer is advisory; source eligibility remains deterministic.", 13, color=GREY)
c.showPage(); c.save()
print(OUT)
