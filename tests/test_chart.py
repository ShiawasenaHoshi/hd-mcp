from datetime import datetime, timezone

import pytest

from hd_mcp.chart import (
    _jd_ut, _lon, analyze_gates, compute_chart, design_jd, gate_of, local_to_utc,
)
from hd_mcp.data import CENTER_GATES, CHANNELS, GATE_CENTER, WHEEL
from hd_mcp.geo import find_places
from hd_mcp.render import render_png, render_svg

import swisseph as swe


# ── Mandala ─────────────────────────────────────────────────────────

def test_wheel_and_centers_are_consistent():
    assert sorted(WHEEL) == list(range(1, 65))
    assert sorted(GATE_CENTER) == list(range(1, 65))
    assert len(CHANNELS) == 36
    for a, b, *_ in CHANNELS:
        assert GATE_CENTER[a] != GATE_CENTER[b]


@pytest.mark.parametrize("lon, gate, line", [
    (302.0, 41, 1),          # wheel start, 2 Aquarius
    (301.9999, 60, 6),       # last line before the start
    (302.0 + 5.625, 19, 1),  # next gate boundary
    (302.0 + 0.9375, 41, 2),
    (358.25, 25, 1),         # gate 25 starts at 28°15' Pisces
    (0.0, 25, 2),            # vernal point
    (359.99999, 25, 2),
    (360.0, 25, 2),          # wrap-around
])
def test_gate_of(lon, gate, line):
    g = gate_of(lon)
    assert (g["gate"], g["line"]) == (gate, line)
    assert 1 <= g["color"] <= 6 and 1 <= g["tone"] <= 6 and 1 <= g["base"] <= 5


# ── Astronomy ───────────────────────────────────────────────────────

def test_design_is_88_degrees_of_sun_before_birth():
    jd = _jd_ut(datetime(1990, 5, 15, 10, 30, tzinfo=timezone.utc))
    d = design_jd(jd)
    diff = (_lon(jd, swe.SUN)[0] - _lon(d, swe.SUN)[0]) % 360
    assert diff == pytest.approx(88.0, abs=1e-6)
    assert 85 < jd - d < 95


def test_reference_chart_ra_uru_hu():
    """Publicly known chart: 5/1 Splenic Manifestor, Left Angle Cross of the Clarion 51/57 | 61/62."""
    utc, _ = local_to_utc("1948-04-09", "00:05", "America/Toronto")  # Jovian Archive time; 00:14 gives the same chart
    c = compute_chart(utc)
    assert c["type"] == "Manifestor"
    assert c["authority"] == "Splenic"
    assert c["profile"] == "5/1"
    assert c["incarnation_cross"]["angle"] == "Left Angle"
    assert c["incarnation_cross"]["gates"] == [51, 57, 61, 62]
    assert len(c["activations"]["personality"]) == 13 and len(c["activations"]["design"]) == 13


# Full chart from the official Jovian Archive calculator (MMI engine), retrieved 2026-12-14:
# jovianarchive.com/pages/get-your-human-design-chart, Ra Uru Hu, 09/04/1948 00:05, Montréal.
JOVIAN_RA = {
    "personality": {"Sun": "51.5", "Earth": "57.5", "Moon": "51.1", "NorthNode": "2.1", "SouthNode": "1.1",
                    "Mercury": "25.3", "Venus": "20.6", "Mars": "7.6", "Jupiter": "10.1", "Saturn": "7.3",
                    "Uranus": "12.1", "Neptune": "48.3", "Pluto": "33.6"},
    "design": {"Sun": "61.1", "Earth": "62.1", "Moon": "41.3", "NorthNode": "23.3", "SouthNode": "43.3",
               "Mercury": "60.1", "Venus": "49.5", "Mars": "40.2", "Jupiter": "26.1", "Saturn": "4.3",
               "Uranus": "12.1", "Neptune": "48.4", "Pluto": "7.2"},
    # gate -> sources (c1 = design, c2 = personality, mixed = both in Jovian's SVG classes)
    "gates": {1: "P", 2: "P", 4: "D", 7: "PD", 10: "P", 12: "PD", 20: "P", 23: "D", 25: "P", 26: "D",
              33: "P", 40: "D", 41: "D", 43: "D", 48: "PD", 49: "D", 51: "P", 57: "P", 60: "D", 61: "D", 62: "D"},
    "channels": {"10-20", "10-57", "20-57", "23-43", "25-51"},
    "defined": {"Ajna", "Throat", "G", "Heart", "Spleen"},
}


