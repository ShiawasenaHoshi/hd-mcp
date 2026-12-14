"""Bodygraph calculation: birth data -> structured Human Design chart."""

from __future__ import annotations

import functools
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import swisseph as swe

from .i18n import localize, tr
from .data import (
    COGNITION, CROSSES, FIXING, HARMONIC_GATES, VARIABLE_COLORS, VARIABLE_DEFS, CENTER_GATES, CENTER_ORDER, CHANNELS, DEFINITION_NAMES,
    GATE_CENTER, GATE_NAMES, GATE_WIDTH, LINE_WIDTH, MOTORS, PLANETS,
    TYPE_NAMES, WHEEL, WHEEL_START,
)

DESIGN_ARC = 88.0

_SWE_IDS = {
    "Sun": swe.SUN, "Moon": swe.MOON, "Mercury": swe.MERCURY, "Venus": swe.VENUS,
    "Mars": swe.MARS, "Jupiter": swe.JUPITER, "Saturn": swe.SATURN, "Uranus": swe.URANUS,
    "Neptune": swe.NEPTUNE, "Pluto": swe.PLUTO,
}


def _apply_fixing(acts: list[dict], other: list[dict]) -> None:
    """Mark exaltation / detriment on each activation.

    A line is exalted (detriment) when the activating planet is its exalted
    (detriment) planet, or when such a planet activates the same or a harmonic
    gate on either side of the chart (the rule used by SharpAstrology and
    described by Jovian Archive as harmonic fixing).
    """
    for a in acts:
        ex, de = FIXING.get((a["gate"], a["line"]), (frozenset(), frozenset()))
        harmonic = HARMONIC_GATES[a["gate"]]
        fixers = {a["planet"]} | {x["planet"] for x in acts + other if x["gate"] in harmonic}
        a["fixing"] = {"exalted": bool(fixers & ex), "detriment": bool(fixers & de)}


def _fix_mark(a: dict) -> str:
    f = a.get("fixing") or {}
    return ("▲" if f.get("exalted") else "") + ("▼" if f.get("detriment") else "")


class ChartInputError(ValueError):
    pass


# ── Ephemeris ───────────────────────────────────────────────────────

def _ephe_dirs() -> list[Path]:
    dirs = []
    if os.environ.get("HD_EPHE_PATH"):
        dirs.append(Path(os.environ["HD_EPHE_PATH"]))
    dirs.append(Path.home() / ".local/share/hd-mcp/ephe")
    dirs.append(Path(__file__).resolve().parents[2] / "ephe")
    return dirs


@functools.cache
def _ephe_flag() -> tuple[int, str]:
    """Use Swiss Ephemeris files when present, otherwise the built-in Moshier ephemeris."""
    for d in _ephe_dirs():
        if (d / "sepl_18.se1").exists() and (d / "semo_18.se1").exists():
            swe.set_ephe_path(str(d))
            return swe.FLG_SWIEPH, f"Swiss Ephemeris files ({d})"
    return swe.FLG_MOSEPH, "Moshier (built-in fallback; Swiss Ephemeris files not found)"


def _lon(jd_ut: float, body: int) -> tuple[float, float]:
    flag, _ = _ephe_flag()
    xx, _ = swe.calc_ut(jd_ut, body, flag | swe.FLG_SPEED)
    return xx[0] % 360.0, xx[3]


def _jd_ut(dt_utc: datetime) -> float:
    h = dt_utc.hour + dt_utc.minute / 60 + dt_utc.second / 3600
    return swe.julday(dt_utc.year, dt_utc.month, dt_utc.day, h, swe.GREG_CAL)


def _jd_to_datetime(jd_ut: float) -> datetime:
    y, m, d, h = swe.revjul(jd_ut, swe.GREG_CAL)
    return datetime(y, m, d, tzinfo=timezone.utc) + timedelta(hours=h)


def planet_longitudes(jd_ut: float, node: str = "true") -> dict[str, float]:
    out = {}
    for name, body in _SWE_IDS.items():
        out[name] = _lon(jd_ut, body)[0]
    out["Earth"] = (out["Sun"] + 180.0) % 360.0
    nn = _lon(jd_ut, swe.TRUE_NODE if node == "true" else swe.MEAN_NODE)[0]
    out["NorthNode"] = nn
    out["SouthNode"] = (nn + 180.0) % 360.0
    return out


def design_jd(birth_jd: float) -> float:
    """Moment before birth when the Sun was exactly 88 degrees behind its natal position."""
    target = (_lon(birth_jd, swe.SUN)[0] - DESIGN_ARC) % 360.0
    jd = birth_jd - 89.0
    for _ in range(50):
        lon, speed = _lon(jd, swe.SUN)
        diff = (lon - target + 180.0) % 360.0 - 180.0
        if abs(diff) < 1e-9:
            break
        jd -= diff / speed
    return jd


