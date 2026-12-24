# Changelog

Alle wichtigen Änderungen am Theme „Adwaita Accent“ stehen hier. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.1.1] – 2026-12-13

### Geändert
- Die `userContent.css` ist keine Option mehr, sondern für das Adressbuch nötig: Die Adressbuch-Seite behandelt Thunderbird wie Webinhalt, die `userChrome.css` erreicht sie nicht. Nur die Beschreibung in der README ist angepasst, die Dateien selbst sind unverändert.
- Die Versionsnummer in `manifest.json` und `.xpi` stand noch auf 1.0 und ist auf 1.1.1 angeglichen (nachgetragen am 2026-12-24).

## [1.1] – 2026-12-13

### Neu
- `userContent.css` mit der Regel für „Neuer Kontakt“, weil die `userChrome.css` das Adressbuch nicht erreicht.

### Geändert
- „Neuer Kontakt“ im Adressbuch erscheint jetzt in der GNOME-Akzentfarbe mit weißem Text (wie die hervorgehobene Aktion in libadwaita). Der Button blieb vorher grau, weil keine Regel für ihn existierte.

## [1.0] – 2026-12-13

### Neu
- Thunderbird-Theme „Adwaita Accent“ im Stil von libadwaita mit automatischem Wechsel zwischen Hell- und Dunkelmodus (folgt dem System).
- `userChrome.css`: übernimmt die in GNOME gewählte Akzentfarbe für Schaltflächen, Auswahl in der Nachrichtenliste, Zähler für Ungelesene, Fokusrahmen, Tab-Linie, Links und Kalender-Seitenleiste. Ohne verfügbare Akzentfarbe gilt das GNOME-Standardblau.
- Abgerundete Schaltflächen, Eingabefelder, Tabs und Menüs sowie dezente Hover-Zustände wie in libadwaita.
