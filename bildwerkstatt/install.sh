#!/usr/bin/env bash
# Bildwerkstatt – Installation für den aktuellen Benutzer (Fedora, Ubuntu/Debian)
set -euo pipefail

APP_ID="de.andreasrohr.Bildwerkstatt"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB="$HOME/.local/lib/bildwerkstatt"
BIN="$HOME/.local/bin"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor/scalable/apps"
MODEL="$DATA/bildwerkstatt/isnet-general-use.onnx"
MODEL_URL="https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"
MODEL_SHA="60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a"
UPSCALE_DIR="$DATA/bildwerkstatt/realesrgan"
UPSCALE_URL="https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip"
UPSCALE_SHA="e5aa6eb131234b87c0c51f82b89390f5e3e642b7b70f2b9bbe95b6a285a40c96"

if ! /usr/bin/python3 -c 'import cairo, PIL, gi; gi.require_foreign("cairo"); gi.require_version("Adw", "1")' 2>/dev/null; then
    echo "==> Systempakete installieren (sudo)"
    if command -v dnf >/dev/null; then
        sudo dnf install -y python3-gobject python3-cairo python3-pillow gtk4 libadwaita
    elif command -v apt-get >/dev/null; then
        sudo apt-get update
        sudo apt-get install -y python3-gi python3-gi-cairo python3-pil python3-venv gir1.2-gtk-4.0 gir1.2-adw-1
    else
        echo "Unbekannte Distribution – bitte PyGObject, pycairo, Pillow, GTK4 und libadwaita selbst installieren."
    fi
fi

echo "==> Programm nach $LIB kopieren"
mkdir -p "$LIB" "$BIN" "$APPS" "$ICONS" "$DATA/bildwerkstatt"
rm -rf "$LIB/bildwerkstatt"
cp -r "$SRC/bildwerkstatt" "$LIB/"
find "$LIB/bildwerkstatt" -name '__pycache__' -prune -exec rm -rf {} +

echo "==> Starter, Menüeintrag und Symbol anlegen"
cat > "$BIN/bildwerkstatt" <<LAUNCH
#!/usr/bin/env bash
export PYTHONPATH="$LIB\${PYTHONPATH:+:\$PYTHONPATH}"
exec /usr/bin/python3 -m bildwerkstatt "\$@"
LAUNCH
chmod +x "$BIN/bildwerkstatt"
cp "$SRC/bildwerkstatt/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICONS/"
sed "s|@BIN@|$BIN|g" "$SRC/data/$APP_ID.desktop.in" > "$APPS/$APP_ID.desktop"
update-desktop-database "$APPS" >/dev/null 2>&1 || true
gtk-update-icon-cache -q -t "$DATA/icons/hicolor" >/dev/null 2>&1 || true

# onnxruntime gibt es für ganz neue Python-Versionen oft erst Monate später – deshalb eine eigene Umgebung
# mit der ersten Version, für die ein fertiges Paket da ist
setup_cutout() {
    local venv="$DATA/bildwerkstatt/venv" py
    if ! "$venv/bin/python" -c 'import onnxruntime, PIL' 2>/dev/null; then
        for py in python3 python3.14 python3.13 python3.12 python3.11; do
            command -v "$py" >/dev/null || continue
            rm -rf "$venv"
            "$py" -m venv "$venv" \
                && "$venv/bin/pip" install -q --disable-pip-version-check --only-binary :all: onnxruntime pillow 2>/dev/null \
                && break
        done
        "$venv/bin/python" -c 'import onnxruntime, PIL' 2>/dev/null || return 1
    fi
    if ! echo "$MODEL_SHA  $MODEL" | sha256sum -c --status 2>/dev/null; then
        curl -fL --progress-bar -o "$MODEL.teil" "$MODEL_URL" || return 1
        echo "$MODEL_SHA  $MODEL.teil" | sha256sum -c --status || { rm -f "$MODEL.teil"; return 1; }
        mv "$MODEL.teil" "$MODEL"
    fi
}

echo "==> Freistellen einrichten (KI-Modell, einmalig etwa 180 MB, dazu die Python-Umgebung)"
if setup_cutout; then
    echo "   ✓ Freistellen ist bereit"
else
    echo "   – Freistellen ließ sich nicht einrichten, alles andere funktioniert."
    echo "     Meist fehlt ein Python, für das es onnxruntime gibt, z. B.: sudo dnf install python3.12"
    echo "     Danach install.sh noch einmal starten."
fi

# Real-ESRGAN als fertiges Programm (Vulkan, Grafikkarte); behalten werden nur Programm und Foto-Modell.
# Der Ordner muss „models“ heißen, das Programm erkennt die Modelle am Pfad
setup_upscale() {
    [ -x "$UPSCALE_DIR/realesrgan-ncnn-vulkan" ] && [ -f "$UPSCALE_DIR/models/realesrgan-x4plus.bin" ] && return 0
    local zip="$DATA/bildwerkstatt/realesrgan.zip"
    curl -fL --progress-bar -o "$zip" "$UPSCALE_URL" || { rm -f "$zip"; return 1; }
    echo "$UPSCALE_SHA  $zip" | sha256sum -c --status || { rm -f "$zip"; return 1; }
    rm -rf "$UPSCALE_DIR"
    mkdir -p "$UPSCALE_DIR/models"
    /usr/bin/python3 - "$zip" "$UPSCALE_DIR" <<'PY' || { rm -f "$zip"; return 1; }
import sys, zipfile
from pathlib import Path
src, dst = sys.argv[1], Path(sys.argv[2])
with zipfile.ZipFile(src) as z:
    for name in ("realesrgan-ncnn-vulkan", "models/realesrgan-x4plus.bin", "models/realesrgan-x4plus.param"):
        (dst / name).write_bytes(z.read(name))
(dst / "realesrgan-ncnn-vulkan").chmod(0o755)
PY
    rm -f "$zip"
}

echo "==> Hochskalieren einrichten (Real-ESRGAN, einmalig etwa 45 MB Download)"
if setup_upscale; then
    echo "   ✓ Hochskalieren ist bereit (braucht Vulkan, unter Fedora das Paket vulkan-loader)"
else
    echo "   – Hochskalieren ließ sich nicht einrichten, alles andere funktioniert."
    echo "     Meist fehlt die Internetverbindung. Danach install.sh noch einmal starten."
fi

echo
echo "Fertig! „Bildwerkstatt“ findest du jetzt in der Aktivitäten-Übersicht,"
echo "im Kontextmenü „Öffnen mit“ oder im Terminal mit:  bildwerkstatt [Bild]"
