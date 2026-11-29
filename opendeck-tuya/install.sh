#!/usr/bin/env bash
# Installiert das Tuya-Schalter-Plugin für OpenDeck.
set -euo pipefail
cd "$(dirname "$0")"
PLUGIN=io.github.tuyaled.switch.sdPlugin

if [ ! -d "$HOME/.local/share/tuya-led/tuya_led" ]; then
  echo "FEHLER: Die LED-Steuerung ist nicht installiert (~/.local/share/tuya-led)." >&2
  echo "Bitte zuerst deren install.sh ausführen." >&2
  exit 1
fi

SUDO=""
[ "$(id -u)" -ne 0 ] && SUDO="sudo"
. /etc/os-release 2>/dev/null || true
echo "==> websocket-client"
case " ${ID:-} ${ID_LIKE:-} " in
  *" fedora "*|*" rhel "*|*" centos "*) $SUDO dnf install -y python3-websocket-client ;;
  *" debian "*|*" ubuntu "*)            $SUDO apt-get install -y python3-websocket ;;
  *) echo "    Bitte das Python-Paket „websocket-client“ selbst installieren." ;;
esac

if [ -d "$HOME/.var/app/me.amankhanna.opendeck" ]; then
  echo "HINWEIS: OpenDeck-Flatpak gefunden. Das Plugin braucht das System-Python mit tinytuya"
  echo "         und läuft deshalb nur mit der nativen OpenDeck-Version (RPM/AppImage)."
fi

DEST="$HOME/.config/opendeck/plugins"
mkdir -p "$DEST"
rm -rf "${DEST:?}/$PLUGIN"
cp -r "$PLUGIN" "$DEST/"
chmod +x "$DEST/$PLUGIN/tuya-switch" "$DEST/$PLUGIN/plugin.py"

echo "Fertig: $DEST/$PLUGIN"
echo "Jetzt OpenDeck neu starten. Die Aktion findest du in der Kategorie „Tuya“."
