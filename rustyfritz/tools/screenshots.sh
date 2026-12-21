#!/usr/bin/env bash
# Screenshots aller Reiter im Demo-Modus (Design Gruvbox, 1060 px breit) plus designs.png
# (Reiter Internet in Hell, Dunkel, Gruvbox nebeneinander). Läuft mit eigenem HOME, damit
# die eigene Konfiguration unberührt bleibt. Ohne Bildschirm: mit xvfb-run starten.
#   tools/screenshots.sh [ZIELORDNER]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
OUT="$(realpath -m "${1:-screenshots}")"
BIN=target/release/rustyfritz
[[ -x $BIN ]] || cargo build --release
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
export HOME="$TMP/home"; mkdir -p "$HOME"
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
