"""MCP server (stdio): Human Design chart calculation."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Annotated, Literal

from mcp.server.mcpserver import Image, MCPServer
from mcp.types import TextContent
from pydantic import Field

from . import __version__
from .chart import ChartInputError, compute_chart, local_to_utc
from .data import (
    CENTER_GATES, CENTER_NAMES, CHANNEL_BY_KEY, CHANNELS, GATE_CENTER, GATE_NAMES,
)
from .geo import find_places, timezone_at
from .i18n import tr
from .render import render_png, render_svg

INSTRUCTIONS = """\
Human Design calculator. It computes the bodygraph from birth date, local time and place
with the Swiss Ephemeris. Use its output as the only source of chart FACTS (type, authority,
profile, definition, centers, channels, gates, lines, cross). Never read a bodygraph from an
image and never guess activations. This server gives mechanics only, no interpretations.
If the birth place is ambiguous, check the chosen place in the result (input.place) with the user.
"""

mcp = MCPServer(name="human-design", instructions=INSTRUCTIONS, version=__version__)

# MCP Apps (SEP-1865): hosts that support it render the bodygraph inline with this view.
BODYGRAPH_UI = "ui://human-design/bodygraph.html"
MCP_APP_MIME = "text/html;profile=mcp-app"


@mcp.resource(BODYGRAPH_UI, name="bodygraph_view", title="Bodygraph", mime_type=MCP_APP_MIME,
              description="Shows the bodygraph picture returned by calculate_chart.")
def bodygraph_view() -> str:
    return (Path(__file__).parent / "ui" / "bodygraph.html").read_text(encoding="utf-8")


FALLBACK_DIR = Path.home() / ".local/share/hd-mcp/charts"
# A visible folder: Gemini for macOS can show a PNG in the chat when this folder is connected to it.
VISIBLE_DIR = Path.home() / "Documents" / "HD-карты"


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".hd-mcp-write-test"
        probe.write_text("ok")
        probe.unlink()
        return True
    except OSError:
        return False


def _output_dir() -> Path:
    """HD_OUTPUT_DIR, else ~/Documents/HD-карты if the sandbox lets us write there, else ~/.local."""
    candidates = [Path(os.environ["HD_OUTPUT_DIR"]).expanduser()] if os.environ.get("HD_OUTPUT_DIR") else []
    candidates += [VISIBLE_DIR, FALLBACK_DIR]
    for d in candidates:
        if _writable(d):
            return d
    raise ChartInputError("No writable folder for chart files")


def _slug(s: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", s, flags=re.UNICODE).strip("_")
    return s[:60] or "chart"


@mcp.tool(meta={"ui": {"resourceUri": BODYGRAPH_UI}, "ui/resourceUri": BODYGRAPH_UI})
def calculate_chart(
    birth_date: Annotated[str, Field(description="Birth date, YYYY-MM-DD")],
    birth_time: Annotated[str, Field(description="Local clock time of birth, HH:MM (24h), as on the birth certificate")],
    birth_place: Annotated[str | None, Field(description="City, optionally with country: 'Paris, France', 'Москва'. Offline lookup of cities with 1000+ people. Omit if latitude/longitude are given.")] = None,
    latitude: Annotated[float | None, Field(description="Birth latitude in degrees (north positive). Use with longitude instead of birth_place.")] = None,
    longitude: Annotated[float | None, Field(description="Birth longitude in degrees (east positive).")] = None,
    timezone: Annotated[str | None, Field(description="IANA timezone, e.g. 'Europe/Moscow'. Optional: derived from coordinates or place.")] = None,
    name: Annotated[str | None, Field(description="Person's name or label for the chart")] = None,
    node: Annotated[Literal["true", "mean"], Field(description="Lunar node: 'true' (default, as in most HD software) or 'mean'")] = "true",
    include_image: Annotated[bool, Field(description="Attach the bodygraph picture (PNG)")] = True,
    lang: Annotated[Literal["ru", "en"], Field(description="Language of names, summary_text and the picture: 'ru' (default; English names are kept alongside) or 'en'")] = "ru",
) -> list:
    """Calculate a Human Design bodygraph from birth data.

    Returns the chart as JSON (type, strategy, authority, profile, definition, incarnation cross,
    variables, defined/open centers, channels, active and hanging gates, all 26 planetary
    activations with gate.line.color.tone.base) plus 'summary_text', a compact plain-text version.
    Also saves chart JSON, SVG and PNG files and returns their paths in `files`.
    To show the bodygraph picture to the user, display the PNG from `files.png` (in Gemini the
    folder ~/Documents/HD-карты has to be connected to the chat).
    """
    warnings: list[str] = []
    place_info: dict = {}
    try:
        if latitude is not None and longitude is not None:
            tz = timezone or timezone_at(latitude, longitude)
            if not tz:
                raise ChartInputError("Could not determine the timezone for these coordinates; pass 'timezone'.")
            place_info = {"place": birth_place or f"{latitude:.4f}, {longitude:.4f}", "lat": latitude, "lon": longitude, "tz": tz}
        elif birth_place:
            places = find_places(birth_place)
            if not places:
                raise ChartInputError(
                    f"Place '{birth_place}' not found in the offline city list. Try the English or local "
                    "spelling, the nearest larger town, or pass latitude/longitude (and timezone)."
                )
            p = places[0]
            # Warn only when another country has a comparable city (Moscow, Idaho is not a real rival).
            others = [
                f"{o.name}, {o.country}" for o in places[1:]
                if o.country_code != p.country_code and o.population >= p.population * 0.05
            ]
            if others:
                warnings.append(
                    f"Place '{birth_place}' is ambiguous; used {p.name}, {p.country}. "
                    f"Other matches: {'; '.join(others)}. Add the country to pick another."
                )
            tz = timezone or p.timezone
            place_info = {"place": f"{p.name}, {p.country}", "lat": p.latitude, "lon": p.longitude, "tz": tz}
        else:
            raise ChartInputError("Give birth_place, or latitude and longitude.")

        birth_utc, tw = local_to_utc(birth_date, birth_time, place_info["tz"])
        warnings.extend(tw)
        place_info["birth_local"] = f"{birth_date} {birth_time}"
        chart = compute_chart(birth_utc, name=name, place=place_info, node=node, warnings=warnings, lang=lang)
    except ChartInputError as e:
        return [TextContent(type="text", text=json.dumps({"error": str(e)}, ensure_ascii=False))]

    base = _output_dir() / _slug(f"{birth_date}_{birth_time.replace(':', '')}_{name or 'chart'}")
    png = render_png(chart)
    base.with_suffix(".png").write_bytes(png)
    base.with_suffix(".svg").write_text(render_svg(chart), encoding="utf-8")
    chart["show_picture"] = (
        f"Bodygraph picture: {base.with_suffix('.png')}. Show this PNG to the user in the chat."
    )
    chart["files"] = {
        "json": str(base.with_suffix(".json")),
        "png": str(base.with_suffix(".png")),
        "svg": str(base.with_suffix(".svg")),
    }
    base.with_suffix(".json").write_text(json.dumps(chart, ensure_ascii=False, indent=2), encoding="utf-8")

    content: list = [TextContent(type="text", text=json.dumps(chart, ensure_ascii=False, indent=1))]
    if include_image:
        content.append(Image(data=png, format="png"))
    return content


@mcp.tool()
def find_place(
    query: Annotated[str, Field(description="City, optionally ', Country'. Russian or English.")],
) -> list[dict]:
    """Look up a birth place offline: coordinates and IANA timezone. Use it to resolve ambiguous places."""
    return [vars(p) for p in find_places(query, limit=10)]


@mcp.tool()
def get_reference(
    kind: Annotated[Literal["gate", "channel", "center"], Field(description="What to look up")],
    id: Annotated[str, Field(description="Gate number ('34'), channel ('34-20' or '20-34'), or center ('Sacral', 'SolarPlexus', 'G', ...)")],
) -> dict:
    """Static Human Design reference data (names, center, channels, circuit). No interpretations."""
    if kind == "gate":
        g = int(id)
        if g not in GATE_NAMES:
            return {"error": "Gate must be 1-64"}
        chans = [
            {"id": f"{a}-{b}", "name": n, "circuit": c, "other_gate": b if a == g else a}
            for a, b, n, c, _ in CHANNELS if g in (a, b)
        ]
        for c in chans:
            c["name_ru"] = tr("ru", "channels", c["id"])
        return {
            "gate": g, "name": GATE_NAMES[g], "name_ru": tr("ru", "gates", g),
            "center": GATE_CENTER[g], "center_ru": tr("ru", "centers", GATE_CENTER[g]), "channels": chans,
        }
    if kind == "channel":
        parts = [int(x) for x in re.findall(r"\d+", id)]
        ch = CHANNEL_BY_KEY.get(frozenset(parts)) if len(parts) == 2 else None
        if not ch:
            return {"error": f"No channel {id}"}
        a, b, n, c, sub = ch
        return {
            "id": f"{a}-{b}", "name": n, "name_ru": tr("ru", "channels", f"{a}-{b}"),
            "circuit": c, "circuit_ru": tr("ru", "circuits", c),
            "sub_circuit": sub, "sub_circuit_ru": tr("ru", "sub_circuits", sub),
            "gates": [
                {"gate": x, "name": GATE_NAMES[x], "name_ru": tr("ru", "gates", x), "center": GATE_CENTER[x]}
                for x in (a, b)
            ],
        }
    key = id.replace(" ", "")
    ru_names = {tr("ru", "centers", c).lower(): c for c in CENTER_GATES}
    match = next((c for c in CENTER_GATES if c.lower() == key.lower()), None) or ru_names.get(id.strip().lower())
    if not match:
        return {"error": f"Unknown center. Use one of: {', '.join(CENTER_GATES)}"}
    return {
        "center": match, "names": {"en": CENTER_NAMES[match], "ru": tr("ru", "centers", match)},
        "gates": CENTER_GATES[match],
        "channels": [f"{a}-{b}" for a, b, *_ in CHANNELS if match in (GATE_CENTER[a], GATE_CENTER[b])],
    }


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
