"""Localization layer: adds translated names to a computed chart (English stays canonical)."""

from __future__ import annotations

import functools
import json
from pathlib import Path

LANGS = ("ru", "en")


@functools.cache
def load(lang: str) -> dict:
    if lang == "en":
        return {}
    return json.loads((Path(__file__).parent / f"{lang}.json").read_text(encoding="utf-8"))


def tr(lang: str, section: str, key, default=None):
    """Translate `key` from `section`; fall back to `default` (or the key itself)."""
    value = load(lang).get(section, {}).get(str(key))
    if value is not None:
        return value
    return default if default is not None else key


def cross_name(lang: str, angle: str, theme: str, variant: int | None) -> str:
    """'Left Angle' + 'the Clarion' + 1 -> 'Крест Левого Угла Горна 1'."""
    name = f"{tr(lang, 'cross_angles', angle)} {tr(lang, 'crosses', theme)}"
    return f"{name} {variant}" if variant else name


def profile_name(lang: str, profile: str) -> str:
    a, b = profile.split("/")
    return f"{tr(lang, 'profile_lines', a)} / {tr(lang, 'profile_lines', b)}"


def localize(chart: dict, lang: str) -> dict:
    """Add `*_<lang>` fields next to the English ones. Mutates and returns the chart."""
    if lang == "en":
        return chart
    s = f"_{lang}"
    chart["type" + s] = tr(lang, "types", chart["type"])
    chart["strategy" + s] = tr(lang, "strategies", chart["strategy"])
    chart["signature" + s] = tr(lang, "signatures", chart["signature"])
    chart["not_self_theme" + s] = tr(lang, "not_self", chart["not_self_theme"])
    chart["authority" + s] = tr(lang, "authorities", chart["authority"])
    chart["definition" + s] = tr(lang, "definitions", chart["definition"])
    chart["profile_name" + s] = profile_name(lang, chart["profile"])

    cross = chart["incarnation_cross"]
    cross["angle" + s] = tr(lang, "cross_angle_short", cross["angle"])
    if cross.get("theme"):
        cross["name" + s] = cross_name(lang, cross["angle"], cross["theme"], None)
        cross["name_full" + s] = cross_name(lang, cross["angle"], cross["theme"], cross.get("variant"))

    for v_key, v in chart["variables"].items():
        if v_key == "notation":
            continue
        v["label" + s] = tr(lang, "variables", v_key)
        v["arrow" + s] = tr(lang, "arrows", v["arrow"])
        v["color_name" + s] = tr(lang, "variable_colors", v["color_name"])
        v["sub_type" + s] = tr(lang, "variable_sub_types", v["sub_type"])
        if "cognition" in v:
            v["cognition" + s] = tr(lang, "cognition", v["cognition"])

    for c in chart["centers"]:
        c["name" + s] = tr(lang, "centers", c["id"])
    for ch in chart["channels"]:
        ch["name" + s] = tr(lang, "channels", ch["id"])
        ch["centers" + s] = [tr(lang, "centers", c) for c in ch["centers"]]
        ch["circuit" + s] = tr(lang, "circuits", ch["circuit"])
        ch["sub_circuit" + s] = tr(lang, "sub_circuits", ch["sub_circuit"])
    for g in chart["gates"]:
        g["name" + s] = tr(lang, "gates", g["gate"])
        g["center" + s] = tr(lang, "centers", g["center"])
    for side in ("personality", "design"):
        for a in chart["activations"][side]:
            a["planet" + s] = tr(lang, "planets", a["planet"])
    return chart
