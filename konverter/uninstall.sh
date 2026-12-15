#!/usr/bin/env bash
# Entfernt Konverter. Mit --alles werden auch die Einstellungen gelöscht.
set -euo pipefail
APP_ID="de.andreasrohr.Konverter"
rm -rf "$HOME/.local/lib/konverter"
rm -f "$HOME/.local/bin/konverter" \
      "$HOME/.local/share/applications/$APP_ID.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/$APP_ID.svg" \
      "$HOME/.local/share/nautilus-python/extensions/konverter-nautilus.py"
update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
if [ "${1:-}" = "--alles" ]; then
    rm -rf "$HOME/.config/konverter" "${XDG_CACHE_HOME:-$HOME/.cache}/konverter"
    echo "Programm und Einstellungen entfernt."
else
    echo "Programm entfernt. Einstellungen bleiben erhalten (zum Löschen: ./uninstall.sh --alles)."
fi
