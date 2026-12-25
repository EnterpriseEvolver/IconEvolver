"""Render the standalone IconEvolver logical architecture diagram (PDF)."""

from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/diagrams/IconEvolver-logical-architecture.pdf"
W, H = 1560, 1000
c = canvas.Canvas(str(OUT), pagesize=(W, H))
c.setTitle("IconEvolver | Logical system architecture with naming shortlist")
NAVY, TEAL, INK, GREY = "#16354B", "#176D74", "#213A4C", "#526A79"


def label(x, y, value, size=16, bold=False, color=INK):
    c.setFillColor(HexColor(color))
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    c.drawString(x, y, value)


def box(x, y, w, h, title, lines, fill="#FFFFFF", heading=TEAL):
    c.setFillColor(HexColor(fill))
    c.setStrokeColor(HexColor("#B7CBD0"))
    c.roundRect(x, y, w, h, 8, fill=1, stroke=1)
    label(x+14, y+h-26, title, 17, True, heading)
    for i, line in enumerate(lines):
        label(x+14, y+h-49-i*20, line, 14)


def boundary(x, y, w, h, title, fill="#F2F7F9"):
    c.setFillColor(HexColor(fill))
    c.setStrokeColor(HexColor("#78949D"))
    c.setDash(7, 5)
    c.roundRect(x, y, w, h, 10, fill=1, stroke=1)
    c.setDash()
    label(x+16, y+h-30, title, 19, True, NAVY)


def arrow(x1, y1, x2, y2, text=None, text_x=None, text_y=None, double=False):
    from math import atan2, cos, sin, pi
    c.setStrokeColor(HexColor(TEAL))
    c.setLineWidth(2)
    c.line(x1, y1, x2, y2)
    angle = atan2(y2-y1, x2-x1)
    for x, y, direction in [(x2, y2, angle)] + ([(x1, y1, angle+pi)] if double else []):
        for offset in (-0.50, 0.50):
            c.line(x, y, x-10*cos(direction+offset), y-10*sin(direction+offset))
    if text:
        label(text_x if text_x is not None else (x1+x2)/2+7,
              text_y if text_y is not None else (y1+y2)/2, text, 12, True, GREY)


c.setFillColor(HexColor(NAVY))
c.rect(0, 911, W, 89, fill=1, stroke=0)
label(34, 965, "ICONEVOLVER  /  LOGICAL SYSTEM ARCHITECTURE", 15, True, "#BBE7E5")
label(34, 928, "Product naming, image discovery and trademark research", 29, True, "#FFFFFF")

# Desktop trust boundary and distinctly owned local components.
boundary(28, 585, 1504, 306, "WINDOWS PC  |  Local trust boundary")
c.setFillColor(HexColor("#E2F0F1"))
c.setStrokeColor(HexColor("#7CA9AE"))
c.roundRect(47, 704, 1466, 135, 9, fill=1, stroke=1)
label(65, 815, "IconEvolver desktop application  |  Python 3.12 · Tkinter / ttk · PyInstaller", 18, True, NAVY)
box(64, 720, 272, 77, "Naming shortlist", ["Product brief + themes", "Local ideas / optional AI refinement"])
box(353, 720, 272, 77, "Name research", ["Selected names + goods or services", "AI screening / public evidence"])
box(642, 720, 272, 77, "Filing guidance", ["Up to five USPTO passages", "Optional cited AI answer"])
box(931, 720, 272, 77, "Images and Community", ["License checks / Pillow / CC0 ZIP", "Catalog and creator portal"])
box(1220, 720, 275, 77, "Optional AI · BYOK", ["LangChain provider adapters", "Text and image requests"])

