"""Local visual directions for an editable catalog query."""

from dataclasses import dataclass
import re

from iconevolver.domain.intent import bounded_text


@dataclass(frozen=True)
class Treatment:
    title: str
    meaning: str
    keywords: str


# Only curated subjects can enter an automatic suggestion. Private inputs supply
# context for choosing a family, never fragments to append to the public query.
FAMILIES = (
    ("leap jump frog hop bounce",
     (Treatment("Motion", "A frog in midair suggests a quick change.", "jumping frog"),
      Treatment("Transformation", "Folded paper turns a flat sheet into a recognizable animal.", "origami frog"),
      Treatment("Natural frame", "A single leaf frames the frog in a simple silhouette.", "frog on leaf"))),
    ("security secure protection guard protect threats threat vigilance risk shield privacy shelter safeguard",
     (Treatment("Watchfulness", "An owl's eyes suggest attention to detail.", "owl eyes"),
      Treatment("Protection", "A sturdy shell suggests a built-in defense.", "turtle shell"),
      Treatment("Early warning", "A lighthouse makes hazards visible from a distance.", "lighthouse beam"))),
    ("image images artwork drawing photos photo picture pictures logo icon icons editing design palette create transformation",
     (Treatment("Transformation", "A butterfly suggests a new form emerging from the original.", "butterfly wings"),
      Treatment("Color", "A prism turns one beam into a range of colors.", "glass prism rainbow"),
      Treatment("Craft", "A folded paper bird suggests shaping something by hand.", "origami crane"))),
    ("time calendar task tasks schedule planning organizer organize productivity workflow team teams",
     (Treatment("Timing", "An hourglass makes the passage of time visible.", "hourglass"),
      Treatment("Collaboration", "A honeycomb shows individual parts working together.", "honeycomb"),
      Treatment("Progress", "A staircase suggests work advancing one step at a time.", "spiral staircase"))),
    ("search navigation find guide map discover discovery explore travel route compass journey",
     (Treatment("Direction", "A compass needle suggests choosing a path.", "compass needle"),
      Treatment("Discovery", "A magnifying glass suggests finding hidden details.", "magnifying glass"),
      Treatment("Guidance", "A trail marker points toward the next step.", "trail sign"))),
    ("growth grow education learning learn teach garden nature evolve evolution",
     (Treatment("Growth", "A sprout suggests a new capability taking root.", "seedling"),
      Treatment("Change", "A butterfly emerging conveys transformation.", "emerging butterfly"),
      Treatment("Knowledge", "An open book suggests learning and exploration.", "open book"))),
)
DEFAULT = (
    Treatment("Connection", "A bridge links two sides of a problem.", "arched bridge"),
    Treatment("Clarity", "A lantern lights the way through uncertainty.", "glowing lantern"),
    Treatment("Momentum", "A sail catches the wind and moves forward.", "sailboat"),
)


def visual_treatments(name, description="", themes=""):
    """Prefer the chosen name, then explicit themes, then the product brief."""
    for field, limit in ((name, 120), (themes, 200), (description, 500)):
        value = bounded_text(field, limit, empty=True)
        words = set(re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", value).lower()))
        for hints, ideas in FAMILIES:
            if words.intersection(hints.split()):
                return ideas
    return DEFAULT
