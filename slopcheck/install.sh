#!/usr/bin/env bash
# SlopCheck – Installation für den aktuellen Benutzer (Fedora, Ubuntu/Debian)
set -euo pipefail

APP_ID="de.andreasrohr.SlopCheck"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB="$HOME/.local/lib/slopcheck"
BIN="$HOME/.local/bin"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor/scalable/apps"
TOOL="$DATA/slopcheck/c2patool"
TOOL_VERSION="0.27.23"
TOOL_URL="https://github.com/contentauth/c2pa-rs/releases/download/c2patool-v$TOOL_VERSION/c2patool-v$TOOL_VERSION-x86_64-unknown-linux-gnu.tar.gz"
TOOL_SHA="7b8a09f85eeb4c8fe96ce00ffb6985209ebbb05fc39d6c13224a8b33547ba2a4"
VENV="$DATA/slopcheck/venv"
# Erkennungsmodelle, auf einen festen Stand gepinnt: GPTTrace (CC BY-SA 4.0) und haywoodsloan (Apache 2.0)
GPT_URL="https://huggingface.co/nakas/gpttrace-cf-vit-ft-v1/resolve/207a51024ecfba7c6c1e5839cb3fdf80dc4b8ac1/onnx/model_int8.onnx"
GPT_SHA="9eeafb1e166965d02071f276effe2e054162908e9ff2896fd557a6768ca5e452"
HAY_URL="https://huggingface.co/SoldadoXara/ai-image-detector-deploy-ONNX/resolve/0df8696b5db0ab5bd72baeab571fec55d65128e7/onnx/model_uint8.onnx"
HAY_SHA="d82dad26ccecdd63d425188ccbbd5be4767b719ab801d549b9683e0123290937"

if ! { command -v exiftool >/dev/null && /usr/bin/python3 -c 'import gi; gi.require_version("Adw", "1")' 2>/dev/null; }; then
    echo "==> Systempakete installieren (sudo)"
    if command -v dnf >/dev/null; then
        sudo dnf install -y python3-gobject gtk4 libadwaita perl-Image-ExifTool
    elif command -v apt-get >/dev/null; then
        sudo apt-get update
        sudo apt-get install -y python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 libimage-exiftool-perl
    else
        echo "Unbekannte Distribution – bitte PyGObject, GTK4, libadwaita und exiftool selbst installieren."
    fi
fi

echo "==> Programm nach $LIB kopieren"
mkdir -p "$LIB" "$BIN" "$APPS" "$ICONS" "$DATA/slopcheck"
rm -rf "$LIB/slopcheck"
cp -r "$SRC/slopcheck" "$LIB/"
find "$LIB/slopcheck" -name '__pycache__' -prune -exec rm -rf {} +

echo "==> Starter, Menüeintrag und Symbol anlegen"
cat > "$BIN/slopcheck" <<LAUNCH
#!/usr/bin/env bash
export PYTHONPATH="$LIB\${PYTHONPATH:+:\$PYTHONPATH}"
exec /usr/bin/python3 -m slopcheck "\$@"
LAUNCH
chmod +x "$BIN/slopcheck"
cp "$SRC/slopcheck/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICONS/"
sed "s|@BIN@|$BIN|g" "$SRC/data/$APP_ID.desktop.in" > "$APPS/$APP_ID.desktop"
update-desktop-database "$APPS" >/dev/null 2>&1 || true
gtk-update-icon-cache -q -t "$DATA/icons/hicolor" >/dev/null 2>&1 || true

setup_c2pa() {
    if ! "$TOOL" --version 2>/dev/null | grep -qx "c2patool $TOOL_VERSION"; then
        local tar="$DATA/slopcheck/c2patool.tar.gz"
        curl -fL --progress-bar -o "$tar" "$TOOL_URL" || { rm -f "$tar"; return 1; }
        echo "$TOOL_SHA  $tar" | sha256sum -c --status || { rm -f "$tar"; return 1; }
        tar -xzf "$tar" -O c2patool/c2patool > "$TOOL" || return 1
        chmod +x "$TOOL"
        rm -f "$tar"
    fi
    # Beim Prüfen nichts aus dem Netz nachladen: kein Bild verrät so, dass es geöffnet wurde
    echo '{"version": 1, "verify": {"remote_manifest_fetch": false, "ocsp_fetch": false}}' \
        > "$DATA/slopcheck/settings.json"
}

echo "==> C2PA-Prüfung einrichten (c2patool, etwa 12 MB Download)"
if setup_c2pa; then
    if "$TOOL" --settings "$DATA/slopcheck/settings.json" init trust; then
        echo "   ✓ C2PA-Prüfung ist bereit"
    else
        echo "   – Vertrauensliste nicht geladen: „Herkunft belegt“ ist so nicht möglich. install.sh erneut starten."
    fi
else
    echo "   – c2patool ließ sich nicht einrichten (nur x86_64, Internet nötig). Metadaten werden trotzdem geprüft."
fi

# Eigene Umgebung wie bei der Bildwerkstatt: onnxruntime gibt es für ganz neue Python-Versionen oft erst später
fetch_model() {   # Ziel, Adresse, Prüfsumme
    echo "$3  $1" | sha256sum -c --status 2>/dev/null && return 0
    curl -fL --progress-bar -o "$1.teil" "$2" || { rm -f "$1.teil"; return 1; }
    echo "$3  $1.teil" | sha256sum -c --status || { rm -f "$1.teil"; return 1; }
    mv "$1.teil" "$1"
}

setup_models() {
    local py
    if ! "$VENV/bin/python" -c 'import numpy, onnxruntime, PIL' 2>/dev/null; then
        for py in python3 python3.14 python3.13 python3.12 python3.11; do
            command -v "$py" >/dev/null || continue
            rm -rf "$VENV"
            "$py" -m venv "$VENV" \
                && "$VENV/bin/pip" install -q --disable-pip-version-check --only-binary :all: numpy onnxruntime pillow 2>/dev/null \
                && break
        done
        "$VENV/bin/python" -c 'import numpy, onnxruntime, PIL' 2>/dev/null || return 1
    fi
    fetch_model "$DATA/slopcheck/gpttrace.onnx" "$GPT_URL" "$GPT_SHA" \
        && fetch_model "$DATA/slopcheck/haywood.onnx" "$HAY_URL" "$HAY_SHA"
}

echo "==> Erkennungsmodelle einrichten (einmalig etwa 220 MB, dazu die Python-Umgebung)"
if setup_models; then
    echo "   ✓ Erkennungsmodelle sind bereit"
else
    rm -rf "$VENV"
    echo "   – Modelle ließen sich nicht einrichten, alles andere funktioniert."
    echo "     Meist fehlt das Internet oder ein Python, für das es onnxruntime gibt. Danach install.sh erneut starten."
fi

echo
echo "Fertig! „SlopCheck“ findest du jetzt in der Aktivitäten-Übersicht,"
echo "im Kontextmenü „Öffnen mit“ oder im Terminal mit:  slopcheck [Bild]"