def test_full_chart_matches_jovian_archive():
    utc, _ = local_to_utc("1948-04-09", "00:05", "America/Toronto")
    c = compute_chart(utc)
    for side in ("personality", "design"):
        got = {a["planet"]: f"{a['gate']}.{a['line']}" for a in c["activations"][side]}
        assert got == JOVIAN_RA[side], side
    got_gates = {
        g["gate"]: "".join(x for x, side in (("P", "personality"), ("D", "design")) if side in g["activated_by"])
        for g in c["gates"]
    }
    assert got_gates == JOVIAN_RA["gates"]
    assert {ch["id"] for ch in c["channels"]} == JOVIAN_RA["channels"]
    assert {x["id"] for x in c["centers"] if x["defined"]} == JOVIAN_RA["defined"]
    assert (c["type"], c["strategy"], c["signature"], c["not_self_theme"]) == ("Manifestor", "To Inform", "Peace", "Anger")
    assert (c["authority"], c["definition"], c["profile"]) == ("Splenic", "Single", "5/1")
    assert c["incarnation_cross"]["notation"] == "51/57 | 61/62"
    assert c["variables"]["notation"] == "PLR DLL"


# ── Mechanics ───────────────────────────────────────────────────────

def _src(*gates, side="personality"):
    return {g: {side} for g in gates}


@pytest.mark.parametrize("gates, type_, authority, definition", [
    ((), "Reflector", "Lunar", 0),
    ((1, 41, 3), "Reflector", "Lunar", 0),                     # hanging gates only
    ((5, 15), "Generator", "Sacral", 1),                       # Sacral-G, no throat
    ((34, 20), "Manifesting Generator", "Sacral", 1),          # Sacral motor to Throat
    ((34, 20, 30, 41), "Manifesting Generator", "Emotional", 2),  # + Root-SP: split, SP wins
    ((21, 45), "Manifestor", "Ego Manifested", 1),
    ((35, 36), "Manifestor", "Emotional", 1),
    ((25, 51), "Projector", "Ego Projected", 1),
    ((7, 31), "Projector", "Self-Projected", 1),
    ((23, 43), "Projector", "Mental", 1),
    ((61, 24, 23, 43), "Projector", "Mental", 1),
    ((18, 58), "Projector", "Splenic", 1),
    ((57, 20), "Projector", "Splenic", 1),                     # Spleen is not a motor
    ((59, 6, 12, 22), "Manifesting Generator", "Emotional", 1),  # SP motor to Throat via SP
    ((5, 15, 30, 41, 11, 56), "Generator", "Emotional", 3),
])
def test_type_and_authority(gates, type_, authority, definition):
    m = analyze_gates(_src(*gates))
    assert m["type"] == type_
    assert m["authority"] == authority
    assert m["components"] == definition


def test_channel_activated_by_both_sides():
    src = {34: {"design"}, 20: {"personality", "design"}}
    ch = analyze_gates(src)["channels"][0]
    assert ch["id"] == "20-34"
    assert ch["activated_by"] == {"20": ["design", "personality"], "34": ["design"]}


# ── Time zones and places ───────────────────────────────────────────

def test_historical_dst_ussr():
    # Moscow summer 1985: UTC+4 (MSK+DST); winter: UTC+3.
    summer, w1 = local_to_utc("1985-07-01", "12:00", "Europe/Moscow")
    winter, w2 = local_to_utc("1985-01-01", "12:00", "Europe/Moscow")
    assert summer.hour == 8 and winter.hour == 9
    assert not w1 and not w2


