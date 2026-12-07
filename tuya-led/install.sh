#!/usr/bin/env bash
# Installiert die LED-Steuerung für den aktuellen Benutzer (~/.local).
# Unterstützt: Fedora (dnf) sowie Debian 13+ / Ubuntu 24.04+ und Ableger wie Linux Mint,
# Pop!_OS oder Zorin (apt). Andere Systeme: Pakete von Hand installieren, Rest läuft.
set -euo pipefail
cd "$(dirname "$0")"

# ---------------------------------------------------------------- System erkennen
. /etc/os-release 2>/dev/null || true
FAMILY=""
case " ${ID:-} ${ID_LIKE:-} " in
  *" fedora "*|*" rhel "*|*" centos "*) FAMILY=fedora ;;
  *" debian "*|*" ubuntu "*)            FAMILY=debian ;;
esac
echo "==> System: ${PRETTY_NAME:-unbekannt} (${FAMILY:-nicht erkannt})"

SUDO=""
[ "$(id -u)" -ne 0 ] && SUDO="sudo"

# ---------------------------------------------------------------- Systempakete
case "$FAMILY" in
  fedora)
    echo "==> Systempakete (dnf)"
    $SUDO dnf install -y python3-gobject gtk4 libadwaita python3-requests python3-cryptography \
        python3-colorama python3-pip python3-qrcode python3-paho-mqtt python3-aiohttp \
        gstreamer1-plugins-good gstreamer1-plugins-bad-free gstreamer1-plugin-openh264 \
        glib-networking libsecret
    echo "==> Optional: GStreamer-Bildausgabe für GTK4 (schnelleres Kamerabild)"
    $SUDO dnf install -y gstreamer1-plugin-gtk4 \
        || echo "    (nicht verfügbar – die App nutzt dann ihre eigene Bildausgabe)"
    ;;
  debian)
    echo "==> Systempakete (apt)"
    $SUDO apt-get update
    $SUDO apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 \
        gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 librsvg2-common \
        python3-requests python3-cryptography python3-colorama python3-pip python3-qrcode \
        python3-paho-mqtt python3-aiohttp gstreamer1.0-plugins-good gstreamer1.0-plugins-bad \
        gstreamer1.0-libav glib-networking desktop-file-utils gir1.2-secret-1
    echo "==> Optional: GStreamer-Bildausgabe für GTK4 (schnelleres Kamerabild)"
    $SUDO apt-get install -y gstreamer1.0-gtk4 2>/dev/null \
        || echo "    (nicht verfügbar – die App nutzt dann ihre eigene Bildausgabe)"
    ;;
  *)
    echo "HINWEIS: Unbekanntes System – bitte diese Pakete selbst installieren:"
    echo "  PyGObject (python3-gi), GTK 4, libadwaita ≥ 1.5 samt GObject-Introspection,"
    echo "  pip, requests, cryptography, colorama, qrcode, paho-mqtt, aiohttp,"
    echo "  GStreamer (good, bad, H.264), glib-networking und libsecret mit GObject-Introspection"
    echo "  (für den Schlüsselbund – ohne bleiben Kennwörter in ~/.config/tuya-led/)."
    ;;
esac

# ---------------------------------------------------------------- Python mit GTK finden
# Normalerweise ist das einfach python3. Ist python3 auf ein nachinstalliertes Python umgebogen
# (deadsnakes-PPA, pyenv, update-alternatives …), passt die GTK-Anbindung des Systems nicht
# dazu – dann das System-Python nehmen, für das PyGObject gebaut ist.
PY=python3
has_gi() { "$1" -c 'import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk' 2>/dev/null; }
if ! has_gi "$PY"; then
  for so in /usr/lib/python3/dist-packages/gi/_gi.cpython-3*-*.so /usr/lib64/python3*/site-packages/gi/_gi.cpython-3*-*.so; do
    [ -e "$so" ] || continue
    ver=$(basename "$so" | sed -E 's/^_gi\.cpython-3([0-9]+)-.*/3.\1/')
    if [ -x "/usr/bin/python$ver" ] && has_gi "/usr/bin/python$ver"; then
      PY="/usr/bin/python$ver"
      echo "==> python3 ist $(python3 --version 2>&1 | cut -d' ' -f2), GTK gibt es für $PY – nehme dieses"
      break
    fi
  done
