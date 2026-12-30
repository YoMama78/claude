#!/usr/bin/env bash
# Entfernt SlopCheck samt c2patool und Modellen. Mit --alles werden auch die Einstellungen gelöscht.
set -euo pipefail
APP_ID="de.andreasrohr.SlopCheck"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -rf "$HOME/.local/lib/slopcheck" "$DATA/slopcheck"
rm -f "$HOME/.local/bin/slopcheck" "$DATA/applications/$APP_ID.desktop" \
      "$DATA/icons/hicolor/scalable/apps/$APP_ID.svg"
update-desktop-database "$DATA/applications" >/dev/null 2>&1 || true
if [ "${1:-}" = "--alles" ]; then
    rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/slopcheck"
    echo "Programm und Einstellungen entfernt."
else
    echo "Programm entfernt. Einstellungen bleiben erhalten (zum Löschen: ./uninstall.sh --alles)."
fi