# ── Mandala ─────────────────────────────────────────────────────────

def gate_of(lon: float) -> dict:
    """Ecliptic longitude -> gate/line/color/tone/base."""
    offset = (lon - WHEEL_START) % 360.0
    idx = int(offset // GATE_WIDTH)
    in_gate = offset - idx * GATE_WIDTH
    line = int(in_gate // LINE_WIDTH)
    in_line = in_gate - line * LINE_WIDTH
    color_w = LINE_WIDTH / 6
    color = int(in_line // color_w)
    in_color = in_line - color * color_w
    tone_w = color_w / 6
    tone = int(in_color // tone_w)
    base = int((in_color - tone * tone_w) // (tone_w / 5))
    return {
        "gate": WHEEL[idx], "line": min(line, 5) + 1, "color": min(color, 5) + 1,
        "tone": min(tone, 5) + 1, "base": min(base, 4) + 1,
    }


def _zodiac(lon: float) -> str:
    signs = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"]
    s = int(lon // 30)
    deg = lon - s * 30
    d = int(deg)
    m = int(round((deg - d) * 60))
    if m == 60:
        d, m = d + 1, 0
    return f"{d}°{m:02d}' {signs[s]}"


# ── Time and place ──────────────────────────────────────────────────

def local_to_utc(date_str: str, time_str: str, tz_name: str) -> tuple[datetime, list[str]]:
    warnings: list[str] = []
    try:
        naive = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except ValueError as e:
        raise ChartInputError(f"birth_date must be YYYY-MM-DD and birth_time HH:MM ({e})") from e
    try:
        tz = ZoneInfo(tz_name)
    except Exception as e:
        raise ChartInputError(f"Unknown IANA timezone: {tz_name}") from e
    a = naive.replace(tzinfo=tz, fold=0)
    b = naive.replace(tzinfo=tz, fold=1)
    if a.utcoffset() != b.utcoffset():
        # Either a repeated hour (DST end) or a skipped hour (DST start).
        round_trip = a.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
        if round_trip != naive:
            warnings.append(
                f"Local time {time_str} does not exist on {date_str} in {tz_name} (clocks jumped forward). "
                "Used the pre-transition offset; double-check the birth time."
            )
        else:
            warnings.append(
                f"Local time {time_str} occurred twice on {date_str} in {tz_name} (clocks set back). "
                f"Used the first occurrence (UTC offset {a.utcoffset()}); the other is {b.utcoffset()}."
            )
    return a.astimezone(timezone.utc), warnings


# ── Chart ───────────────────────────────────────────────────────────

class _DSU:
    def __init__(self, items):
        self.p = {i: i for i in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def _activations(jd: float, node: str) -> list[dict]:
    lons = planet_longitudes(jd, node)
    out = []
    for p in PLANETS:
        lon = lons[p]
        out.append({"planet": p, **gate_of(lon), "longitude": round(lon, 4), "zodiac": _zodiac(lon)})
    return out


def _arrow(tone: int) -> str:
    return "Left" if tone <= 3 else "Right"


def build_variables(pers: list[dict], des: list[dict]) -> dict:
    """Four arrows: top = Sun, bottom = North Node; Design on the left, Personality on the right."""
    by_side = {"personality": {a["planet"]: a for a in pers}, "design": {a["planet"]: a for a in des}}
    out: dict = {}
    for key, (side, position, planet, label) in VARIABLE_DEFS.items():
        a = by_side[side][planet]
        arrow = _arrow(a["tone"])
        color_name, left_name, right_name = VARIABLE_COLORS[key][a["color"]]
        item = {
            "label": label,
            "side": side,
            "position": position,
            "planet": planet,
            "arrow": arrow,
            "color": a["color"],
            "color_name": color_name,
            "sub_type": left_name if arrow == "Left" else right_name,
            "tone": a["tone"],
            "base": a["base"],
            "activation": f"{a['gate']}.{a['line']}.{a['color']}.{a['tone']}.{a['base']}",
        }
        if key == "determination":
            item["cognition"] = COGNITION[a["tone"]]
        out[key] = item
    out["notation"] = "P{}{} D{}{}".format(
        *(out[k]["arrow"][0] for k in ("motivation", "perspective", "determination", "environment"))
    )
    return out


def analyze_gates(sources: dict[int, set[str]]) -> dict:
    """Channels, defined centers, type, authority and definition from active gates."""
    active = set(sources)
    channels = []
    for a, b, cname, circuit, sub in CHANNELS:
        if a in active and b in active:
            channels.append({
                "id": f"{a}-{b}",
                "gates": [a, b],
                "name": cname,
                "centers": [GATE_CENTER[a], GATE_CENTER[b]],
                "circuit": circuit,
                "sub_circuit": sub,
                "activated_by": {str(a): sorted(sources[a]), str(b): sorted(sources[b])},
            })

    defined = {c for ch in channels for c in ch["centers"]}
    dsu = _DSU(CENTER_ORDER)
    for ch in channels:
        dsu.union(*ch["centers"])

    def connected(x: str, y: str) -> bool:
        return x in defined and y in defined and dsu.find(x) == dsu.find(y)

    n_components = len({dsu.find(c) for c in defined})
    motor_to_throat = any(connected(m, "Throat") for m in MOTORS)

    if not defined:
        hd_type = "Reflector"
    elif "Sacral" in defined:
        hd_type = "Manifesting Generator" if motor_to_throat else "Generator"
    else:
        hd_type = "Manifestor" if motor_to_throat else "Projector"

    if "SolarPlexus" in defined:
        authority = "Emotional"
    elif "Sacral" in defined:
        authority = "Sacral"
    elif "Spleen" in defined:
        authority = "Splenic"
    elif "Heart" in defined and connected("Heart", "Throat"):
        authority = "Ego Manifested"
    elif "Heart" in defined and connected("Heart", "G"):
        authority = "Ego Projected"
    elif connected("G", "Throat"):
        authority = "Self-Projected"
    elif hd_type == "Reflector":
        authority = "Lunar"
    else:
        authority = "Mental"

    return {"channels": channels, "defined": defined, "type": hd_type, "authority": authority, "components": n_components}


def compute_chart(
    birth_utc: datetime,
    *,
    name: str | None = None,
    place: dict | None = None,
    node: str = "true",
    warnings: list[str] | None = None,
    lang: str = "ru",
) -> dict:
    birth_jd = _jd_ut(birth_utc)
    d_jd = design_jd(birth_jd)
    pers = _activations(birth_jd, node)
    des = _activations(d_jd, node)

    _apply_fixing(pers, des)
    _apply_fixing(des, pers)

    sources: dict[int, set[str]] = {}
    for side, acts in (("personality", pers), ("design", des)):
        for a in acts:
            sources.setdefault(a["gate"], set()).add(side)
    active = set(sources)

    mech = analyze_gates(sources)
    channels, defined, hd_type, authority, n_components = (
        mech["channels"], mech["defined"], mech["type"], mech["authority"], mech["components"]
    )

    p_sun, p_earth = pers[0], pers[1]
    d_sun, d_earth = des[0], des[1]
    p_line, d_line = p_sun["line"], d_sun["line"]
    profile = f"{p_line}/{d_line}"
    if profile == "4/1":
        angle = "Juxtaposition"
    elif p_line >= 5:
        angle = "Left Angle"
    else:
        angle = "Right Angle"
    cross_gates = [p_sun["gate"], p_earth["gate"], d_sun["gate"], d_earth["gate"]]
    cross_ref = CROSSES.get((angle, p_sun["gate"]), {})

    in_channels = {g for ch in channels for g in ch["gates"]}
    hanging = sorted(active - in_channels)

    centers = []
    for c in CENTER_ORDER:
        gates_active = [g for g in CENTER_GATES[c] if g in active]
        centers.append({
            "id": c,
            "defined": c in defined,
            "gates_active": sorted(gates_active),
        })

    gates = [
        {
            "gate": g,
            "name": GATE_NAMES[g],
            "center": GATE_CENTER[g],
            "activated_by": sorted(sources[g]),
            "planets": [
                f"{side[0].upper()}:{a['planet']}.{a['line']}"
                for side, acts in (("personality", pers), ("design", des))
                for a in acts if a["gate"] == g
            ],
            "in_defined_channel": g in in_channels,
        }
        for g in sorted(active)
    ]

    variables = build_variables(pers, des)

    _, ephe = _ephe_flag()
    t = TYPE_NAMES[hd_type]
    chart = {
        "input": {
            "name": name,
            "birth_utc": birth_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            **(place or {}),
        },
        "design_utc": _jd_to_datetime(d_jd).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "type": hd_type,
        "strategy": t["strategy"],
        "signature": t["signature"],
        "not_self_theme": t["not_self"],
        "authority": authority,
        "profile": profile,
        "definition": DEFINITION_NAMES[n_components],
        "incarnation_cross": {
            "angle": angle,
            "gates": cross_gates,
            "notation": f"{cross_gates[0]}/{cross_gates[1]} | {cross_gates[2]}/{cross_gates[3]}",
            # Named by angle + Personality Sun gate, as in HD software.
            "theme": cross_ref.get("theme"),
            "name": cross_ref.get("name"),
            "variant": cross_ref.get("variant"),
            "name_full": cross_ref.get("name_full"),
        },
        "variables": variables,
        "centers": centers,
        "channels": channels,
        "gates": gates,
        "hanging_gates": hanging,
        "activations": {"personality": pers, "design": des},
        "meta": {
            "calculator": "hd-mcp",
            "ephemeris": ephe,
            "node": "true" if node == "true" else "mean",
            "zodiac": "tropical",
            "design_arc_deg": DESIGN_ARC,
            "warnings": warnings or [],
        },
    }
    chart["lang"] = lang
    localize(chart, lang)
    chart["summary_text"] = summary_text(chart, lang)
    return chart


def summary_text(c: dict, lang: str = "en") -> str:
    """Compact plain-text chart for an LLM. In Russian, key terms keep the English name in brackets."""
    ru = lang != "en"

    def t(section, key, en=None):
        en = en if en is not None else key
        if not ru:
            return en
        local = tr(lang, section, key, en)
        return local if local == en else f"{local} ({en})"

    def ui(key, en):
        return tr(lang, "ui", key, en) if ru else en

    def plain(section, key):
        return tr(lang, section, key, key) if ru else key

    def acts(side):
        return ", ".join(f"{plain('planets', a['planet'])} {a['gate']}.{a['line']}{_fix_mark(a)}" for a in c["activations"][side])

    none = ui("none", "none")
    defined = [t("centers", x["id"]) for x in c["centers"] if x["defined"]]
    open_ = [t("centers", x["id"]) for x in c["centers"] if not x["defined"]]
    ch = "; ".join(
        f"{x['id']} {t('channels', x['id'], x['name'])} "
        f"({plain('centers', x['centers'][0])}–{plain('centers', x['centers'][1])})"
        for x in c["channels"]
    ) or none
    inp = c["input"]
    who = inp.get("name") or ui("chart", "Chart")
    place = inp.get("place") or f"{inp.get('lat')}, {inp.get('lon')}"
    cross = c["incarnation_cross"]
    cross_name = cross.get("name_full") or cross["angle"]
    if ru and cross.get("name_full" + f"_{lang}"):
        cross_name = f"{cross['name_full_' + lang]} ({cross_name})"
    profile = c["profile"] + (f" {c['profile_name_' + lang]}" if ru else "")

    def var(k, v):
        if not ru:
            return (f"{v['label']} ({v['side']} {v['planet']}, {v['position']}) {v['arrow']}, "
                    f"color {v['color']} {v['color_name']} ({v['sub_type']}), tone {v['tone']}, base {v['base']}"
                    + (f", cognition {v['cognition']}" if "cognition" in v else ""))
        return (f"{tr(lang, 'variables', k)} ({plain('sides', v['side'])}, {plain('planets', v['planet'])}, "
                f"{plain('positions', v['position'])}) {plain('arrows', v['arrow'])}, "
                f"{ui('color', 'color')} {v['color']} {plain('variable_colors', v['color_name'])} "
                f"({plain('variable_sub_types', v['sub_type'])}), {ui('tone', 'tone')} {v['tone']}, "
                f"{ui('base', 'base')} {v['base']}"
                + (f", {ui('cognition', 'cognition')} {plain('cognition', v['cognition'])}" if "cognition" in v else ""))

    lines = [
        f"{who} | {ui('born', 'born')} {inp.get('birth_local', '')} {inp.get('tz', '')} ({place}) = {inp['birth_utc']}"
        f" | {ui('design', 'design')} {c['design_utc']}",
        f"{ui('type', 'Type')}: {t('types', c['type'])} | {ui('strategy', 'Strategy')}: {t('strategies', c['strategy'])}"
        f" | {ui('authority', 'Authority')}: {t('authorities', c['authority'])} | {ui('profile', 'Profile')}: {profile}"
        f" | {ui('definition', 'Definition')}: {t('definitions', c['definition'])}",
        f"{ui('cross', 'Incarnation Cross')}: {cross_name} ({cross['notation']})",
        f"{ui('variables', 'Variables')} {c['variables']['notation']}: "
        + "; ".join(var(k, v) for k, v in c["variables"].items() if k != "notation"),
        f"{ui('defined_centers', 'Defined centers')}: {', '.join(defined) or none}",
        f"{ui('open_centers', 'Open centers')}: {', '.join(open_) or none}",
        f"{ui('channels', 'Channels')}: {ch}",
        f"{ui('hanging_gates', 'Hanging gates')}: {', '.join(map(str, c['hanging_gates'])) or none}",
        f"{ui('personality_line', 'Personality (conscious, black)')}: {acts('personality')}",
        f"{ui('design_line', 'Design (unconscious, red)')}: {acts('design')}",
    ]
    if c["meta"]["warnings"]:
        lines.append(f"{ui('warnings', 'WARNINGS')}: " + " ".join(c["meta"]["warnings"]))
    return "\n".join(lines)