fi
"$PY" -m pip --version >/dev/null 2>&1 || { echo "FEHLER: pip fehlt für $PY"; exit 1; }

# ---------------------------------------------------------------- GTK/libadwaita prüfen
echo "==> GTK 4 und libadwaita prüfen"
if ! "$PY" - <<'PY'
import sys
try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gtk
except Exception as exc:  # noqa: BLE001
    print(f"    FEHLER: GTK 4 / libadwaita nicht nutzbar: {exc}")
    sys.exit(1)
ver = (Adw.get_major_version(), Adw.get_minor_version())
print(f"    GTK {Gtk.get_major_version()}.{Gtk.get_minor_version()}, libadwaita {ver[0]}.{ver[1]}")
if ver < (1, 5):
    print("    FEHLER: libadwaita ist zu alt (mindestens 1.5 nötig, z. B. Ubuntu 24.04, "
          "Debian 13 oder Fedora 40).")
    sys.exit(1)
PY
then
  exit 1
fi

# ---------------------------------------------------------------- Python-Pakete
# Debian/Ubuntu sperren pip für das System-Python (PEP 668). Installiert wird nur für den
# eigenen Benutzer (~/.local) – dafür ist --break-system-packages nötig, die Systempakete
# bleiben unangetastet.
PIP=("$PY" -m pip install --user --upgrade)
if "$PY" -c 'import os, sysconfig, sys; sys.exit(0 if os.path.exists(os.path.join(sysconfig.get_path("stdlib"), "EXTERNALLY-MANAGED")) else 1)'; then
  PIP+=(--break-system-packages)
fi

echo "==> tinytuya, Smart-Life-SDK, python-kasa (Tapo) und pywizlight (WiZ)"
"${PIP[@]}" tinytuya tuya-device-sharing-sdk "python-kasa>=0.8" "pywizlight>=0.6.7"

echo "==> python-miio (Xiaomi-Ventilatoren)"
# python-miio zieht das alte C-Modul netifaces mit, das sich unter neuem Python oft nicht
# bauen lässt. Die App braucht es nicht – dann ohne Abhängigkeiten installieren und nur
# die tatsächlich benötigten Pakete nachholen.
if ! "${PIP[@]}" python-miio 2>/dev/null; then
    echo "    (vollständige Installation fehlgeschlagen – installiere ohne netifaces)"
    "${PIP[@]}" --no-deps python-miio
    "${PIP[@]}" appdirs attrs click construct croniter defusedxml pytz PyYAML zeroconf
fi

# ---------------------------------------------------------------- Programmdateien
echo "==> Programmdateien"
DEST="$HOME/.local/share/tuya-led"
rm -rf "$DEST"
mkdir -p "$DEST" "$HOME/.local/bin" "$HOME/.local/share/applications"
cp -r tuya_led diagnose.py "$DEST/"
# Gewähltes Python merken – das OpenDeck-Plugin startet damit
command -v "$PY" > "$DEST/python"

cat > "$HOME/.local/bin/tuya-led" <<LAUNCHER
#!/usr/bin/env bash
cd "$DEST" && exec $PY -m tuya_led "\$@"
LAUNCHER
chmod +x "$HOME/.local/bin/tuya-led"

# Absoluter Pfad im Starter: ~/.local/bin steht nach der ersten Installation oft erst nach
# einer neuen Anmeldung im PATH (z. B. bei Ubuntu).
sed "s|^Exec=tuya-led|Exec=$HOME/.local/bin/tuya-led|" data/io.github.TuyaLED.desktop \
    > "$HOME/.local/share/applications/io.github.TuyaLED.desktop"
chmod 644 "$HOME/.local/share/applications/io.github.TuyaLED.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo "Fertig. Starten über das Anwendungsmenü („LED-Steuerung“) oder mit: ~/.local/bin/tuya-led"
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) echo "Hinweis: ~/.local/bin ist noch nicht im PATH – nach einer neuen Anmeldung geht auch: tuya-led" ;;
esac
