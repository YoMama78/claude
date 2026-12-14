#!/usr/bin/env bash
# Keep-Notizen – Installation für den aktuellen Benutzer (Fedora, Ubuntu/Debian)
set -euo pipefail

APP_ID="de.andreasrohr.KeepNotizen"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB="$HOME/.local/lib/keep-notizen"
BIN="$HOME/.local/bin"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

echo "==> Systempakete installieren (sudo)"
if command -v dnf >/dev/null; then
    sudo dnf install -y python3 python3-gobject gtk4 libadwaita libsecret webkitgtk6.0 librsvg2
elif command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y python3 python3-venv python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 \
        gir1.2-secret-1 librsvg2-common
    # WebKit ist optional (Anmeldung direkt im App-Fenster)
    sudo apt-get install -y gir1.2-webkit-6.0 || echo "   (gir1.2-webkit-6.0 nicht verfügbar – Anmeldung dann per Token)"
else
    echo "Unbekannte Distribution – bitte PyGObject, GTK4, libadwaita und libsecret selbst installieren."
fi

echo "==> Programm nach $LIB kopieren"
mkdir -p "$LIB"
rm -rf "$LIB/keep_notizen"
cp -r "$SRC/keep_notizen" "$LIB/"
find "$LIB/keep_notizen" -name '__pycache__' -prune -exec rm -rf {} +

echo "==> Python-Umgebung mit gkeepapi einrichten"
if [ ! -x "$LIB/venv/bin/python" ]; then
    python3 -m venv --system-site-packages "$LIB/venv"
fi
"$LIB/venv/bin/python" -m pip install --quiet --upgrade pip
"$LIB/venv/bin/python" -m pip install --quiet --upgrade -r "$SRC/requirements.txt"

echo "==> Starter, Menüeintrag und Symbol anlegen"
mkdir -p "$BIN" "$APPS" "$ICONS"
cat > "$BIN/keep-notizen" <<LAUNCH
#!/usr/bin/env bash
export PYTHONPATH="$LIB\${PYTHONPATH:+:\$PYTHONPATH}"
exec "$LIB/venv/bin/python" -m keep_notizen "\$@"
LAUNCH
chmod +x "$BIN/keep-notizen"

cp "$SRC/keep_notizen/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICONS/"
sed "s|@BIN@|$BIN|g" "$SRC/data/$APP_ID.desktop.in" > "$APPS/$APP_ID.desktop"
update-desktop-database "$APPS" >/dev/null 2>&1 || true
gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true

echo
echo "Fertig! „Keep-Notizen“ findest du jetzt in der Aktivitäten-Übersicht"
echo "oder startest es im Terminal mit:  keep-notizen"
