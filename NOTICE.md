# Notices

## License of this project

hd-mcp is free software under the GNU Affero General Public License v3.0 or later (see `LICENSE`).
It links to the Swiss Ephemeris through `pyswisseph`, which is available under the AGPL or the
Swiss Ephemeris Professional License; this project uses it under the AGPL.

## Third-party software and data

- **Swiss Ephemeris** © Astrodienst AG, Zürich. https://www.astro.com/swisseph/ — AGPL-3.0 or
  commercial license. Ephemeris files are downloaded by `install.sh` from
  https://github.com/aloistr/swisseph and are not included in this repository.
- **pyswisseph** — Python bindings to the Swiss Ephemeris, AGPL-3.0.
- **GeoNames** city data via `geonamescache` — GeoNames data is CC BY 4.0, https://www.geonames.org/.
- **timezonefinder** — MIT. Historical timezone rules come from the IANA tz database (public domain).
- **MCP Python SDK** — MIT.
- **resvg-py** — used to render PNG from SVG.

## Reference data

- Incarnation cross names and gates (`src/hd_mcp/ref/crosses.txt`) were compiled from public
  listings on humancharts.com and cross-checked with humandesign.zone, then validated against the
  mandala (one transcription error was corrected).
- Variable color names and left/right sub-types were compiled from public practitioner pages
  (see comments in `src/hd_mcp/data.py`).
- Line fixing (exalted / detriment planets per gate line, `src/hd_mcp/ref/fixing.tsv`) is taken
  from SharpAstrology.HumanDesign (https://github.com/CReizner/SharpAstrology.HumanDesign,
  `Utility/HumanDesignUtility.cs` at 5d95ece), cross-checked with hdkit (MIT) and the Rave I'Ching
  line texts. SharpAstrology.HumanDesign is distributed under the MIT License:

  > Copyright 2023 Christian Reizner
  >
  > Permission is hereby granted, free of charge, to any person obtaining a copy of this software
  > and associated documentation files (the "Software"), to deal in the Software without
  > restriction, including without limitation the rights to use, copy, modify, merge, publish,
  > distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
  > Software is furnished to do so, subject to the following conditions:
  >
  > The above copyright notice and this permission notice shall be included in all copies or
  > substantial portions of the Software.
  >
  > THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
  > BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
  > NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
  > DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
  > OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
- Gate, channel, center and other names are the standard terms of the system. Russian names in
  `src/hd_mcp/i18n/ru.json` are this project's translation.

## Trademarks

"Human Design" is used descriptively. "Rave BodyGraph", "Rave Mandala" and related marks are
trademarks of Jovian Archive Media Pte. Ltd. This project is not affiliated with or endorsed by
Jovian Archive. The bodygraph drawing here is an independent rendering.

The software calculates the mechanics of a chart only and gives no interpretations or advice.
