"""Bodygraph rendering: chart dict -> SVG (and PNG via resvg).

Layout follows the usual bodygraph convention: activation columns on the sides
(Design left in red, Personality right in black), variable arrows beside the
Head, the nine centers with gate numbers, channels drawn as lanes whose halves
take the color of their own gate, and a fact panel on the right.
All coordinates are in "layout units"; the SVG is emitted at SCALE x that.
"""

from __future__ import annotations

import math
from html import escape

from .data import CHANNELS, PLANET_SYMBOLS
from .i18n import tr

VW, VH = 1160, 540          # layout size
SCALE = 2                   # SVG pixels per layout unit
PNG_ZOOM = 1.5              # resvg zoom on top of SCALE -> PNG is 3x layout

RED = "#d7261e"
BLACK = "#151515"
PURPLE = "#4b1c7d"
LANE_EDGE = "#9b9b9b"
LANE_FILL = "#ffffff"
GLYPH = "#c0902a"
PAGE_BG = "#e1f2e1"
PANEL_BG = "#f6f8f2"

TAN = "#c9a979"
DEFINED_FILL = {
    "Head": "#f2df4a", "Ajna": "#8ccf6c", "Throat": TAN, "G": "#e4ed4e",
    "Heart": "#e46e5c", "Spleen": TAN, "SolarPlexus": TAN,
    "Sacral": "#e05844", "Root": TAN,
}
OPEN_FILL = "#ffffff"

CENTER_SHAPES: dict[str, list[tuple[float, float]]] = {
    "Head": [(375, 14), (408, 80), (342, 80)],
    "Ajna": [(342, 94), (408, 94), (375, 156)],
    "Throat": [(346, 180), (404, 180), (404, 236), (346, 236)],
    "G": [(375, 248), (414, 287), (375, 326), (336, 287)],
    "Heart": [(440, 299), (463, 338), (396, 338)],
    "Spleen": [(224, 356), (290, 396), (224, 436)],
    "SolarPlexus": [(526, 356), (526, 436), (460, 396)],
    "Sacral": [(348, 391), (402, 391), (402, 445), (348, 445)],
    "Root": [(348, 463), (402, 463), (402, 519), (348, 519)],
}

GATE_POS: dict[int, tuple[float, float]] = {
    # Head
    64: (361, 72), 61: (375, 72), 63: (389, 72),
    # Ajna
    47: (360, 103), 24: (375, 103), 4: (390, 103),
    17: (367, 126), 11: (383, 126), 43: (375, 141),
    # Throat
    62: (361, 189), 23: (375, 189), 56: (389, 189),
    16: (355, 202), 35: (395, 202),
    20: (355, 216), 12: (395, 216),
    31: (357, 229), 8: (369, 229), 33: (381, 229), 45: (394, 229),
    # G
    1: (375, 261), 7: (366, 273), 13: (384, 273),
    10: (350, 287), 25: (400, 287),
    15: (366, 301), 46: (384, 301), 2: (375, 314),
    # Heart
    21: (437, 314), 51: (425, 324), 26: (412, 332), 40: (446, 330),
    # Spleen
    48: (232, 369), 57: (245, 377), 44: (259, 386), 50: (275, 396),
    32: (259, 406), 28: (245, 415), 18: (232, 423),
    # Solar Plexus
    36: (518, 369), 22: (505, 377), 37: (491, 386), 6: (475, 396),
    49: (491, 406), 55: (505, 415), 30: (518, 423),
    # Sacral
    5: (361, 400), 14: (375, 400), 29: (389, 400),
    34: (357, 412), 59: (393, 425),
    27: (357, 427), 42: (361, 438), 3: (375, 438), 9: (389, 438),
    # Root
    53: (361, 472), 60: (375, 472), 52: (389, 472),
    54: (357, 484), 19: (393, 484),
    38: (357, 497), 39: (393, 497),
    58: (357, 510), 41: (393, 510),
}

# Integration channels share lanes, as in the usual bodygraph: one trunk runs
# from gate 20 to gate 57; gate 10 joins it with a horizontal branch at
# JUNCTION_Y and gate 34 joins it just above the Spleen at SACRAL_JOIN_Y.
# Each gate colors its own stretch of the trunk.
TRUNK = (20, 57)
JUNCTION_Y = 287.0
SACRAL_JOIN_Y = 357.0
SHARED = {(10, 20), (10, 34), (10, 57), (20, 34), (20, 57), (34, 57)}

