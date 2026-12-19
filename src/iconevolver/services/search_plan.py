"""Bounded query expansion and local ranking. No licensing authority."""

from dataclasses import replace
from io import BytesIO
import re

from PIL import Image

from iconevolver.domain.intent import SearchIntent

STYLE = re.compile(r"\b(cartoon|watercolor|watercolour|line art|pixel art|comic book|clipart|sketch)\b", re.I)
ALIASES = {"printing press": ("letterpress", "Gutenberg press")}


def plan_search(text, intent=None):
    """Keep plain literal searches intact. Expand style requests and AI suggestions."""
    if intent is None and not STYLE.search(text):
        return None
    intent = intent or SearchIntent(text, "", "unspecified")
    match = STYLE.search(text)
    subject = text
    if match:
        remainder = " ".join(STYLE.sub("", text, count=1).split())
        subject = re.sub(r"^(?:style |of |a |an )+|(?: in a| in| as a| style)$", "",
                         remainder, flags=re.I).strip() or text
    style = intent.style or (match.group(0) if match else "")
    alternatives = []
    seen = {subject.casefold()}
    for term in (*intent.alternatives, *ALIASES.get(subject.casefold(), ())):
        if term.casefold() not in seen:
            alternatives.append(term)
            seen.add(term.casefold())
    prompt = intent.edit_prompt
    if style and style.casefold() not in prompt.casefold():
        prompt = (f"Render the {subject} in {style} style. Keep the subject recognizable. " + prompt).strip()[:1000]
    return replace(intent, search_terms=subject, style=style, alternatives=tuple(alternatives[:2]), edit_prompt=prompt)


def variants(plan):
    subject = plan.search_terms
    phrase = f'"{subject}"' if " " in subject and '"' not in subject and len(subject) <= 198 else subject
    terms = [phrase, *plan.alternatives]
    if len(terms) == 1 and phrase != subject:
        terms.append(subject)
    if plan.style and len(subject) + len(plan.style) < 200:
        terms.insert(0, f"{subject} {plan.style}")
    return tuple(dict.fromkeys(terms))[:4]


def title_score(asset, plan):
    words = " ".join(re.findall(r"\w+", re.sub("<[^>]*>", " ", asset.title or "").lower().replace("_", " ")))
    score = 0
    for index, subject in enumerate((plan.search_terms, *plan.alternatives)):
        phrase = " ".join(re.findall(r"\w+", subject.lower()))
        if phrase and phrase in words:
            score = max(score, 10 - index)
    if score and plan.style and plan.style.lower() in words:
        score += 5
    return score


def graphic_score(png):
    """Prefer large flat color regions and strong outlines for illustration styles."""
    with Image.open(BytesIO(png), formats=("PNG",)) as image:
        grey = list(image.convert("L").resize((80, 80)).get_flattened_data())
    edges = [abs(a - b) for i, (a, b) in enumerate(zip(grey, grey[1:])) if (i + 1) % 80]
    flat = sum(d < 5 for d in edges) / len(edges)
    contrast = min(1, sum(d > 40 for d in edges) / 300)
    return 3 * flat * contrast
