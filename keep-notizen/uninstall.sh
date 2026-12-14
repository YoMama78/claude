#!/usr/bin/env bash
# Entfernt Keep-Notizen. Mit --alles werden auch Zugang und lokale Kopie gelöscht.
set -euo pipefail
APP_ID="de.andreasrohr.KeepNotizen"
rm -rf "$HOME/.local/lib/keep-notizen"
rm -f "$HOME/.local/bin/keep-notizen" \
      "$HOME/.local/share/applications/$APP_ID.desktop" \
      "$HOME/.local/share/icons/hicolor/scalable/apps/$APP_ID.svg"
if [ "${1:-}" = "--alles" ]; then
    secret-tool clear xdg:schema "$APP_ID" 2>/dev/null || true
    rm -rf "$HOME/.config/keep-notizen" "$HOME/.local/share/keep-notizen"
    echo "Programm, gespeicherter Zugang und lokale Notizkopie entfernt."
else
    echo "Programm entfernt. Zugang und lokale Kopie bleiben erhalten (zum Löschen: ./uninstall.sh --alles)."
fi
