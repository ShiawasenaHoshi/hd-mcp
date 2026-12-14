"""Static Human Design reference data: mandala wheel, centers, gates, channels.

Mechanics only. No interpretations: those come from the user's knowledge base.
"""

from __future__ import annotations

# Gate order along the ecliptic, starting at 302 deg tropical longitude (2 deg Aquarius).
WHEEL: list[int] = [
    41, 19, 13, 49, 30, 55, 37, 63, 22, 36, 25, 17, 21, 51, 42, 3,
    27, 24, 2, 23, 8, 20, 16, 35, 45, 12, 15, 52, 39, 53, 62, 56,
    31, 33, 7, 4, 29, 59, 40, 64, 47, 6, 46, 18, 48, 57, 32, 50,
    28, 44, 1, 43, 14, 34, 9, 5, 26, 11, 10, 58, 38, 54, 61, 60,
]
WHEEL_START = 302.0
GATE_WIDTH = 360.0 / 64  # 5.625
LINE_WIDTH = GATE_WIDTH / 6  # 0.9375

CENTER_ORDER = ["Head", "Ajna", "Throat", "G", "Heart", "Spleen", "SolarPlexus", "Sacral", "Root"]

CENTER_GATES: dict[str, list[int]] = {
    "Head": [64, 61, 63],
    "Ajna": [47, 24, 4, 17, 43, 11],
    "Throat": [62, 23, 56, 35, 12, 45, 33, 8, 31, 20, 16],
    "G": [1, 13, 25, 46, 2, 15, 10, 7],
    "Heart": [21, 40, 26, 51],
    "Sacral": [5, 14, 29, 59, 9, 3, 42, 27, 34],
    "SolarPlexus": [6, 37, 22, 36, 30, 55, 49],
    "Spleen": [48, 57, 44, 50, 32, 28, 18],
    "Root": [53, 60, 52, 19, 39, 41, 58, 38, 54],
}
GATE_CENTER: dict[int, str] = {g: c for c, gates in CENTER_GATES.items() for g in gates}

MOTORS = {"Sacral", "Heart", "SolarPlexus", "Root"}
AWARENESS = {"Ajna", "Spleen", "SolarPlexus"}
PRESSURE = {"Head", "Root"}

CENTER_NAMES = {
    "Head": "Head", "Ajna": "Ajna", "Throat": "Throat", "G": "G (Identity)", "Heart": "Heart (Ego)",
    "Spleen": "Spleen", "SolarPlexus": "Solar Plexus", "Sacral": "Sacral", "Root": "Root",
}

# (gate_a, gate_b, name, circuit group, sub-circuit)
CHANNELS: list[tuple[int, int, str, str, str]] = [
    (1, 8, "Inspiration", "Individual", "Knowing"),
    (2, 14, "The Beat", "Individual", "Knowing"),
    (3, 60, "Mutation", "Individual", "Knowing"),
    (4, 63, "Logic", "Collective", "Logic"),
    (5, 15, "Rhythm", "Collective", "Logic"),
    (6, 59, "Mating", "Tribal", "Defense"),
    (7, 31, "The Alpha", "Collective", "Logic"),
    (9, 52, "Concentration", "Collective", "Logic"),
    (10, 20, "Awakening", "Integration", "Integration"),
    (10, 34, "Exploration", "Individual", "Centering"),
    (10, 57, "Perfected Form", "Integration", "Integration"),
    (11, 56, "Curiosity", "Collective", "Abstract"),
    (12, 22, "Openness", "Individual", "Knowing"),
    (13, 33, "The Prodigal", "Collective", "Abstract"),
    (16, 48, "The Wavelength", "Collective", "Logic"),
    (17, 62, "Acceptance", "Collective", "Logic"),
    (18, 58, "Judgment", "Collective", "Logic"),
    (19, 49, "Synthesis", "Tribal", "Ego"),
    (20, 34, "Charisma", "Integration", "Integration"),
    (20, 57, "The Brainwave", "Individual", "Knowing"),
    (21, 45, "Money", "Tribal", "Ego"),
    (23, 43, "Structuring", "Individual", "Knowing"),
    (24, 61, "Awareness", "Individual", "Knowing"),
    (25, 51, "Initiation", "Individual", "Centering"),
    (26, 44, "Surrender", "Tribal", "Ego"),
    (27, 50, "Preservation", "Tribal", "Defense"),
    (28, 38, "Struggle", "Individual", "Knowing"),
    (29, 46, "Discovery", "Collective", "Abstract"),
    (30, 41, "Recognition", "Collective", "Abstract"),
    (32, 54, "Transformation", "Tribal", "Ego"),
    (34, 57, "Power", "Integration", "Integration"),
    (35, 36, "Transitoriness", "Collective", "Abstract"),
    (37, 40, "Community", "Tribal", "Ego"),
    (39, 55, "Emoting", "Individual", "Knowing"),
    (42, 53, "Maturation", "Collective", "Abstract"),
    (47, 64, "Abstraction", "Collective", "Abstract"),
]
CHANNEL_BY_KEY = {frozenset((a, b)): (a, b, n, c, s) for a, b, n, c, s in CHANNELS}

