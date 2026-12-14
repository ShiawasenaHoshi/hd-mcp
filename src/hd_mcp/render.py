"""Bodygraph rendering: chart dict -> SVG (and PNG via resvg)."""

from __future__ import annotations

from html import escape

from .data import CHANNELS, PLANET_SYMBOLS
from .i18n import tr

RED = "#c62828"
BLACK = "#1b1b1b"
LINE_EMPTY = "#e4e0da"
CENTER_STROKE = "#8d8680"
OPEN_FILL = "#ffffff"
DEFINED_FILL = {
    "Head": "#f7d046", "Ajna": "#7cb87a", "Throat": "#b08a5a", "G": "#f7d046",
    "Heart": "#d9534f", "Spleen": "#b08a5a", "SolarPlexus": "#b08a5a",
    "Sacral": "#d9534f", "Root": "#b08a5a",
}

# Bodygraph area is 520 x 880, offset horizontally by BX.
BX, BY = 190, 60
W, H = 900, 1020

# Center outlines (points in bodygraph coordinates).
CENTER_SHAPES: dict[str, list[tuple[float, float]]] = {
    "Head": [(260, 30), (320, 120), (200, 120)],
    "Ajna": [(200, 165), (320, 165), (260, 255)],
    "Throat": [(205, 300), (315, 300), (315, 400), (205, 400)],
    "G": [(260, 445), (330, 515), (260, 585), (190, 515)],
    "Heart": [(375, 545), (420, 610), (330, 610)],
    "Spleen": [(40, 615), (130, 680), (40, 745)],
    "SolarPlexus": [(480, 615), (480, 745), (390, 680)],
    "Sacral": [(205, 650), (315, 650), (315, 750), (205, 750)],
    "Root": [(205, 790), (315, 790), (315, 880), (205, 880)],
}

# Gate anchor points (bodygraph coordinates).
GATE_POS: dict[int, tuple[float, float]] = {
    # Head
    64: (225, 110), 61: (260, 110), 63: (295, 110),
    # Ajna
    47: (225, 175), 24: (260, 175), 4: (295, 175),
    17: (237, 205), 43: (260, 240), 11: (283, 205),
    # Throat
    62: (225, 310), 23: (260, 310), 56: (295, 310),
    16: (215, 330), 20: (215, 365),
    35: (305, 325), 12: (305, 350), 45: (305, 375),
    31: (225, 390), 8: (260, 390), 33: (295, 390),
    # G
    1: (260, 458), 7: (237, 480), 13: (283, 480),
    10: (203, 515), 25: (317, 515),
    15: (237, 550), 46: (283, 550), 2: (260, 572),
    # Heart
    21: (378, 572), 51: (349, 585), 26: (362, 602), 40: (400, 602),
    # Spleen
    48: (52, 632), 57: (77, 650), 44: (100, 667), 50: (120, 680),
    32: (100, 695), 28: (77, 711), 18: (52, 728),
    # Solar Plexus
    36: (468, 632), 22: (443, 650), 37: (420, 667), 6: (400, 680),
    49: (420, 695), 55: (443, 711), 30: (468, 728),
    # Sacral
    5: (225, 660), 14: (260, 660), 29: (295, 660),
    34: (215, 690), 27: (215, 725), 59: (305, 715),
    42: (225, 740), 3: (260, 740), 9: (295, 740),
    # Root
    53: (225, 800), 60: (260, 800), 52: (295, 800),
    54: (215, 820), 38: (215, 845), 58: (215, 868),
    19: (305, 820), 39: (305, 845), 41: (305, 868),
}


# Waypoints for channels that would otherwise cut through a center.
CHANNEL_ROUTES: dict[tuple[int, int], list[tuple[float, float]]] = {
    (20, 34): [(168, 515)],
    (26, 44): [(262, 628)],
}


def _split_polyline(pts: list[tuple[float, float]]):
    """Split a polyline at half of its length into two polylines."""
    import math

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


def _bx(p: tuple[float, float]) -> tuple[float, float]:
    return p[0] + BX, p[1] + BY


def _gate_color(sources: set[str]) -> str | None:
    if "personality" in sources and "design" in sources:
        return "both"
    if "personality" in sources:
        return BLACK
    if "design" in sources:
        return RED
    return None


def _segment(pts, sources: set[str], width: float = 7) -> str:
    coords = " ".join(f"{x:.1f},{y:.1f}" for x, y in map(_bx, pts))
    base = f'points="{coords}" fill="none" stroke-linejoin="round" stroke-linecap="butt"'
    kind = _gate_color(sources)
    if kind is None:
        return f'<polyline {base} stroke="{LINE_EMPTY}" stroke-width="{width}"/>'
    if kind == "both":
        return (
            f'<polyline {base} stroke="{RED}" stroke-width="{width}"/>'
            f'<polyline {base} stroke="{BLACK}" stroke-width="{width}" stroke-dasharray="5 5"/>'
        )
    return f'<polyline {base} stroke="{kind}" stroke-width="{width}"/>'