box(47, 603, 279, 71, "Open English Wordnet 2026", ["Bundled lexicon · offline lookup"], "#FFFFFF")
box(351, 603, 292, 71, "Local application data", ["SQLite · images · lists · ZIP exports"], "#FFFFFF")
box(1008, 603, 312, 71, "Windows Credential Manager", ["OS-managed user API keys · keyring"], "#FFF5DB", NAVY)
label(664, 646, "Browser uploads directly to itch.io", 13, True, GREY)
label(664, 626, "Desktop reads GitHub catalog directly", 13, True, GREY)
arrow(185, 704, 185, 674, "local words", 194, 685, True)
arrow(433, 704, 433, 674, "local files", 442, 685, True)
arrow(1164, 704, 1164, 674, "BYOK keys", 1173, 685, True)

# Direct outbound calls occupy their own routes, outside the Azure boundary.
arrow(138, 585, 138, 492, "HTTPS: public queries", 148, 541, True)
arrow(656, 585, 656, 492, "HTTPS: guide query", 664, 541, True)
arrow(914, 585, 914, 492, "HTTPS: portal / freshness", 922, 541, True)
arrow(1415, 585, 1415, 492, "HTTPS: BYOK", 1424, 541, True)

boundary(28, 236, 360, 256, "PUBLIC SOURCES  |  Direct HTTPS")
box(43, 363, 330, 83, "Name variants after screening", ["GitHub / SourceForge · registry RDAP", "Google Public DNS for .edu delegation"])
box(43, 250, 330, 100, "Image keywords and evidence", ["Openverse / Wikimedia Commons", "Source revision and license metadata", "Original media for verified reuse"])

boundary(410, 236, 746, 256, "MICROSOFT AZURE VM  |  Ubuntu Linux · East US")
box(429, 398, 708, 48, "Nginx · HTTPS/TLS · Certbot", [])
arrow(656, 398, 656, 369, "8082", 665, 382, True)
arrow(914, 398, 914, 369, "8081", 923, 382, True)
box(429, 255, 342, 114, "Trademark retrieval gateway", ["Python WSGI / Gunicorn", "SQLite daily budget · 100 attempts", "systemd credential: Pinecone key"])
box(795, 255, 342, 114, "Community publisher", ["Python WSGI / Gunicorn", "SQLite moderation and listing state", "systemd credential: GitHub App key"])

boundary(1178, 236, 354, 256, "EXTERNAL AI PROVIDERS")
box(1193, 363, 324, 83, "Google Gemini", ["LangChain text · Gen AI SDK images", "Nano Banana image model family"])
box(1193, 292, 324, 59, "OpenAI", ["LangChain text · HTTPS Images API"])
box(1193, 249, 324, 35, "Anthropic Claude (text)", [])

# Remote managed data and Community services are outside the VM boundary.
arrow(600, 236, 600, 187, "HTTPS", 608, 206, True)
arrow(870, 236, 870, 187, "OAuth / ZIP checks", 880, 206, True)
arrow(1093, 236, 1093, 187, "GitHub App API", 1102, 206, True)
box(28, 63, 360, 124, "Official USPTO web guidance", ["Curated corpus: 8 pages / 46 chunks", "Python HTMLParser / chunk records", "Administrator ingestion into Pinecone"], "#E7F4F2")
arrow(388, 125, 410, 125)
box(410, 63, 359, 124, "Pinecone · managed vector DB", ["Integrated semantic embeddings", "Ranked retrieval: up to five passages", "Source URLs and retrieval metadata"], "#E7F4F2")
box(791, 63, 229, 124, "itch.io", ["Creator OAuth / PKCE", "Public artwork ZIPs", "Browser upload"], "#E7F4F2")
box(1042, 63, 255, 124, "GitHub", ["Public Community catalog", "Scoped GitHub App sync", "Anonymous desktop reads"], "#E7F4F2")
box(1319, 63, 213, 124, "Release delivery", ["GitHub Releases", "Azure Artifact Signing", "MSIX / Microsoft Store"], "#F5F0E7", NAVY)

label(28, 26, "Dashed boxes = trust boundaries   ·   Arrows = authorized data flows   ·   BYOK = Bring Your Own Key   ·   Azure keeps Pinecone and GitHub App credentials server-side", 13, color=GREY)
c.showPage()
c.save()
print(OUT)
