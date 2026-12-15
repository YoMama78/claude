#!/usr/bin/env bash
# Konverter – Installation für den aktuellen Benutzer (Fedora, Ubuntu/Debian)
set -euo pipefail

APP_ID="de.andreasrohr.Konverter"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB="$HOME/.local/lib/konverter"
BIN="$HOME/.local/bin"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

# Einzeln installieren, damit ein fehlendes Zusatzpaket nicht alles abbricht
try_install() {
    for pkg in "$@"; do
        if command -v dnf >/dev/null; then
            sudo dnf install -y "$pkg" >/dev/null 2>&1 && echo "   ✓ $pkg" || echo "   – $pkg nicht verfügbar"
        else
            sudo apt-get install -y "$pkg" >/dev/null 2>&1 && echo "   ✓ $pkg" || echo "   – $pkg nicht verfügbar"
        fi
    done
}

echo "==> Systempakete installieren (sudo)"
if command -v dnf >/dev/null; then
    sudo dnf install -y python3 python3-gobject gtk4 libadwaita
    # ffmpeg: vorhandenes ffmpeg (auch aus RPM Fusion) nicht ersetzen
    command -v ffmpeg >/dev/null || try_install ffmpeg-free
    try_install ImageMagick ImageMagick-heic poppler-utils libheif-tools libjxl-utils pandoc
    # Kontextmenü in Nautilus
    try_install nautilus-python
    # PDF → Dokument: Texterkennung für Scans (Deutsch und Englisch)
    try_install ocrmypdf tesseract-langpack-deu tesseract-langpack-eng
    # PDF aus Dokumenten: typst ist klein und schnell, WeasyPrint als Ersatz
    try_install typst
    command -v typst >/dev/null || try_install weasyprint
    # Tabellen, Präsentationen und Office-Layouts: LibreOffice (vorhandenes RPM oder Flatpak genügt)
    if ! command -v soffice >/dev/null && ! flatpak info org.libreoffice.LibreOffice >/dev/null 2>&1; then
        try_install libreoffice-writer libreoffice-calc libreoffice-impress
    fi
    # PDF „Layout wie Original“ braucht den PDF-Import von LibreOffice (beim Flatpak schon dabei)
    command -v soffice >/dev/null && try_install libreoffice-pdfimport
elif command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
    try_install ffmpeg imagemagick poppler-utils libheif-examples libjxl-tools pandoc weasyprint python3-nautilus \
        ocrmypdf tesseract-ocr-deu tesseract-ocr-eng
    if ! command -v soffice >/dev/null && ! flatpak info org.libreoffice.LibreOffice >/dev/null 2>&1; then
        try_install libreoffice-writer libreoffice-calc libreoffice-impress
    fi
else
    echo "Unbekannte Distribution – bitte PyGObject, GTK4, libadwaita, ffmpeg und ImageMagick selbst installieren."
fi

echo "==> Programm nach $LIB kopieren"
mkdir -p "$LIB"
rm -rf "$LIB/konverter"
cp -r "$SRC/konverter" "$LIB/"
find "$LIB/konverter" -name '__pycache__' -prune -exec rm -rf {} +

echo "==> Starter, Menüeintrag und Symbol anlegen"
mkdir -p "$BIN" "$APPS" "$ICONS"
cat > "$BIN/konverter" <<LAUNCH
#!/usr/bin/env bash
export PYTHONPATH="$LIB\${PYTHONPATH:+:\$PYTHONPATH}"
exec /usr/bin/python3 -m konverter "\$@"
LAUNCH
chmod +x "$BIN/konverter"

cp "$SRC/konverter/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICONS/"
sed "s|@BIN@|$BIN|g" "$SRC/data/$APP_ID.desktop.in" > "$APPS/$APP_ID.desktop"
update-desktop-database "$APPS" >/dev/null 2>&1 || true
gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true

echo "==> Kontextmenü für Nautilus einrichten"
NEXT="$HOME/.local/share/nautilus-python/extensions"
mkdir -p "$NEXT"
sed -e "s|@LIB@|$LIB|" -e "s|@BIN@|$BIN/konverter|" "$SRC/nautilus/konverter-nautilus.py" > "$NEXT/konverter-nautilus.py"
# Merken, welche Formate gehen – das Menü zeigt nur diese
PYTHONPATH="$LIB" /usr/bin/python3 -c "from konverter.engine import Tools; Tools().write_cache()" || true

echo
echo "Fertig! „Konverter“ findest du jetzt in der Aktivitäten-Übersicht,"
echo "im Kontextmenü „Öffnen mit“ oder startest es im Terminal mit:  konverter [Dateien …]"
echo "Was installiert ist, zeigt die App unter Menü → Werkzeuge und Formate."
echo
echo "Kontextmenü: Rechtsklick auf Dateien → „Umwandeln in“. Dafür Nautilus einmal neu starten:"
echo "    nautilus -q"
if ! /usr/bin/python3 -c "import gi; gi.require_version('Nautilus', '4.0')" 2>/dev/null \
   && ! /usr/bin/python3 -c "import gi; gi.require_version('Nautilus', '4.1')" 2>/dev/null; then
    echo "Hinweis: nautilus-python fehlt noch – ohne das Paket erscheint der Menüeintrag nicht."
fi
