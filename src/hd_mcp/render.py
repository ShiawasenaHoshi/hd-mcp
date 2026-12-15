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
PURPLE = "#5a2c84"
LANE_EDGE = "#7d7d7d"
LANE_FILL = "#ffffff"
GLYPH = "#c0902a"
PAGE_BG = "#e1f2e1"
PANEL_BG = "#f6f8f2"

TAN = "url(#tan)"
DEFINED_FILL = {
    "Head": "url(#yellow)", "Ajna": "url(#green)", "Throat": TAN, "G": "url(#lime)",
    "Heart": "url(#heart)", "Spleen": TAN, "SolarPlexus": TAN,
    "Sacral": "url(#sacral)", "Root": TAN,
}

TRIANGLE = "375,16 116,528 634,528"
# A head in profile (facing left) with neck and shoulders; clipped to the triangle.
SILHOUETTE = (
    "M385,44 C413,44 433,62 435,92 C437,118 429,140 417,160 C411,172 411,186 415,198 "
    "C442,214 482,222 494,236 L700,560 L50,560 L256,236 C283,222 330,214 344,200 "
    "C344,186 342,174 340,166 C332,165 326,160 326,152 C326,147 322,144 324,140 "
    "C322,136 324,132 322,128 C318,125 312,122 316,117 C320,112 322,106 322,100 "
    "C322,92 324,83 330,72 C340,54 360,44 385,44 Z"
)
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

# The short channels of the central column run as straight vertical lanes,
# three abreast, between neighbouring centers (x per channel).
VERTICAL_X = {
    (47, 64): 361, (24, 61): 375, (4, 63): 389,          # Head - Ajna
    (17, 62): 363, (23, 43): 374, (11, 56): 386,         # Ajna - Throat
    (7, 31): 363, (1, 8): 374, (13, 33): 386,            # Throat - G
    (5, 15): 363, (2, 14): 374, (29, 46): 386,           # G - Sacral
    (42, 53): 363, (3, 60): 374, (9, 52): 386,           # Sacral - Root
}

# Drawing order of lanes where they cross (lower first): the integration trunk,
# 16-48 and 26-44, everything else, and the three G-Sacral lanes on top, so
# 26-44 passes behind them. Colored halves are painted last, over every lane.
LANE_ORDER = {(16, 48): 1, (26, 44): 1, (5, 15): 3, (2, 14): 3, (29, 46): 3}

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


