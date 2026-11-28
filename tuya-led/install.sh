#!/usr/bin/env bash
# Installiert die LED-Steuerung für den aktuellen Benutzer (~/.local).
set -euo pipefail
cd "$(dirname "$0")"

echo "==> Systempakete (Fedora)"
sudo dnf install -y python3-gobject gtk4 libadwaita python3-requests python3-cryptography python3-colorama python3-pip python3-qrcode python3-paho-mqtt python3-aiohttp gstreamer1-plugins-good gstreamer1-plugins-bad-free gstreamer1-plugin-openh264 glib-networking

echo "==> Optional: GStreamer-Bildausgabe für GTK4 (schnelleres Kamerabild)"
sudo dnf install -y gstreamer1-plugin-gtk4 || echo "   (nicht verfügbar – die App nutzt dann ihre eigene Bildausgabe)"

echo "==> tinytuya, Smart-Life-SDK, python-kasa (Tapo) und pywizlight (WiZ)"
python3 -m pip install --user --upgrade tinytuya tuya-device-sharing-sdk "python-kasa>=0.8" "pywizlight>=0.6.7"

echo "==> python-miio (Xiaomi-Ventilatoren)"
# python-miio zieht das alte C-Modul netifaces mit, das sich unter neuem Python oft nicht
# bauen lässt. Die App braucht es nicht – dann ohne Abhängigkeiten installieren und nur
# die tatsächlich benötigten Pakete nachholen.
if ! python3 -m pip install --user --upgrade python-miio 2>/dev/null; then
    echo "    (vollständige Installation fehlgeschlagen – installiere ohne netifaces)"
    python3 -m pip install --user --upgrade --no-deps python-miio
    python3 -m pip install --user --upgrade appdirs attrs click construct croniter \
        cryptography defusedxml pytz PyYAML zeroconf
fi

echo "==> Programmdateien"
DEST="$HOME/.local/share/tuya-led"
rm -rf "$DEST"
mkdir -p "$DEST" "$HOME/.local/bin" "$HOME/.local/share/applications"
cp -r tuya_led diagnose.py "$DEST/"

cat > "$HOME/.local/bin/tuya-led" <<LAUNCHER
#!/usr/bin/env bash
cd "$DEST" && exec python3 -m tuya_led "\$@"
LAUNCHER
chmod +x "$HOME/.local/bin/tuya-led"

install -m 644 data/io.github.TuyaLED.desktop "$HOME/.local/share/applications/"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo "Fertig. Starten über das GNOME-Menü („LED-Steuerung“) oder mit: tuya-led"