def test_nonexistent_and_ambiguous_local_time_warn():
    _, w = local_to_utc("2021-03-28", "02:30", "Europe/Berlin")
    assert w and "does not exist" in w[0]
    _, w = local_to_utc("2021-10-31", "02:30", "Europe/Berlin")
    assert w and "occurred twice" in w[0]


def test_bad_input():
    with pytest.raises(ValueError):
        local_to_utc("15.05.1990", "14:30", "Europe/Moscow")
    with pytest.raises(ValueError):
        local_to_utc("1990-05-15", "14:30", "Mars/Olympus")


@pytest.mark.parametrize("query, name, tz", [
    ("Paris, France", "Paris", "Europe/Paris"),
    ("Новосибирск", "Novosibirsk", "Asia/Novosibirsk"),
    ("Екатеринбург", "Yekaterinburg", "Asia/Yekaterinburg"),
    ("Москва, Россия", "Moscow", "Europe/Moscow"),
    ("Sydney", "Sydney", "Australia/Sydney"),
    ("Moscow, USA", "Moscow", None),
])
def test_find_places(query, name, tz):
    p = find_places(query)[0]
    assert p.name == name
    if tz:
        assert p.timezone == tz
    if "USA" in query:
        assert p.country_code == "US"


def test_southern_hemisphere_chart_renders():
    utc, _ = local_to_utc("1985-01-10", "06:00", "Australia/Sydney")
    c = compute_chart(utc, place={"place": "Sydney"})
    assert c["type"] in {"Generator", "Manifesting Generator", "Projector", "Manifestor", "Reflector"}
    assert render_svg(c).startswith("<svg")
    assert render_png(c)[:8] == b"\x89PNG\r\n\x1a\n"


# ── Crosses and variables ───────────────────────────────────────────

from hd_mcp.data import CROSSES, VARIABLE_COLORS


def test_cross_table_is_consistent():
    idx = {g: i for i, g in enumerate(WHEEL)}
    assert len(CROSSES) == 192
    for (angle, psun), c in CROSSES.items():
        ps, pe, ds, de = c["reference_gates"]
        assert ps == psun
        assert idx[pe] == (idx[ps] + 32) % 64 and idx[de] == (idx[ds] + 32) % 64, c
        back = (idx[ps] - idx[ds]) % 64
        assert back == (16 if angle == "Right Angle" else 15), c
    for angle in ("Right Angle", "Juxtaposition", "Left Angle"):
        assert sorted(g for a, g in CROSSES if a == angle) == list(range(1, 65))


def test_cross_name_ra_matches_jovian():
    utc, _ = local_to_utc("1948-04-09", "00:05", "America/Toronto")
    cross = compute_chart(utc)["incarnation_cross"]
    # Jovian prints "Left Angle Cross of The Clarion (51/57 | 61/62)".
    assert cross["name"].lower() == "left angle cross of the clarion"
    assert cross["variant"] == 1
    assert cross["gates"] == [51, 57, 61, 62]


def test_variables_structure():
    utc, _ = local_to_utc("1948-04-09", "00:05", "America/Toronto")
    c = compute_chart(utc)
    v = c["variables"]
    assert v["notation"] == "PLR DLL"
    expected = {
        "determination": ("design", "top", "Sun"),
        "environment": ("design", "bottom", "NorthNode"),
        "motivation": ("personality", "top", "Sun"),
        "perspective": ("personality", "bottom", "NorthNode"),
    }
    for key, (side, pos, planet) in expected.items():
        a = v[key]
        assert (a["side"], a["position"], a["planet"]) == (side, pos, planet)
        act = next(x for x in c["activations"][side] if x["planet"] == planet)
        assert (a["color"], a["tone"], a["base"]) == (act["color"], act["tone"], act["base"])
        assert a["arrow"] == ("Left" if act["tone"] <= 3 else "Right")
        name, left, right = VARIABLE_COLORS[key][a["color"]]
        assert a["color_name"] == name and a["sub_type"] == (left if a["arrow"] == "Left" else right)
    assert v["determination"]["cognition"]


