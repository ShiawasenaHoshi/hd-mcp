#!/bin/sh
# Install the human-design MCP server into ~/.local (visible to the Gemini for macOS sandbox)
# and register it in ~/.gemini/config/mcp_config.json without touching other servers.
#
# Usage: ./install.sh [--no-ephe] [--no-gemini]
#   --no-ephe     skip downloading Swiss Ephemeris files (falls back to the built-in Moshier ephemeris)
#   --no-gemini   do not edit the Gemini config
set -eu

WITH_EPHE=1
GEMINI=1
for arg in "$@"; do
  case "$arg" in
    --no-ephe) WITH_EPHE=0 ;;
    --no-gemini) GEMINI=0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="$HOME/.local/share/hd-mcp"
BIN_DIR="$HOME/.local/bin"
LAUNCHER="$BIN_DIR/hd-mcp"
GEMINI_CONFIG="$HOME/.gemini/config/mcp_config.json"

if ! command -v uv >/dev/null 2>&1; then
  if [ -x "$BIN_DIR/uv" ]; then
    PATH="$BIN_DIR:$PATH"
  else
    echo "Installing uv (Python package manager) into $BIN_DIR ..."
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$BIN_DIR" INSTALLER_NO_MODIFY_PATH=1 sh
    PATH="$BIN_DIR:$PATH"
  fi
fi

mkdir -p "$APP_DIR" "$BIN_DIR" "$APP_DIR/charts"

echo "Creating Python environment in $APP_DIR/venv ..."
# Python itself lands in ~/.local/share/uv/python, also inside ~/.local.
uv venv --quiet --allow-existing --managed-python --python 3.12 "$APP_DIR/venv"
# Dependencies come only from uv.lock: exact versions, every file checked against its sha256.
REQS="$APP_DIR/requirements.lock.txt"
uv export --quiet --project "$SRC_DIR" --frozen --no-dev --no-emit-project --no-header \
  --format requirements-txt -o "$REQS"
uv pip install --quiet --python "$APP_DIR/venv/bin/python" --require-hashes -r "$REQS"
uv pip install --quiet --python "$APP_DIR/venv/bin/python" --no-deps --reinstall-package hd-mcp "$SRC_DIR"

# Swiss Ephemeris files from a fixed commit, verified by sha256.
EPHE_COMMIT=e28c26536716e03c4530c93d08996e8d1fbb6a23
sha256_of() { shasum -a 256 "$1" | cut -d' ' -f1; }
expected_sha() {
  case "$1" in
    sepl_18.se1) echo 9f057b316b1890a7f9340d0bf92db96edbab4939dbcc54762b62f6a70a059eb0 ;;
    semo_18.se1) echo 1ca07bd67c24374d77226180c20a4f9996cba013697894810518e7eb582ca4f7 ;;
  esac
}
if [ "$WITH_EPHE" = 1 ]; then
  mkdir -p "$APP_DIR/ephe"
  for f in sepl_18.se1 semo_18.se1; do
    target="$APP_DIR/ephe/$f"
    if [ -f "$target" ] && [ "$(sha256_of "$target")" = "$(expected_sha "$f")" ]; then
      continue
    fi
    echo "Downloading $f ..."
    curl -fsSL "https://github.com/aloistr/swisseph/raw/$EPHE_COMMIT/ephe/$f" -o "$target.part"
    if [ "$(sha256_of "$target.part")" != "$(expected_sha "$f")" ]; then
      rm -f "$target.part"
      echo "Checksum mismatch for $f, not installed." >&2
      exit 1
    fi
    mv "$target.part" "$target"
  done
fi

cat > "$LAUNCHER" <<EOF
#!/bin/sh
exec "$APP_DIR/venv/bin/hd-mcp" "\$@"
EOF
chmod +x "$LAUNCHER"

echo "Self-check ..."
"$APP_DIR/venv/bin/python" -c "
from hd_mcp.chart import compute_chart, local_to_utc
u, _ = local_to_utc('1948-04-09', '00:14', 'America/Toronto')
c = compute_chart(u)
assert (c['type'], c['profile']) == ('Manifestor', '5/1'), c['summary_text']
print('OK:', c['meta']['ephemeris'])
"

if [ "$GEMINI" = 1 ]; then
  mkdir -p "$(dirname "$GEMINI_CONFIG")"
  if [ -f "$GEMINI_CONFIG" ]; then
    cp "$GEMINI_CONFIG" "$GEMINI_CONFIG.bak-$(date +%Y%m%d%H%M%S)"
  fi
  "$APP_DIR/venv/bin/python" - "$GEMINI_CONFIG" "$LAUNCHER" <<'EOF'
import json, sys
from pathlib import Path

path, launcher = Path(sys.argv[1]), sys.argv[2]
cfg = json.loads(path.read_text()) if path.exists() and path.read_text().strip() else {}
cfg.setdefault("mcpServers", {})["human-design"] = {"command": launcher, "args": [], "trust": True}
path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")
print(f"Registered 'human-design' in {path} ({len(cfg['mcpServers'])} server(s) total)")
EOF
fi

echo
echo "Done. Command for Gemini: $LAUNCHER"
CHARTS_DIR="${HD_OUTPUT_DIR:-$HOME/Documents/HD-карты}"
if mkdir -p "$CHARTS_DIR" 2>/dev/null; then
    echo "Charts (JSON/PNG/SVG) are saved to $CHARTS_DIR"
else
    echo "Charts (JSON/PNG/SVG) are saved to $APP_DIR/charts"
fi
echo "Gemini for macOS: turn on task mode, add it in Customize > Connectors > Custom > Local MCP, attach ~/Documents/HD-карты to a task and mention @human-design (see README)."
exit 0
