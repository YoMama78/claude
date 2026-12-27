# Claude-Limits

GNOME-Shell-Erweiterung (GNOME 51), die das Restkontingent deines Claude-Abos anzeigt: in der oberen Leiste das 5-Stunden-Limit als Ring, im Popup zusätzlich das 7-Tage-Limit.

Ein Klick auf den Ring öffnet das Popup, ein Klick auf das Claude-Symbol öffnet Claude Desktop (falls installiert).

![Menü in Hell und Gruvbox](screenshots/designs.png)

Stand: Version 1.2.0 (Aufnahme mit erfundenen Werten)

## Installation

```sh
./install.sh
```

Danach ab- und wieder anmelden und `gnome-extensions enable claude-limits@yomama78.github.io` aufrufen.

## Wie es funktioniert

Die Erweiterung liest den Anmeldetoken von Claude Code aus `~/.claude/.credentials.json` (nur lesend) und schickt ihn ausschließlich an `api.anthropic.com`. Abgefragt wird alle 5 Minuten und beim Öffnen des Popups, höchstens einmal pro Minute.

Die Schnittstelle ist nicht offiziell dokumentiert und kann sich jederzeit ändern. Ist der Token abgelaufen, erneuert ihn erst Claude Code wieder.

## Test

```sh
gjs -m test.js
```

## Lizenz

GPL 3.0, siehe [`LICENSE`](LICENSE). Realisiert von Andreas Rohr mit Claude AI.