def render_svg(chart: dict) -> str:
    lang = chart.get("lang", "en")

    def L(section, key):
        return tr(lang, section, key, key) if lang != "en" else key

    sources: dict[int, set[str]] = {g["gate"]: set(g["activated_by"]) for g in chart["gates"]}
    defined = {c["id"] for c in chart["centers"] if c["defined"]}
    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        'font-family="Helvetica, Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="#faf8f5"/>',
    ]

    # Channels: each half is colored by its own gate's activation.
    out.append("<g>")
    for a, b, *_ in CHANNELS:
        pts = [GATE_POS[a], *CHANNEL_ROUTES.get((a, b), []), GATE_POS[b]]
        half_a, half_b = _split_polyline(pts)
        out.append(_segment(half_a, sources.get(a, set())))
        out.append(_segment(half_b, sources.get(b, set())))
    out.append("</g>")

    # Centers.
    for cid, pts in CENTER_SHAPES.items():
        fill = DEFINED_FILL[cid] if cid in defined else OPEN_FILL
        poly = " ".join(f"{x + BX:.1f},{y + BY:.1f}" for x, y in pts)
        out.append(
            f'<polygon points="{poly}" fill="{fill}" stroke="{CENTER_STROKE}" stroke-width="2" '
            'stroke-linejoin="round"/>'
        )

    # Gate numbers.
    for g, pos in GATE_POS.items():
        x, y = _bx(pos)
        active = g in sources
        if active:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8.5" fill="#ffffff" stroke="#555" stroke-width="1"/>')
        weight = "bold" if active else "normal"
        color = "#111" if active else "#6b6560"
        out.append(
            f'<text x="{x:.1f}" y="{y + 3.5:.1f}" font-size="10" text-anchor="middle" '
            f'font-weight="{weight}" fill="{color}">{g}</text>'
        )

    # Activation columns: Design (red) left, Personality (black) right.
    def column(side: str, x: float, color: str, title: str):
        out.append(f'<text x="{x}" y="85" font-size="15" font-weight="bold" fill="{color}" text-anchor="middle">{title}</text>')
        for i, a in enumerate(chart["activations"][side]):
            y = 120 + i * 50
            sym = PLANET_SYMBOLS[a["planet"]]
            out.append(
                f'<text x="{x - 34}" y="{y}" font-size="18" fill="{color}" text-anchor="middle">{sym}</text>'
                f'<text x="{x + 16}" y="{y}" font-size="17" font-weight="bold" fill="{color}" '
                f'text-anchor="middle">{a["gate"]}.{a["line"]}</text>'
                f'<text x="{x + 2}" y="{y + 15}" font-size="9" fill="#8a837c" text-anchor="middle">{escape(L("planets", a["planet"]))}</text>'
            )

    column("design", 80, RED, L("ui", "Design"))
    column("personality", W - 80, BLACK, L("ui", "Personality"))

    # Variables: four arrows beside the Head, Design (red) left, Personality (black) right.
    var = chart.get("variables", {})
    for key, ax, color in (("determination", 140, RED), ("environment", 140, RED),
                           ("motivation", 380, BLACK), ("perspective", 380, BLACK)):
        v = var.get(key)
        if not v:
            continue
        x, y = _bx((ax, 45 if v["position"] == "top" else 95))
        d = -1 if v["arrow"] == "Left" else 1
        x1, x2 = x - 18 * d, x + 18 * d
        ctb = (f'C{v["color"]} T{v["tone"]} B{v["base"]}' if lang == "en"
               else f'Ц{v["color"]} Т{v["tone"]} Б{v["base"]}')
        out.append(
            f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2 - 8 * d:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="4"/>'
            f'<polygon points="{x2:.1f},{y:.1f} {x2 - 11 * d:.1f},{y - 7:.1f} {x2 - 11 * d:.1f},{y + 7:.1f}" fill="{color}"/>'
            f'<text x="{x:.1f}" y="{y + 19:.1f}" font-size="10" fill="{color}" text-anchor="middle">'
            f'{ctb} · {escape(L("variable_colors", v["color_name"]))}</text>'
        )

    # Header.
    inp = chart["input"]
    title = inp.get("name") or "Bodygraph"
    sub = f'{inp.get("birth_local", "")} · {inp.get("place") or ""}'.strip(" ·")
    out.append(f'<text x="{W / 2}" y="28" font-size="18" font-weight="bold" fill="#222" text-anchor="middle">{escape(title)}</text>')
    if sub:
        out.append(f'<text x="{W / 2}" y="48" font-size="12" fill="#666" text-anchor="middle">{escape(sub)}</text>')

    # Footer facts.
    if lang == "en":
        facts = (
            f'{chart["type"]} · {chart["authority"]} authority · Profile {chart["profile"]} · '
            f'{chart["definition"]} definition · Variables {var.get("notation", "")}'
        )
    else:
        facts = (
            f'{L("types", chart["type"])} · {L("ui", "authority_short")}: {L("authorities", chart["authority"])} · '
            f'{L("ui", "profile")} {chart["profile"]} · {L("ui", "definition_short")}: '
            f'{L("definitions", chart["definition"])} · {L("ui", "variables")} {var.get("notation", "")}'
        )
    cross = chart["incarnation_cross"]
    cross_title = cross.get(f"name_full_{lang}") or cross.get("name_full") or cross["angle"]
    cross_line = f'{cross_title} ({cross["notation"]})'
    out.append(f'<text x="{W / 2}" y="{H - 42}" font-size="13" fill="#333" text-anchor="middle">{escape(cross_line)}</text>')
    out.append(f'<text x="{W / 2}" y="{H - 22}" font-size="13" fill="#333" text-anchor="middle">{escape(facts)}</text>')

    out.append("</svg>")
    return "\n".join(out)


def render_png(chart: dict, scale: float = 1.5) -> bytes:
    import resvg_py

    return bytes(resvg_py.svg_to_bytes(svg_string=render_svg(chart), zoom=scale))
