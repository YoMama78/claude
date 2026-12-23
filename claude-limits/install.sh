#!/bin/sh
# Kopiert die Erweiterung in den Benutzerordner.
set -e
cd "$(dirname "$0")"
ziel="$HOME/.local/share/gnome-shell/extensions/claude-limits@yomama78.github.io"
mkdir -p "$ziel"
cp metadata.json extension.js limits.js stylesheet.css LICENSE "$ziel/"
cp -r icons "$ziel/"
echo "Installiert. Einmal ab- und wieder anmelden, dann: gnome-extensions enable claude-limits@yomama78.github.io"