# Panels and arrows.
DESIGN_PANEL = (60, 168)
PERSONALITY_PANEL = (582, 690)
PANEL_TOP, PANEL_BOTTOM = 16, 458
ARROWS = {
    "determination": ("design", 234, 64, RED),
    "environment": ("design", 234, 122, RED),
    "motivation": ("personality", 516, 64, "#6c6c6c"),
    "perspective": ("personality", 516, 122, "#6c6c6c"),
}
RENDER_ORDER = ["Sun", "Earth", "Moon", "NorthNode", "SouthNode", "Mercury", "Venus",
                "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
INFO_X = 730


def _pts(points) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def _split(pts: list[tuple[float, float]]):
    """Split a polyline at half of its length into two polylines."""
    lens = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    half = sum(lens) / 2
    acc = 0.0
    for i, seg in enumerate(lens):
        if acc + seg >= half:
            t = (half - acc) / seg if seg else 0
            m = (pts[i][0] + t * (pts[i + 1][0] - pts[i][0]), pts[i][1] + t * (pts[i + 1][1] - pts[i][1]))
            return pts[: i + 1] + [m], [m] + pts[i + 1:]
        acc += seg
    return pts, pts[-1:]


def _kind(sources: set[str]) -> str | None:
    if "personality" in sources and "design" in sources:
        return "both"
    if "personality" in sources:
        return "personality"
    if "design" in sources:
        return "design"
    return None


def _color_line(pts, kind: str | None) -> str:
    if kind is None:
        return ""
    base = f'points="{_pts(pts)}" fill="none" stroke-linejoin="round" stroke-width="5"'
    if kind == "both":
        return (f'<polyline {base} stroke="{RED}"/>'
                f'<polyline {base} stroke="{BLACK}" stroke-dasharray="2.6 2.6"/>')
    return f'<polyline {base} stroke="{RED if kind == "design" else BLACK}"/>'


def _wrap(text: str, width: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    if cur:
        lines.append(cur)
    return lines


def render_svg(chart: dict) -> str:
    lang = chart.get("lang", "en")

    def L(section, key, en=None):
        return tr(lang, section, key, en or key) if lang != "en" else (en or key)

    def F(key):  # localized chart field
        return chart.get(f"{key}_{lang}") or chart.get(key)

    sources: dict[int, set[str]] = {g["gate"]: set(g["activated_by"]) for g in chart["gates"]}
    defined = {c["id"] for c in chart["centers"] if c["defined"]}

    o: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{VW * SCALE}" height="{VH * SCALE}" '
        f'viewBox="0 0 {VW} {VH}" font-family="Helvetica, Arial, sans-serif">',
        "<defs>"
        '<filter id="sh" x="-20%" y="-20%" width="150%" height="150%">'
        '<feDropShadow dx="1.6" dy="2" stdDeviation="1.8" flood-color="#000" flood-opacity="0.32"/></filter>'
        '<linearGradient id="tri" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#d0d0d0"/><stop offset="1" stop-color="#a9a9a9"/></linearGradient>'
        '<linearGradient id="hdr" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#f3f7fc"/><stop offset="1" stop-color="#d5e1f0"/></linearGradient>'
        '<linearGradient id="btn" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#dcdfe8"/></linearGradient>'
        "</defs>",
        f'<rect width="{VW}" height="{VH}" fill="{PAGE_BG}"/>',
        f'<rect x="{INFO_X - 10}" width="{VW - INFO_X + 10}" height="{VH}" fill="{PANEL_BG}"/>',
    ]

    # Backdrop: a grey triangle and a plain head-and-shoulders silhouette.
    o.append(f'<polygon points="375,34 108,528 642,528" fill="url(#tri)"/>')
    o.append('<clipPath id="tc"><polygon points="375,34 108,528 642,528"/></clipPath>')
    o.append(
        '<g clip-path="url(#tc)" fill="#dadada" stroke="#b0b0b0" stroke-width="0.8">'
        '<path d="M350,186 C334,206 290,206 262,222 C236,238 228,258 226,290 L222,540 L528,540 L524,290 '
        'C522,258 514,238 488,222 C460,206 416,206 400,186 Z"/>'
        '<ellipse cx="375" cy="114" rx="50" ry="63"/>'
        '<rect x="351" y="160" width="48" height="40" stroke="none"/>'
        '</g>'
    )

    # Channel lanes: geometry first, then outline, white lane and colored halves.
    lanes: list[tuple[list, str | None]] = []
    for a, b, *_ in CHANNELS:
        if (min(a, b), max(a, b)) in SHARED:
            continue
        half_a, half_b = _split([GATE_POS[a], GATE_POS[b]])
        lanes.append((half_a, _kind(sources.get(a, set()))))
        lanes.append((half_b, _kind(sources.get(b, set()))))
    (x20, y20), (x57, y57) = GATE_POS[TRUNK[0]], GATE_POS[TRUNK[1]]
    def on_trunk(y):
        return (x20 + (x57 - x20) * (y - y20) / (y57 - y20), y)

    junction = on_trunk(JUNCTION_Y)
    lanes.append(([GATE_POS[20], junction], _kind(sources.get(20, set()))))
    lanes.append(([junction, GATE_POS[57]], _kind(sources.get(57, set()))))
    lanes.append(([GATE_POS[10], junction], _kind(sources.get(10, set()))))
    lanes.append(([GATE_POS[34], on_trunk(SACRAL_JOIN_Y)], _kind(sources.get(34, set()))))

    o.append("<g>")
    for pts, _ in lanes:
        o.append(f'<polyline points="{_pts(pts)}" fill="none" stroke="{LANE_EDGE}" stroke-width="8" '
                 'stroke-linejoin="round" stroke-linecap="round"/>')
    for pts, _ in lanes:
        o.append(f'<polyline points="{_pts(pts)}" fill="none" stroke="{LANE_FILL}" stroke-width="6.4" '
                 'stroke-linejoin="round" stroke-linecap="round"/>')
    for pts, kind in lanes:
        o.append(_color_line(pts, kind))
    o.append("</g>")

    # Centers.
    for cid, pts in CENTER_SHAPES.items():
        fill = DEFINED_FILL[cid] if cid in defined else OPEN_FILL
        o.append(f'<polygon points="{_pts(pts)}" fill="{fill}" stroke="#9d9d9d" stroke-width="0.6" '
                 'stroke-linejoin="round" filter="url(#sh)"/>')

    # Gate numbers: active gates on a purple oval.
    for g, (x, y) in GATE_POS.items():
        if g in sources:
            o.append(f'<ellipse cx="{x}" cy="{y}" rx="7.4" ry="6.3" fill="{PURPLE}"/>'
                     f'<text x="{x}" y="{y + 3.4:.1f}" font-size="9.4" font-weight="bold" fill="#fff" '
                     f'text-anchor="middle">{g}</text>')
        else:
            o.append(f'<text x="{x}" y="{y + 3.4:.1f}" font-size="9.4" font-weight="bold" fill="#1d1d1d" '
                     f'text-anchor="middle">{g}</text>')

    # Activation panels.
    def panel(side: str, x0: float, x1: float, color: str, title: str):
        o.append(f'<rect x="{x0}" y="{PANEL_TOP}" width="{x1 - x0}" height="{PANEL_BOTTOM - PANEL_TOP}" rx="6" '
                 'fill="#ffffff" stroke="#a9bdd6" stroke-width="0.8" filter="url(#sh)"/>')
        o.append(f'<path d="M{x0},{PANEL_TOP + 20} V{PANEL_TOP + 6} Q{x0},{PANEL_TOP} {x0 + 6},{PANEL_TOP} '
                 f'H{x1 - 6} Q{x1},{PANEL_TOP} {x1},{PANEL_TOP + 6} V{PANEL_TOP + 20} Z" fill="url(#hdr)" '
                 'stroke="#a9bdd6" stroke-width="0.8"/>')
        o.append(f'<text x="{(x0 + x1) / 2}" y="{PANEL_TOP + 14}" font-size="10.5" font-weight="bold" '
                 f'fill="{color}" text-anchor="middle">{escape(title)}</text>')
        by_planet = {a["planet"]: a for a in chart["activations"][side]}
        for i, planet in enumerate(RENDER_ORDER):
            a = by_planet.get(planet)
            if not a:
                continue
            y = PANEL_TOP + 44 + i * 31.5
            fix = a.get("fixing") or {}
            mark = ("▲" if fix.get("exalted") else "") + ("▼" if fix.get("detriment") else "")
            glyph = (f'<text x="{{gx}}" y="{y + 6.5:.1f}" font-size="19" fill="{GLYPH}" stroke="#7d5a12" '
                     f'stroke-width="0.35" text-anchor="middle">{PLANET_SYMBOLS[planet]}</text>')
            num = f'{a["gate"]}.{a["line"]}'
            if side == "design":
                o.append(glyph.format(gx=x0 + 20))
                o.append(f'<text x="{x1 - 24}" y="{y + 5}" font-size="13.5" font-weight="bold" fill="{color}" '
                         f'text-anchor="end">{num}</text>')
                if mark:
                    o.append(f'<text x="{x1 - 21}" y="{y + 4.5}" font-size="11" fill="{color}">{mark}</text>')
            else:
                o.append(glyph.format(gx=x1 - 20))
                o.append(f'<text x="{x1 - 40}" y="{y + 5}" font-size="13.5" font-weight="bold" fill="{color}" '
                         f'text-anchor="end">{num}</text>')
                if mark:
                    o.append(f'<text x="{x1 - 70}" y="{y + 4.5}" font-size="11" fill="{color}" text-anchor="end">{mark}</text>')
            o.append(f'<line x1="{x0 + 6}" y1="{y + 15.5:.1f}" x2="{x1 - 6}" y2="{y + 15.5:.1f}" '
                     'stroke="#eef1f5" stroke-width="0.7"/>' if i < len(RENDER_ORDER) - 1 else "")

    panel("design", *DESIGN_PANEL, RED, L("ui", "Design"))
    panel("personality", *PERSONALITY_PANEL, BLACK, L("ui", "Personality"))

    # Variable arrows: small buttons beside the Head.
    var = chart.get("variables", {})
    for key, (_side, cx, cy, color) in ARROWS.items():
        v = var.get(key)
        if not v:
            continue
        o.append(f'<rect x="{cx - 12}" y="{cy - 13}" width="24" height="26" rx="2.5" fill="url(#btn)" '
                 'stroke="#9aa3b8" stroke-width="0.9" filter="url(#sh)"/>')
        d = -1 if v["arrow"] == "Left" else 1
        tip, back = cx + 8 * d, cx - 8 * d
        o.append(f'<polygon points="{back},{cy - 3.5} {cx},{cy - 3.5} {cx},{cy - 8} {tip},{cy} '
                 f'{cx},{cy + 8} {cx},{cy + 3.5} {back},{cy + 3.5}" fill="{color}" stroke="#00000033" '
                 'stroke-width="0.5"/>')
        ctb = (f'C{v["color"]} T{v["tone"]} B{v["base"]}' if lang == "en"
               else f'Ц{v["color"]} Т{v["tone"]} Б{v["base"]}')
        o.append(f'<text x="{cx}" y="{cy + 24}" font-size="7" fill="#666" text-anchor="middle">{ctb}</text>')

    # Fact panel.
    inp = chart["input"]
    title = inp.get("name") or L("ui", "chart", "Chart")
    sub = " · ".join(s for s in (inp.get("birth_local"), inp.get("place")) if s)
    x = INFO_X + 14
    o.append(f'<text x="{x}" y="46" font-size="20" font-weight="bold" fill="#333">{escape(title)}</text>')
    if sub:
        o.append(f'<text x="{x}" y="66" font-size="11" fill="#7a7a7a">{escape(sub)}</text>')

    cross = chart["incarnation_cross"]
    cross_name = cross.get(f"name_full_{lang}") or cross.get("name_full") or cross["angle"]
    profile = chart["profile"].replace("/", " / ")
    if chart.get(f"profile_name_{lang}") or chart.get("profile_name"):
        profile += f' ({chart.get(f"profile_name_{lang}") or chart.get("profile_name")})'
    rows = [
        (L("ui", "type", "Type"), F("type")),
        (L("ui", "profile", "Profile"), profile),
        (L("ui", "definition", "Definition"), F("definition")),
        (L("ui", "authority", "Authority"), F("authority")),
        (L("ui", "strategy", "Strategy"), F("strategy")),
        (L("ui", "not_self", "Not-self theme"), F("not_self_theme")),
        (L("ui", "cross", "Incarnation cross"), f'{cross_name} ({cross["notation"]})'),
        (L("ui", "variables", "Variables"), var.get("notation", "")),
    ]
    y = 104
    for label, value in rows:
        lines = _wrap(f"{label}: {value}", 44)
        for j, line in enumerate(lines):
            if j == 0 and line.startswith(f"{label}:"):
                rest = line[len(label) + 1:]
                o.append(f'<text x="{x}" y="{y}" font-size="14.5"><tspan fill="#8a8a8a">{escape(label)}:</tspan>'
                         f'<tspan fill="#5f9a52">{escape(rest)}</tspan></text>')
            else:
                o.append(f'<text x="{x}" y="{y}" font-size="14.5" fill="#5f9a52">{escape(line)}</text>')
            y += 20
        y += 12

    # Variable details under the facts.
    for key in ("determination", "environment", "motivation", "perspective"):
        v = var.get(key)
        if not v:
            continue
        label = v.get(f"label_{lang}") or v["label"]
        name = v.get(f"color_name_{lang}") or v["color_name"]
        arrow = v.get(f"arrow_{lang}") or v["arrow"]
        line = (f'{label}: {arrow}, {L("ui", "color", "color")} {v["color"]} ({name}), '
                f'{L("ui", "tone", "tone")} {v["tone"]}, {L("ui", "base", "base")} {v["base"]}')
        for part in _wrap(line, 66):
            o.append(f'<text x="{x}" y="{y}" font-size="11" fill="#6f6f6f">{escape(part)}</text>')
            y += 15
        y += 3

    o.append("</svg>")
    return "\n".join(o)


def render_png(chart: dict, scale: float = PNG_ZOOM) -> bytes:
    import resvg_py

    return bytes(resvg_py.svg_to_bytes(svg_string=render_svg(chart), zoom=scale))
