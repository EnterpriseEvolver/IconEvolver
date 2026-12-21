"""Presentation-only formatting for flattened source passages and model text."""

import re


_DUPLICATE_STEP = re.compile(r"\b(Step\s+\d+)\s+Anchor\s+\1\s*:", re.IGNORECASE)
_STEP = re.compile(r"(?<!\w)(?=Step\s+\d+\s*(?::|[-–—]))", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])(?<!\b[A-Za-z]\.)\s+(?=[A-Z])")


def format_passage(text):
    """Restore reading breaks without changing citation tokens or legal wording."""
    cleaned = _DUPLICATE_STEP.sub(r"\1:", text.strip())
    paragraphs = []
    for section in _STEP.split(cleaned):
        section = section.strip()
        if not section:
            continue
        is_step = bool(re.match(r"Step\s+\d+\s*(?::|[-–—])", section, re.IGNORECASE))
        sentences = _SENTENCE.split(section)
        for offset in range(0, len(sentences), 3):
            paragraph = " ".join(sentences[offset:offset + 3])
            if is_step and offset == 0:
                paragraph = "• " + paragraph
            paragraphs.append(paragraph)
    return paragraphs


def answer_lines(answer):
    """Render common lightweight Markdown while retaining bracket citations."""
    for line in answer.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.match(r"^[-*]\s+", line):
            yield "• " + line[2:].strip(), "bullet"
        elif re.match(r"^#{1,6}\s+", line):
            yield re.sub(r"^#{1,6}\s+", "", line), "heading"
        else:
            yield line, "body"