# ── Localization ────────────────────────────────────────────────────

import json as _json
from pathlib import Path as _Path

from hd_mcp.i18n import load


def test_ru_dictionary_covers_everything():
    ru = load("ru")
    assert set(ru["gates"]) == {str(g) for g in range(1, 65)}
    assert set(ru["channels"]) == {f"{a}-{b}" for a, b, *_ in CHANNELS}
    assert set(ru["centers"]) == set(CENTER_GATES)
    themes = {c["theme"] for c in CROSSES.values()}
    assert themes <= set(ru["crosses"]), themes - set(ru["crosses"])
    colors = {name for table in VARIABLE_COLORS.values() for name, *_ in table.values()}
    subs = {x for table in VARIABLE_COLORS.values() for _, l, r in table.values() for x in (l, r)}
    assert colors <= set(ru["variable_colors"]) and subs <= set(ru["variable_sub_types"])


def test_chart_ru_fields_and_summary():
    utc, _ = local_to_utc("1948-04-09", "00:05", "America/Toronto")
    c = compute_chart(utc, lang="ru")
    assert c["type_ru"] == "Манифестор" and c["authority_ru"] == "Селезёночный"
    assert c["profile_name_ru"] == "Еретик / Исследователь"
    assert c["incarnation_cross"]["name_ru"] == "Крест Левого Угла Горна"
    assert {ch["name_ru"] for ch in c["channels"]} >= {"Канал Инициации", "Канал Пробуждения"}
    assert "Тип: Манифестор (Manifestor)" in c["summary_text"]
    assert "Личность" in render_svg(c)
    # English stays canonical.
    assert c["type"] == "Manifestor" and c["channels"][0]["name"]
    en = compute_chart(utc, lang="en")
    assert "type_ru" not in en and en["summary_text"].startswith("Chart")


# ── MCP Apps (inline bodygraph view) ────────────────────────────────

def test_mcp_app_view_is_declared():
    import asyncio
    import sys

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "hd_mcp.server"])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tool = next(t for t in (await s.list_tools()).tools if t.name == "calculate_chart")
            uri = tool.meta["ui"]["resourceUri"]
            assert uri.startswith("ui://")
            res = (await s.read_resource(uri)).contents[0]
            assert res.mime_type == "text/html;profile=mcp-app"
            assert "ui/initialize" in res.text and "ui/notifications/tool-result" in res.text

    asyncio.run(run())


# ── Line fixing ─────────────────────────────────────────────

def test_fixing_table_is_complete():
    from hd_mcp.data import FIXING
    assert len(FIXING) == 384
    assert FIXING[(3, 6)] == (frozenset({"Sun"}), frozenset({"Pluto"}))
    assert FIXING[(25, 4)][0] == {"Venus", "Jupiter"}


def test_fixing_rule_direct_and_harmonic():
    from hd_mcp.chart import _apply_fixing

    def act(planet, gate, line):
        return {"planet": planet, "gate": gate, "line": line}

    pers = [act("Sun", 3, 5), act("Jupiter", 3, 6), act("Saturn", 55, 3)]
    des = [act("Mars", 19, 1), act("Saturn", 49, 5), act("Earth", 31, 1), act("Moon", 2, 3)]
    _apply_fixing(pers, des)
    _apply_fixing(des, pers)
    m = {f'{a["planet"]} {a["gate"]}.{a["line"]}': a["fixing"] for a in pers + des}
    assert m["Saturn 55.3"] == {"exalted": True, "detriment": False}     # Saturn exalted in 55.3
    assert m["Earth 31.1"] == {"exalted": False, "detriment": True}      # Earth in detriment in 31.1
    assert m["Jupiter 3.6"]["exalted"]           # Sun (exalted in 3.6) sits in gate 3
    assert m["Saturn 49.5"]["detriment"]         # Mars (detriment in 49.5) sits in harmonic gate 19
    assert m["Moon 2.3"] == {"exalted": False, "detriment": False}
