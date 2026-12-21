#!/usr/bin/env bash
# RustyFritz – Bauen und Installieren für Fedora, Debian/Ubuntu, Arch und openSUSE.
#   ./install.sh            baut und installiert für den aktuellen Benutzer (~/.local)
#   ./install.sh --system   installiert systemweit nach /usr/local (mit sudo)
#   ./install.sh --no-deps  ohne Paketinstallation
#   ./install.sh --uninstall [--system]
set -euo pipefail

APP_ID="io.github.rustyfritz.RustyFritz"
MIN_RUST="1.92"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="user"; ACTION="install"; NO_DEPS=""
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
BIN="$PREFIX/bin"; APPS="$PREFIX/share/applications"; ICONS="$PREFIX/share/icons/hicolor/scalable/apps"

if [[ $ACTION == uninstall ]]; then
  $SUDO rm -f "$BIN/rustyfritz" "$APPS/$APP_ID.desktop" "$ICONS/$APP_ID.svg"
  rm -rf "$HOME/.cache/rustyfritz"
  echo "RustyFritz wurde entfernt. Einstellungen liegen noch in ~/.config/rustyfritz."
  exit 0
fi

install_deps() {
  if command -v dnf >/dev/null; then
    sudo dnf install -y cargo rust gcc gtk4-devel libadwaita-devel libsecret-devel \
      iputils traceroute bind-utils whois
  elif command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y cargo rustc build-essential pkg-config libgtk-4-dev libadwaita-1-dev \
      libsecret-1-dev librsvg2-common iputils-ping traceroute dnsutils whois
  elif command -v pacman >/dev/null; then
    sudo pacman -S --needed --noconfirm rust gcc pkgconf gtk4 libadwaita libsecret \
      iputils traceroute bind whois
  elif command -v zypper >/dev/null; then
    sudo zypper install -y cargo rust gcc pkgconf gtk4-devel libadwaita-devel libsecret-devel \
      iputils traceroute bind-utils whois
  else
    echo "Paketmanager nicht erkannt – bitte Rust (≥ $MIN_RUST), GTK 4, libadwaita (≥ 1.5) und libsecret samt Entwicklerpaketen selbst installieren."
  fi
}
[[ -z $NO_DEPS ]] && install_deps

# Rust-Version prüfen (gtk-rs braucht ein aktuelles Rust)
if ! command -v cargo >/dev/null; then
  echo "Fehler: cargo nicht gefunden. Rust installieren (Paketmanager oder https://rustup.rs)."; exit 1
fi
have="$(rustc --version | awk '{print $2}')"
if [[ "$(printf '%s\n%s\n' "$MIN_RUST" "$have" | sort -V | head -1)" != "$MIN_RUST" ]]; then
  echo "Fehler: Rust $have ist zu alt, gebraucht wird mindestens $MIN_RUST."
  echo "Aktuelles Rust für deinen Benutzer:  curl https://sh.rustup.rs -sSf | sh   (danach neu anmelden)"
  exit 1
fi
pkg-config --atleast-version=1.5 libadwaita-1 || { echo "Fehler: libadwaita ≥ 1.5 (Entwicklerpaket) nicht gefunden."; exit 1; }

echo "Baue RustyFritz (beim ersten Mal dauert das einige Minuten) …"
(cd "$SRC" && cargo build --release --locked)

$SUDO mkdir -p "$BIN" "$APPS" "$ICONS"
$SUDO install -m 755 "$SRC/target/release/rustyfritz" "$BIN/rustyfritz"
$SUDO install -m 644 "$SRC/data/$APP_ID.desktop" "$APPS/$APP_ID.desktop"
$SUDO install -m 644 "$SRC/data/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICONS/$APP_ID.svg"
command -v update-desktop-database >/dev/null && $SUDO update-desktop-database "$APPS" 2>/dev/null || true
command -v gtk-update-icon-cache >/dev/null && $SUDO gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" 2>/dev/null || true

echo
echo "RustyFritz ist installiert. Start über das App-Menü oder mit:  rustyfritz"
echo "Ohne FRITZ!Box ausprobieren:                                  rustyfritz --demo"
[[ $MODE == user && ":$PATH:" != *":$HOME/.local/bin:"* ]] && \
  echo "Hinweis: ~/.local/bin ist nicht im PATH – ggf. neu anmelden."
exit 0
