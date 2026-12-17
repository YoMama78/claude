#!/usr/bin/env bash
# Entfernt den WLAN-Scanner. Mit --alles werden auch die Einstellungen gelöscht.
set -euo pipefail
APP_ID="de.andreasrohr.WlanScanner"
rm -rf "$HOME/.local/lib/wlan-scanner"
rm -f "$HOME/.local/bin/wlan-scanner" \
      "$HOME/.local/share/applications/$APP_ID.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/$APP_ID.svg"
update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
if [ "${1:-}" = "--alles" ]; then
    rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/wlan-scanner"
    echo "Programm und Einstellungen entfernt."
else
    echo "Programm entfernt. Einstellungen bleiben erhalten (zum Löschen: ./uninstall.sh --alles)."
fi
