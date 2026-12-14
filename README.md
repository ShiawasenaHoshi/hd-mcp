# hd-mcp

A local [MCP](https://modelcontextprotocol.io) server that **calculates** a Human Design bodygraph
from birth date, local time and place, and hands it to an AI assistant as structured data
(JSON plus a compact text summary) and a picture.

Why: language models misread screenshots of bodygraphs (wrong gate numbers, missed channels,
guessed centers). A chart is fully determined by birth data, so it should be computed, not
recognized from pixels.

[Русская версия](README.ru.md)

## What it gives

`calculate_chart` returns:

- type, strategy, signature, not-self theme, authority, profile, definition;
- incarnation cross: angle, four gates and name (e.g. *Left Angle Cross of the Clarion*);
- variables: the four arrows (Determination, Environment, Motivation, Perspective) with side,
  top/bottom, direction, color (with name and left/right sub-type), tone, base, and cognition;
- defined and open centers, channels (with which side activates each gate), active and hanging gates;
- all 26 activations: `gate.line.color.tone.base`, longitude, zodiac position;
- `summary_text`: the same chart in a few lines of text for an LLM;
- the bodygraph as PNG (attached to the tool result) and SVG; JSON/PNG/SVG are also saved to
  `~/.local/share/hd-mcp/charts/`.

Names are available in English (canonical) and Russian (`lang="ru"`, the default, adds
`*_ru` fields and renders the summary and the picture in Russian). All Russian terms live in
`src/hd_mcp/i18n/ru.json` and can be edited to match a school's terminology.

Other tools: `find_place` (resolve a city to coordinates and timezone) and `get_reference`
(static data for a gate, channel or center; no interpretations).

The server gives **mechanics only**. Interpretations are left to the user's own sources.

## Picture in the chat (MCP Apps)

`calculate_chart` returns the PNG as an MCP image block and also declares an
[MCP Apps](https://github.com/modelcontextprotocol/ext-apps) view (`ui://human-design/bodygraph.html`)
that draws it inline. Hosts that support MCP Apps (Claude, ChatGPT, VS Code, Goose…) show the bodygraph in
the chat. Gemini for macOS 1.153 passes only the first text block of a local tool's result to the model and
does not render MCP Apps for custom local servers yet, so there the picture is only saved to disk
(the path is in the result).

## How it calculates

- Swiss Ephemeris (`pyswisseph`), tropical zodiac, true lunar node (mean node optional).
- Design moment: when the Sun was exactly 88° of longitude before its natal position.
- Mandala starts with gate 41 at 302° (2° Aquarius); lines, colors, tones and bases by equal division.
- Offline geocoding (GeoNames cities with 1000+ people, Russian and English names) and historical
  timezone rules via IANA tzdata (`zoneinfo`). Non-existent and repeated local times around DST
  changes are reported as warnings.

## Verification

- The chart of Ra Uru Hu (9 April 1948, 00:05 EST, Montréal) matches the official Jovian Archive
  calculator in full: all 26 activations, active gates and their sides, channels, centers, type,
  authority, profile, cross and variable directions (`PLR DLL`). See `test_full_chart_matches_jovian_archive`.
- Several more charts were checked against established HD software, including colors, tones and bases of the variables.
- The incarnation cross table is validated against the mandala (Earth opposite Sun; Design Sun
  16 gates back for Right Angle crosses, 15 for Juxtaposition and Left Angle).

## Install (macOS / Linux)

```bash
git clone https://github.com/ShiawasenaHoshi/hd-mcp && cd hd-mcp && ./install.sh
```

The script installs `uv` if missing, creates a virtualenv under `~/.local/share/hd-mcp/`,
downloads the Swiss Ephemeris files (`sepl_18.se1`, `semo_18.se1`, ~2 MB) and creates the
launcher `~/.local/bin/hd-mcp`. Everything stays inside `~/.local`, which is what the
sandbox of the Gemini desktop app for macOS can see.

It also writes the server into `~/.gemini/config/mcp_config.json` (with a backup, other servers
untouched); flags: `--no-gemini` to skip that, `--no-ephe` to skip the ephemeris download (falls
back to the built-in Moshier ephemeris).

### Gemini for macOS

Checked on Gemini 1.153: the app does not pick the server up from the config file; add it in the UI.

1. Settings → Tasks → turn on task mode (local MCP servers work only in Task mode).
2. Main window → sidebar «More» → Customize → Connectors → «+ Custom» → Local MCP.
3. Name `human-design`, Command `~/.local/bin/hd-mcp` written as a full path
   (e.g. `/Users/<you>/.local/bin/hd-mcp`). Full file access is not needed.
4. In a new chat switch to Task and ask, e.g. "calculate a Human Design chart: 15 May 1990, 14:30, Moscow".

Any other MCP client: run `~/.local/bin/hd-mcp` over stdio. For Claude Code:

```bash
claude mcp add human-design ~/.local/bin/hd-mcp
```

## Development

```bash
uv run pytest -q
uv run python scripts/try_client.py '{"birth_date":"1990-05-15","birth_time":"14:30","birth_place":"Moscow"}' /tmp/chart.png
```

`scripts/try_client.py` talks to the server over real stdio MCP.

## License

AGPL-3.0-or-later, because the Swiss Ephemeris is licensed under AGPL (or a commercial license).
Data sources and trademark notes: [NOTICE.md](NOTICE.md).