GATE_NAMES: dict[int, str] = {
    1: "Self-Expression", 2: "The Direction of the Self", 3: "Ordering", 4: "Formulization",
    5: "Fixed Rhythms", 6: "Friction", 7: "The Role of the Self", 8: "Contribution",
    9: "Focus", 10: "Behavior of the Self", 11: "Ideas", 12: "Caution",
    13: "The Listener", 14: "Power Skills", 15: "Extremes", 16: "Skills",
    17: "Opinions", 18: "Correction", 19: "Wanting", 20: "The Now",
    21: "The Hunter/Huntress", 22: "Openness", 23: "Assimilation", 24: "Rationalization",
    25: "The Spirit of the Self", 26: "The Egoist", 27: "Caring", 28: "The Game Player",
    29: "Perseverance", 30: "Recognition of Feelings", 31: "Leading", 32: "Continuity",
    33: "Privacy", 34: "Power", 35: "Change", 36: "Crisis",
    37: "Friendship", 38: "The Fighter", 39: "The Provocateur", 40: "Aloneness",
    41: "Contraction", 42: "Growth", 43: "Insight", 44: "Alertness",
    45: "The Gatherer", 46: "The Determination of the Self", 47: "Realizing", 48: "Depth",
    49: "Principles", 50: "Values", 51: "Shock", 52: "Stillness",
    53: "Beginnings", 54: "Drive", 55: "Spirit", 56: "Stimulation",
    57: "Intuitive Clarity", 58: "Vitality", 59: "Sexuality", 60: "Acceptance",
    61: "Mystery", 62: "Detail", 63: "Doubt", 64: "Confusion",
}

PLANETS = [
    "Sun", "Earth", "NorthNode", "SouthNode", "Moon", "Mercury", "Venus",
    "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
]
PLANET_SYMBOLS = {
    "Sun": "☉", "Earth": "⊕", "NorthNode": "☊", "SouthNode": "☋", "Moon": "☽",
    "Mercury": "☿", "Venus": "♀", "Mars": "♂", "Jupiter": "♃", "Saturn": "♄",
    "Uranus": "♅", "Neptune": "♆", "Pluto": "♇",
}

TYPE_NAMES = {
    "Generator": {"strategy": "To Respond", "signature": "Satisfaction", "not_self": "Frustration"},
    "Manifesting Generator": {"strategy": "To Respond", "signature": "Satisfaction", "not_self": "Frustration"},
    "Projector": {"strategy": "Wait for the Invitation", "signature": "Success", "not_self": "Bitterness"},
    "Manifestor": {"strategy": "To Inform", "signature": "Peace", "not_self": "Anger"},
    "Reflector": {"strategy": "Wait a Lunar Cycle", "signature": "Surprise", "not_self": "Disappointment"},
}
DEFINITION_NAMES = {0: "None", 1: "Single", 2: "Split", 3: "Triple Split", 4: "Quadruple Split"}


# ── Incarnation crosses ─────────────────────────────────────────────

ANGLE_CODES = {"RAX": "Right Angle", "JUX": "Juxtaposition", "LAX": "Left Angle"}