def _marks(fix: dict, x: float, y: float, color: str) -> str:
    """Exaltation / detriment triangles centered at x, on the text row at y."""
    out, dx = [], 0.0
    for key, up in (("exalted", True), ("detriment", False)):
        if not fix.get(key):
            continue
        cx = x + dx
        pts = ((cx - 4.6, y + 4), (cx + 4.6, y + 4), (cx, y - 4)) if up else \
              ((cx - 4.6, y - 4), (cx + 4.6, y - 4), (cx, y + 4))
        out.append(f'<polygon points="{_pts(pts)}" fill="{color}"/>')
        dx += 11
    return "".join(out)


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
        '<filter id="lsh" x="-10%" y="-10%" width="125%" height="125%">'
        '<feDropShadow dx="2.2" dy="2.4" stdDeviation="1.5" flood-color="#000" flood-opacity="0.55"/></filter>'
        '<linearGradient id="tri" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#d0d0d0"/><stop offset="1" stop-color="#a9a9a9"/></linearGradient>'
        '<linearGradient id="hdr" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#eef8fd"/><stop offset="1" stop-color="#c4e6f7"/></linearGradient>'
        '<linearGradient id="tan" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#a98656"/><stop offset="1" stop-color="#d9c492"/></linearGradient>'
        '<linearGradient id="lime" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#e2f550"/><stop offset="1" stop-color="#f3ff8c"/></linearGradient>'
        '<linearGradient id="yellow" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#f0d63c"/><stop offset="1" stop-color="#fbec86"/></linearGradient>'
        '<linearGradient id="green" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#6fbf55"/><stop offset="1" stop-color="#aee08e"/></linearGradient>'
        '<linearGradient id="heart" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#d9513e"/><stop offset="1" stop-color="#f2a08e"/></linearGradient>'
        '<linearGradient id="sacral" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#d23f2e"/><stop offset="1" stop-color="#ee8a72"/></linearGradient>'
        '<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#f7d27a"/><stop offset="1" stop-color="#c98a2c"/></linearGradient>'
        '<linearGradient id="body" x1="0" y1="0" x2="0.35" y2="1">'
        '<stop offset="0" stop-color="#c6c9c8"/><stop offset="0.38" stop-color="#b9b9b9"/>'
        '<stop offset="1" stop-color="#939393"/></linearGradient>'
        '<linearGradient id="redarrow" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#f8a3a0"/><stop offset="1" stop-color="#e2423c"/></linearGradient>'
        '<linearGradient id="greyarrow" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#a5a5a5"/><stop offset="1" stop-color="#5e5e5e"/></linearGradient>'
        '<linearGradient id="btn" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#dcdfe8"/></linearGradient>'
        "</defs>",
        f'<rect width="{VW}" height="{VH}" fill="{PAGE_BG}"/>',
        f'<rect x="{INFO_X - 10}" width="{VW - INFO_X + 10}" height="{VH}" fill="{PANEL_BG}"/>',
    ]

    # Backdrop: a grey triangle and a head-and-shoulders silhouette.
    o.append(f'<polygon points="{TRIANGLE}" fill="#e2e2e2"/>')
    # The body is cut by the triangle; the head and neck rise above it.
    o.append(f'<clipPath id="tc"><polygon points="{TRIANGLE}"/><rect x="300" y="0" width="160" height="228"/></clipPath>')
    o.append(f'<path d="{SILHOUETTE}" clip-path="url(#tc)" fill="url(#body)" stroke="#8c8c8c" '
             'stroke-width="0.8"/>')

    # Channel lanes: geometry first, then outline, white lane and colored halves.
    # Each lane group is drawn whole (shadow, edge, white lane, colored halves)
    # in LANE_ORDER, so where lanes cross one passes over the other instead of
    # merging. The integration trunk is one group so its branches do merge.
    groups: list[tuple[int, list[tuple[list, str | None]]]] = []
    for a, b, *_ in CHANNELS:
        key = (min(a, b), max(a, b))
        if key in SHARED:
            continue
        ends = [GATE_POS[a], GATE_POS[b]]
        if key in VERTICAL_X:
            x = VERTICAL_X[key]
            ends = [(x, GATE_POS[a][1]), (x, GATE_POS[b][1])]
        half_a, half_b = _split(ends)
        groups.append((LANE_ORDER.get(key, 2), [(half_a, _kind(sources.get(a, set()))),
                                                (half_b, _kind(sources.get(b, set())))]))
    (x20, y20), (x57, y57) = GATE_POS[TRUNK[0]], GATE_POS[TRUNK[1]]

    def on_trunk(y):
        return (x20 + (x57 - x20) * (y - y20) / (y57 - y20), y)

    junction = on_trunk(JUNCTION_Y)
    groups.append((0, [
        ([GATE_POS[20], junction], _kind(sources.get(20, set()))),
        ([junction, GATE_POS[57]], _kind(sources.get(57, set()))),
        ([GATE_POS[10], junction], _kind(sources.get(10, set()))),
        ([GATE_POS[34], on_trunk(SACRAL_JOIN_Y)], _kind(sources.get(34, set()))),
    ]))

    ordered = sorted(groups, key=lambda g: g[0])
    for _, lanes in ordered:
        # resvg drops the source stroke inside a drop-shadow group, so the
        # shadow and the gray edge are drawn separately.
        edges = [f'<polyline points="{_pts(pts)}" fill="none" stroke="{LANE_EDGE}" stroke-width="8.6" '
                 'stroke-linejoin="round" stroke-linecap="round"/>' for pts, _k in lanes]
        o.append('<g filter="url(#lsh)">' + "".join(edges) + "</g>")
        o.extend(edges)
        for pts, _k in lanes:
            o.append(f'<polyline points="{_pts(pts)}" fill="none" stroke="{LANE_FILL}" stroke-width="6.4" '
                     'stroke-linejoin="round" stroke-linecap="round"/>')
    for _, lanes in ordered:
        for pts, kind in lanes:
            o.append(_color_line(pts, kind))

    # Centers.
    for cid, pts in CENTER_SHAPES.items():
        fill = DEFINED_FILL[cid] if cid in defined else OPEN_FILL
        o.append(f'<polygon points="{_pts(pts)}" fill="{fill}" stroke="#9d9d9d" stroke-width="0.6" '
                 'stroke-linejoin="round" filter="url(#sh)"/>')

    # Gate numbers: active gates on a purple oval.
    for g, (x, y) in GATE_POS.items():
        if g in sources:
            o.append(f'<ellipse cx="{x}" cy="{y}" rx="7.4" ry="6.3" fill="{PURPLE}"/>'
                     f'<text x="{x}" y="{y + 3.4:.1f}" font-family="Verdana, Helvetica, sans-serif" font-size="8.8" font-weight="bold" fill="#fff" '
                     f'text-anchor="middle">{g}</text>')
        else:
            o.append(f'<text x="{x}" y="{y + 3.4:.1f}" font-family="Verdana, Helvetica, sans-serif" font-size="8.8" font-weight="bold" fill="#1d1d1d" '
                     f'text-anchor="middle">{g}</text>')

    # Activation panels.
    def panel(side: str, x0: float, x1: float, color: str, title: str):
        o.append(f'<rect x="{x0}" y="{PANEL_TOP}" width="{x1 - x0}" height="{PANEL_BOTTOM - PANEL_TOP}" rx="6" '
                 'fill="#ffffff" stroke="#a9bdd6" stroke-width="0.8" filter="url(#sh)"/>')
        o.append(f'<path d="M{x0},{PANEL_TOP + 20} V{PANEL_TOP + 6} Q{x0},{PANEL_TOP} {x0 + 6},{PANEL_TOP} '
                 f'H{x1 - 6} Q{x1},{PANEL_TOP} {x1},{PANEL_TOP + 6} V{PANEL_TOP + 20} Z" fill="url(#hdr)" '
                 'stroke="#a9bdd6" stroke-width="0.8"/>')
        o.append(f'<text x="{(x0 + x1) / 2}" y="{PANEL_TOP + 14.5}" font-family="Verdana, Helvetica, sans-serif" font-size="11" font-weight="bold" '
                 f'fill="{color}" text-anchor="middle">{escape(title)}</text>')
        by_planet = {a["planet"]: a for a in chart["activations"][side]}
        num_font = 'font-family="Verdana, Helvetica, Arial, sans-serif" font-size="14.5" font-weight="bold"'
        for i, planet in enumerate(RENDER_ORDER):
            a = by_planet.get(planet)
            if not a:
                continue
            y = PANEL_TOP + 40 + i * 31.6
            fix = a.get("fixing") or {}
            glyph = (f'<text x="{{gx}}" y="{y + 9:.1f}" font-size="28" font-weight="bold" fill="url(#gold)" '
                     f'stroke="#9a6a1c" stroke-width="1.5" paint-order="stroke" stroke-linejoin="round" '
                     f'text-anchor="middle">{PLANET_SYMBOLS[planet]}</text>')
            num = f'{a["gate"]}.{a["line"]}'
            if side == "design":
                o.append(glyph.format(gx=x0 + 17))
                o.append(f'<text x="{x1 - 34}" y="{y + 5.5}" {num_font} fill="{color}" text-anchor="end">{num}</text>')
                o.append(_marks(fix, x1 - 24, y, color))
            else:
                o.append(glyph.format(gx=x1 - 17))
                o.append(f'<text x="{x1 - 37}" y="{y + 5.5}" {num_font} fill="{color}" text-anchor="end">{num}</text>')
                o.append(_marks(fix, x0 + 13, y, color))

    panel("design", *DESIGN_PANEL, RED, L("ui", "Design"))
    panel("personality", *PERSONALITY_PANEL, BLACK, L("ui", "Personality"))

    # Variable arrows: small buttons beside the Head.
    var = chart.get("variables", {})
    for key, (_side, cx, cy, color) in ARROWS.items():
        v = var.get(key)
        if not v:
            continue
        o.append(f'<rect x="{cx - 12}" y="{cy - 13}" width="24" height="26" rx="2.5" fill="url(#btn)" '
                 'stroke="#8fa8cf" stroke-width="0.9" filter="url(#sh)"/>')
        d = -1 if v["arrow"] == "Left" else 1
        tip, back = cx + 8 * d, cx - 8 * d
        fill = "url(#redarrow)" if color == RED else "url(#greyarrow)"
        edge = "#a3221c" if color == RED else "#3d3d3d"
        o.append(f'<polygon points="{back},{cy - 3.5} {cx},{cy - 3.5} {cx},{cy - 8} {tip},{cy} '
                 f'{cx},{cy + 8} {cx},{cy + 3.5} {back},{cy + 3.5}" fill="{fill}" stroke="{edge}" '
                 'stroke-width="0.6" stroke-linejoin="round"/>')
        ctb = (f'C{v["color"]} T{v["tone"]} B{v["base"]}' if lang == "en"
               else f'Ц{v["color"]} Т{v["tone"]} Б{v["base"]}')
        o.append(f'<text x="{cx}" y="{cy + 24}" font-size="8" fill="#555" text-anchor="middle">{ctb}</text>')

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
