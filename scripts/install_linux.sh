#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="\${PYTHON:-python3}"
DATA_ROOT="\${XDG_DATA_HOME:-$HOME/.local/share}"
APP_HOME="$DATA_ROOT/zephyron"
RUNTIME="$APP_HOME/runtime"
APPLICATIONS="$DATA_ROOT/applications"
DESKTOP_FILE="$APPLICATIONS/zephyron.desktop"
EXECUTABLE="$RUNTIME/bin/zephyron"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python 3 was not found. Install Python 3.10 or newer first." >&2
  exit 1
fi

"$PYTHON_BIN" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit("Zephyron requires Python 3.10 or newer.")
PY

mkdir -p "$APP_HOME" "$APPLICATIONS"
if [ ! -x "$RUNTIME/bin/python" ]; then
  "$PYTHON_BIN" -m venv "$RUNTIME"
fi

"$RUNTIME/bin/python" -m pip install --upgrade pip
"$RUNTIME/bin/python" -m pip install "\${ROOT}[all-documents]"

if ! "$RUNTIME/bin/python" -c 'import tkinter' >/dev/null 2>&1; then
  echo "Warning: Tkinter is not installed for this Python interpreter."
  echo "Install your distribution's python3-tk/python3-tkinter package to use the GUI."
fi

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Zephyron AI
GenericName=Local Document Assistant
Comment=Search local documents and ask a local language model
Exec="$EXECUTABLE" gui
TryExec="$EXECUTABLE"
Icon=accessories-text-editor
Terminal=false
Categories=Office;Utility;
StartupNotify=true
EOF
chmod 644 "$DESKTOP_FILE"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPLICATIONS" >/dev/null 2>&1 || true
fi

echo
echo "Zephyron AI has been installed for the current user."
echo "Launch from your desktop application menu or run:"
echo "  $EXECUTABLE gui"
echo
echo "Your local database remains in:"
echo "  $APP_HOME/knowledge.sqlite3"
echo "Ollama is separate. Install/start Ollama and pull a chat model before asking questions."
