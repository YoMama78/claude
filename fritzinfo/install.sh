#!/usr/bin/env bash
# FritzInfo – Installation für Fedora, Debian/Ubuntu und Arch.
#   ./install.sh            installiert für den aktuellen Benutzer (~/.local)
#   ./install.sh --system   installiert systemweit nach /usr/local (mit sudo)
#   ./install.sh --uninstall [--system]
set -euo pipefail

APP_ID="io.github.fritzinfo.FritzInfo"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="user"; ACTION="install"
for a in "$@"; do
  case "$a" in
    --system) MODE="system" ;;
    --uninstall) ACTION="uninstall" ;;
    --no-deps) NO_DEPS=1 ;;
    *) echo "Unbekannte Option: $a"; exit 1 ;;
  esac
done

if [[ $MODE == system ]]; then
  PREFIX=/usr/local; SUDO=sudo
else
  PREFIX="$HOME/.local"; SUDO=""
fi
LIB="$PREFIX/share/fritzinfo"; BIN="$PREFIX/bin"
APPS="$PREFIX/share/applications"; ICONS="$PREFIX/share/icons/hicolor/scalable/apps"

if [[ $ACTION == uninstall ]]; then
  $SUDO rm -rf "$LIB" "$BIN/fritzinfo" "$APPS/$APP_ID.desktop" "$ICONS/$APP_ID.svg"
  echo "FritzInfo wurde entfernt. Einstellungen liegen noch in ~/.config/fritzinfo."
  exit 0
fi

install_deps() {
  if command -v dnf >/dev/null; then
    sudo dnf install -y python3-gobject gtk4 libadwaita libsecret \
      iputils traceroute bind-utils whois
  elif command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 \
      gir1.2-secret-1 librsvg2-common iputils-ping traceroute dnsutils whois
  elif command -v pacman >/dev/null; then
    sudo pacman -S --needed --noconfirm python-gobject gtk4 libadwaita libsecret \
      iputils traceroute bind whois
  elif command -v zypper >/dev/null; then
    sudo zypper install -y python3-gobject python3-gobject-cairo typelib-1_0-Gtk-4_0 \
      typelib-1_0-Adw-1 typelib-1_0-Secret-1 iputils traceroute bind-utils whois
  else
    echo "Paketmanager nicht erkannt – bitte PyGObject, GTK 4, libadwaita (≥ 1.5) und libsecret selbst installieren."
  fi
}
[[ -z ${NO_DEPS:-} ]] && install_deps

python3 - <<'PY' || { echo "Fehler: GTK 4 / libadwaita ≥ 1.5 für Python nicht gefunden."; exit 1; }
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Adw
assert (Adw.get_major_version(), Adw.get_minor_version()) >= (1, 5), "libadwaita zu alt"
print(f"libadwaita {Adw.get_major_version()}.{Adw.get_minor_version()} gefunden")
PY

$SUDO mkdir -p "$LIB" "$BIN" "$APPS" "$ICONS"
$SUDO rm -rf "$LIB/fritzinfo"
$SUDO cp -r "$SRC/fritzinfo" "$LIB/"
$SUDO find "$LIB" -name '__pycache__' -prune -exec rm -rf {} +
$SUDO install -m 755 "$SRC/fritzinfo-launcher" "$LIB/fritzinfo-launcher"
$SUDO tee "$BIN/fritzinfo" >/dev/null <<SH
#!/bin/sh
FRITZINFO_LIB="$LIB" exec python3 "$LIB/fritzinfo-launcher" "\$@"
SH
$SUDO chmod 755 "$BIN/fritzinfo"
$SUDO install -m 644 "$SRC/data/$APP_ID.desktop" "$APPS/$APP_ID.desktop"
$SUDO install -m 644 "$SRC/fritzinfo/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICONS/$APP_ID.svg"
command -v update-desktop-database >/dev/null && $SUDO update-desktop-database "$APPS" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && $SUDO gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" 2>/dev/null || true

echo
echo "FritzInfo ist installiert. Start über das App-Menü oder mit:  fritzinfo"
echo "Ohne FRITZ!Box ausprobieren:                                 fritzinfo --demo"
[[ $MODE == user && ":$PATH:" != *":$HOME/.local/bin:"* ]] && \
  echo "Hinweis: ~/.local/bin ist nicht im PATH – ggf. neu anmelden."
exit 0
