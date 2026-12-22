#!/usr/bin/env bash
# Entfernt die Bildwerkstatt samt KI-Modellen. Mit --alles werden auch die Einstellungen gelöscht.
set -euo pipefail
APP_ID="de.andreasrohr.Bildwerkstatt"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -rf "$HOME/.local/lib/bildwerkstatt" "$DATA/bildwerkstatt"
rm -f "$HOME/.local/bin/bildwerkstatt" "$DATA/applications/$APP_ID.desktop" \
      "$DATA/icons/hicolor/scalable/apps/$APP_ID.svg"
update-desktop-database "$DATA/applications" >/dev/null 2>&1 || true
if [ "${1:-}" = "--alles" ]; then
    rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/bildwerkstatt"
    echo "Programm und Einstellungen entfernt."
else
    echo "Programm entfernt. Einstellungen bleiben erhalten (zum Löschen: ./uninstall.sh --alles)."
fi