def _load_crosses() -> dict[tuple[str, int], dict]:
    """(angle, Personality Sun gate) -> cross reference record."""
    from pathlib import Path

    out: dict[tuple[str, int], dict] = {}
    for line in (Path(__file__).parent / "ref" / "crosses.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        code, name, p, d = (x.strip() for x in line.split("|"))
        d = d.split()[0]
        ps, pe = map(int, p.split("/"))
        ds, de = map(int, d.split("/"))
        words = name.rsplit(" ", 1)
        variant = int(words[1]) if len(words) == 2 and words[1].isdigit() else None
        base = words[0] if variant else name
        angle = ANGLE_CODES[code]
        prefix = "Juxtaposition Cross of" if code == "JUX" else f"{angle} Cross of"
        out[(angle, ps)] = {
            "angle": angle,
            "theme": base,
            "name": f"{prefix} {base}",
            "variant": variant,
            "name_full": f"{prefix} {base}" + (f" {variant}" if variant else ""),
            "reference_gates": [ps, pe, ds, de],
        }
    return out


CROSSES = _load_crosses()


# ── Variables (arrows) ──────────────────────────────────────────────
# Color names and left/right sub-types. Sources: plum-bassoon-jhnw.squarespace.com
# (dietdetermination, new-blog/environments, motivations, perspectives, cognition), cross-checked
# with winsett.substack.com and splenic.substack.com. Mechanics only, no interpretation.

VARIABLE_DEFS = {
    # key: (side, position, planet, label)
    "determination": ("design", "top", "Sun", "Determination"),
    "environment": ("design", "bottom", "NorthNode", "Environment"),
    "motivation": ("personality", "top", "Sun", "Motivation"),
    "perspective": ("personality", "bottom", "NorthNode", "Perspective"),
}
VARIABLE_COLORS = {
    "determination": {1: ("Appetite", "Consecutive", "Alternating"), 2: ("Taste", "Open", "Closed"),
                      3: ("Thirst", "Hot", "Cold"), 4: ("Touch", "Calm", "Nervous"),
                      5: ("Sound", "High", "Low"), 6: ("Light", "Direct", "Indirect")},
    "environment": {1: ("Caves", "Selective", "Blending"), 2: ("Markets", "Internal", "External"),
                    3: ("Kitchens", "Wet", "Dry"), 4: ("Mountains", "Active", "Passive"),
                    5: ("Valleys", "Narrow", "Wide"), 6: ("Shores", "Natural", "Artificial")},
    "motivation": {1: ("Fear", "Communalist", "Separatist"), 2: ("Hope", "Theist", "Anti-Theist"),
                   3: ("Desire", "Leader", "Follower"), 4: ("Need", "Master", "Novice"),
                   5: ("Guilt", "Conditioner", "Conditioned"), 6: ("Innocence", "Observer", "Observed")},
    "perspective": {1: ("Survival", "Focused", "Peripheral"), 2: ("Possibility", "Focused", "Peripheral"),
                    3: ("Power", "Focused", "Peripheral"), 4: ("Want", "Focused", "Peripheral"),
                    5: ("Probability", "Focused", "Peripheral"), 6: ("Personal", "Focused", "Peripheral")},
}
# Tone of the Design Sun = Cognition (sense).
COGNITION = {1: "Smell", 2: "Taste", 3: "Outer Vision", 4: "Inner Vision", 5: "Feeling", 6: "Touch"}


# ── Line fixing (exaltation / detriment) ────────────────────────────

def _load_fixing() -> dict[tuple[int, int], tuple[frozenset[str], frozenset[str]]]:
    from pathlib import Path

    table = {}
    for line in (Path(__file__).parent / "ref" / "fixing.tsv").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        gate, ln, ex, de = (line.split("\t") + ["", ""])[:4]
        split = lambda s: frozenset(p.strip() for p in s.split(",") if p.strip())
        table[(int(gate), int(ln))] = (split(ex), split(de))
    return table


FIXING = _load_fixing()

# A gate's harmonic gates: itself and the gates it forms channels with.
HARMONIC_GATES: dict[int, set[int]] = {g: {g} for g in range(1, 65)}
for _a, _b, *_ in CHANNELS:
    HARMONIC_GATES[_a].add(_b)
    HARMONIC_GATES[_b].add(_a)
