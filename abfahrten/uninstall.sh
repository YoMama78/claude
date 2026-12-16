#!/usr/bin/env bash
# Entfernt Abfahrten. Mit --alles werden auch Favoriten und Einstellungen gelöscht.
set -euo pipefail
APP_ID="de.andreasrohr.Abfahrten"
rm -rf "$HOME/.local/lib/abfahrten"
rm -f "$HOME/.local/bin/abfahrten" \
      "$HOME/.local/share/applications/$APP_ID.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/$APP_ID.svg"
update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
if [ "${1:-}" = "--alles" ]; then
    rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/abfahrten"
    echo "Programm, Favoriten und Einstellungen entfernt."
else
    echo "Programm entfernt. Favoriten und Einstellungen bleiben erhalten (zum Löschen: ./uninstall.sh --alles)."
fi
