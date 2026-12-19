#!/usr/bin/env bash
set -euo pipefail

DATA_ROOT="\${XDG_DATA_HOME:-$HOME/.local/share}"
APP_HOME="$DATA_ROOT/zephyron"
APPLICATIONS="$DATA_ROOT/applications"
DESKTOP_FILE="$APPLICATIONS/zephyron.desktop"

case "\${1:-}" in
  "")
    rm -f "$DESKTOP_FILE"
    echo "Removed the Zephyron desktop launcher."
    echo "The app runtime and local knowledge database were preserved."
    echo "To remove only the installed Python runtime, run:"
    echo "  $0 --remove-runtime"
    ;;
  --remove-runtime)
    rm -f "$DESKTOP_FILE"
    rm -rf "$APP_HOME/runtime"
    echo "Removed the Zephyron Python runtime and desktop launcher."
    echo "The local database and user data were preserved."
    ;;
  --help|-h)
    echo "Usage: $0 [--remove-runtime]"
    echo "Default: remove launcher only."
    echo "--remove-runtime: also remove the installed Python virtual environment."
    echo "The local database is never removed by this script."
    ;;
  *)
    echo "Unknown option: $1" >&2
    echo "Use --help for usage." >&2
    exit 2
    ;;
esac

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPLICATIONS" >/dev/null 2>&1 || true
fi
