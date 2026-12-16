#!/usr/bin/env bash
# Abfahrten – Installation für den aktuellen Benutzer (Fedora, Ubuntu/Debian)
set -euo pipefail

APP_ID="de.andreasrohr.Abfahrten"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB="$HOME/.local/lib/abfahrten"
BIN="$HOME/.local/bin"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

echo "==> Systempakete prüfen"
if ! /usr/bin/python3 -c "import gi; gi.require_version('Gtk', '4.0'); gi.require_version('Adw', '1')" 2>/dev/null; then
    if command -v dnf >/dev/null; then
        sudo dnf install -y python3 python3-gobject gtk4 libadwaita
    elif command -v apt-get >/dev/null; then
        sudo apt-get update
        sudo apt-get install -y python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
    else
        echo "Unbekannte Distribution – bitte PyGObject, GTK4 und libadwaita selbst installieren."
    fi
else
    echo "   ✓ PyGObject, GTK4 und libadwaita sind schon da"
fi

echo "==> Programm nach $LIB kopieren"
mkdir -p "$LIB"
rm -rf "$LIB/abfahrten"
cp -r "$SRC/abfahrten" "$LIB/"
find "$LIB/abfahrten" -name '__pycache__' -prune -exec rm -rf {} +

echo "==> Starter, Menüeintrag und Symbol anlegen"
mkdir -p "$BIN" "$APPS" "$ICONS"
cat > "$BIN/abfahrten" <<LAUNCH
#!/usr/bin/env bash
export PYTHONPATH="$LIB\${PYTHONPATH:+:\$PYTHONPATH}"
exec /usr/bin/python3 -m abfahrten "\$@"
LAUNCH
chmod +x "$BIN/abfahrten"

cp "$SRC/abfahrten/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICONS/"
sed "s|@BIN@|$BIN|g" "$SRC/data/$APP_ID.desktop.in" > "$APPS/$APP_ID.desktop"
update-desktop-database "$APPS" >/dev/null 2>&1 || true
gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true

echo
echo "Fertig! „Abfahrten“ findest du jetzt in der Aktivitäten-Übersicht"
echo "oder startest es im Terminal mit:  abfahrten"
