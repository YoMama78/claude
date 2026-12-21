#!/usr/bin/env bash
# Screenshots aller Reiter im Demo-Modus (Design Gruvbox, 1060 px breit) plus designs.png
# (Reiter Internet in Hell, Dunkel, Gruvbox nebeneinander). Läuft mit eigenem HOME, damit
# die eigene Konfiguration unberührt bleibt. Startet sich selbst unsichtbar unter xvfb-run.
#   tools/screenshots.sh [ZIELORDNER]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
OUT="$(realpath -m "${1:-screenshots}")"
if [[ -z ${RUSTYFRITZ_XVFB:-} ]]; then
  command -v xvfb-run >/dev/null || { echo "xvfb-run fehlt (Fedora: xorg-x11-server-Xvfb)" >&2; exit 1; }
  # Ohne erzwungenes X11 nimmt GTK die laufende Wayland-Sitzung und öffnet dort sichtbare Fenster.
  exec env -u WAYLAND_DISPLAY RUSTYFRITZ_XVFB=1 GDK_BACKEND=x11 GTK_A11Y=none \
    GSETTINGS_BACKEND=memory GSK_RENDERER=cairo \
    xvfb-run -a -s "-screen 0 1920x1200x24 -dpi 96" "$PWD/tools/screenshots.sh" "$OUT"
fi
BIN=target/release/rustyfritz
[[ -x $BIN ]] || cargo build --release
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
export HOME="$TMP/home" XDG_CONFIG_HOME="$TMP/home/.config"
mkdir -p "$XDG_CONFIG_HOME/gtk-4.0"
printf '[Settings]\ngtk-font-name=Adwaita Sans 10\n' > "$XDG_CONFIG_HOME/gtk-4.0/settings.ini"
mkdir -p "$OUT"
"$BIN" --screenshots "$OUT" 1060 gruvbox internet,docsis,lan,wlan,events,usage,system,tools,dns
for d in light dark gruvbox; do
  "$BIN" --screenshots "$TMP/$d" 1060 "$d" internet
done
python3 - "$TMP" "$OUT/designs.png" <<'PY'
import sys
from PIL import Image
tmp, out = sys.argv[1], sys.argv[2]
ims = [Image.open(f"{tmp}/{d}/internet.png") for d in ("light", "dark", "gruvbox")]
w, h = ims[0].size
sheet = Image.new("RGB", (w * 3, h))
for i, im in enumerate(ims):
    sheet.paste(im, (i * w, 0))
sheet.resize((w * 3 // 2, h // 2), Image.LANCZOS).save(out)
print(out)
PY
