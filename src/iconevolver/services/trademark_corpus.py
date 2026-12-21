"""Curated US trademark guidance ingestion, with source-level provenance."""

from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import urlsplit

from iconevolver.discovery.network import PinnedHTTPS, public_address, USER_AGENT

SOURCE_URLS = tuple("https://www.uspto.gov/trademarks/" + path for path in (
    "basics/trademark-process",
    "basics/why-search-similar-trademarks",
    "search/likelihood-confusion",
    "search/comprehensive-clearance-search-similar-trademarks",
    "basics/drawings-and-specimens",
    "trademark-fee-information",
    "apply/intent-use-itu-forms",
    "laws/specimen-refusal-and-how-overcome-refusal",
))


class CorpusError(Exception):
    pass


class GuidanceParser(HTMLParser):
    """Keep substantive page content and omit navigation and executable markup."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_main = False
        self.suppressed = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main = True
        if tag in {"nav", "footer", "aside", "script", "style", "noscript", "header", "form"}:
            self.suppressed.append(tag)
        if self.in_main and not self.suppressed and tag in {"p", "li", "h1", "h2", "h3", "h4", "td", "br"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.suppressed and self.suppressed[-1] == tag:
            self.suppressed.pop()
        if tag == "main":
            self.in_main = False
        if self.in_main and not self.suppressed and tag in {"p", "li", "h1", "h2", "h3", "h4", "td"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_main and not self.suppressed:
            self.parts.append(data)


def fetch_guidance(url):
    if url not in SOURCE_URLS:
        raise CorpusError("Source is outside the curated USPTO corpus.")
    parsed = urlsplit(url)
    conn = PinnedHTTPS(parsed.hostname, public_address(parsed.hostname), 20)
    try:
        conn.request("GET", parsed.path, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
        response = conn.getresponse()
        if response.status != 200 or "text/html" not in response.getheader("Content-Type", ""):
            raise CorpusError(f"USPTO source returned HTTP {response.status} or unexpected content.")
        body = response.read(2_000_001)
        if len(body) > 2_000_000:
            raise CorpusError("USPTO source exceeds the response limit.")
        return body.decode("utf-8", errors="replace")
    finally:
        conn.close()


def chunk_page(url, html, *, retrieved_at=None):
    if url not in SOURCE_URLS:
        raise CorpusError("Source is outside the curated USPTO corpus.")
    parser = GuidanceParser()
    parser.feed(html)
    parser.close()
    words = "".join(parser.parts).split()
    if len(words) < 30:
        raise CorpusError("USPTO page has insufficient main content.")
    retrieved_at = retrieved_at or datetime.now(timezone.utc).isoformat()
    source_id = sha256(url.encode()).hexdigest()[:16]
    chunks = []
    for offset in range(0, len(words), 240):
        passage = " ".join(words[offset:offset + 280])
        if chunks and len(words) - offset <= 40:
            break
        chunks.append({"_id": f"{source_id}-{offset:06d}", "chunk_text": passage,
                       "source_url": url, "retrieved_at": retrieved_at})
    return chunks


def collect_corpus(fetch=fetch_guidance):
    """Fail on incomplete collection before any remote index writes."""
    return [record for url in SOURCE_URLS for record in chunk_page(url, fetch(url))]
