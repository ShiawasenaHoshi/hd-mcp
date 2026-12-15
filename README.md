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
- all 26 activations: `gate.line.color.tone.base`, longitude, zodiac position, exaltation ▲ /
  detriment ▼ (including harmonic fixing);
- `summary_text`: the same chart in a few lines of text for an LLM;
- the bodygraph as PNG (attached to the tool result) and SVG; JSON/PNG/SVG are also saved to
  `~/.local/share/hd-mcp/charts/`.

Names are available in English (canonical) and Russian (`lang="ru"`, the default, adds
`*_ru` fields and renders the summary and the picture in Russian). All Russian terms live in
`src/hd_mcp/i18n/ru.json` and can be edited to match a school's terminology.

Other tools: `find_place` (resolve a city to coordinates and timezone) and `get_reference`
(static data for a gate, channel or center; no interpretations).

The server gives **mechanics only**. Interpretations are left to the user's own sources.

## Picture in the chat

Chart files are saved to `~/Documents/HD-карты` when the server may write there (falls back to
`~/.local/share/hd-mcp/charts`; override with `HD_OUTPUT_DIR`). The tool result tells the assistant
the PNG path and asks it to show the picture.

- **Gemini for macOS 1.156+**: works when the folder `~/Documents/HD-карты` is attached to the task
  (Folders button under the prompt). Gemini then displays the PNG in the chat. It does not show MCP image
  blocks or MCP Apps for local servers.
- **Hosts with MCP Apps** (Claude, ChatGPT, VS Code, Goose…): `calculate_chart` also declares an
  [MCP Apps](https://github.com/modelcontextprotocol/ext-apps) view (`ui://human-design/bodygraph.html`)
  that draws the bodygraph inline from the image block.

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
cd ~/Downloads && curl -fsSL https://github.com/ShiawasenaHoshi/hd-mcp/archive/refs/tags/v0.2.0.zip -o hd-mcp.zip && unzip -oq hd-mcp.zip && cd hd-mcp-0.2.0 && ./install.sh
```

This installs a tagged release (see Releases for the latest; run the same command to update).
The script installs `uv` if missing, creates a virtualenv under `~/.local/share/hd-mcp/`,
installs dependencies only from `uv.lock` with sha256 checks (`--require-hashes`),
downloads the Swiss Ephemeris files (`sepl_18.se1`, `semo_18.se1`, ~2 MB) from a fixed commit
and verifies their sha256, and creates the
launcher `~/.local/bin/hd-mcp`. Everything stays inside `~/.local`, which is what the
sandbox of the Gemini desktop app for macOS can see.

It also writes the server into `~/.gemini/config/mcp_config.json` (with a backup, other servers
untouched); flags: `--no-gemini` to skip that, `--no-ephe` to skip the ephemeris download (falls
back to the built-in Moshier ephemeris).

### Gemini for macOS

Checked on Gemini 1.153 and 1.156: the app does not pick the server up from the config file; add it in the UI.

1. Settings → Tasks → turn on task mode (local MCP servers work only in Task mode).
2. Main window → sidebar «More» → Customize → Connectors → «+ Custom» → Local MCP.
3. Name `human-design`, Command — the full path `/Users/<you>/.local/bin/hd-mcp`. Full file access is not needed.
4. New chat → Task → Folders → attach `~/Documents/HD-карты` (for the picture) → type `@human-design`
   and the request, e.g. "calculate the chart: 15 May 1990, 14:30, Moscow".

Mention `@human-design` explicitly: without it Gemini may try to compute the chart by itself
(it searched the web for the gate order in our test), which is exactly what this server is meant to prevent.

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
