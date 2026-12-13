# Adwaita Accent – libadwaita-Theme für Thunderbird

Klassisches Theme im Stil von libadwaita (GNOME): helle, flache Kopfleisten, abgerundete Schaltflächen und Menüs, dezente Hover-Zustände. Stand: Version 1.1.1.

- **Automatisch hell und dunkel:** Das Theme folgt der Systemeinstellung von GNOME. Dafür enthält die `manifest.json` einen hellen (`theme`) und einen dunklen Teil (`dark_theme`).
- **GNOME-Akzentfarbe:** Die `userChrome.css` nutzt die CSS-Farbe `AccentColor`. Thunderbird liest sie aus der Akzentfarbe, die in GNOME unter **Einstellungen → Erscheinungsbild** gewählt ist. Fehlt sie, gilt das GNOME-Standardblau `#3584e4`.

## Wo die Akzentfarbe erscheint

Primäre Schaltflächen (auch „Neuer Kontakt“ im Adressbuch), Auswahl in der Nachrichtenliste, Zähler für ungelesene Nachrichten, Fokusrahmen von Eingabefeldern, Linie am aktiven Tab, Links, Textauswahl, Häkchen und Schalter sowie „heute“ und der ausgewählte Tag in der Termine-Seitenleiste. Ordnerliste und Menüs bleiben wie in libadwaita dezent grau.

## Installation

1. **Theme installieren:** In Thunderbird Add-ons und Themes öffnen (`Strg+Shift+A`), auf das Zahnrad klicken, **Add-on aus Datei installieren…** wählen und `adwaita-accent-thunderbird.xpi` auswählen. Danach unter **Themes** aktivieren.
2. **userChrome.css (für Akzentfarbe und Feinschliff):**
   1. Unter **Einstellungen → Allgemein → Konfiguration bearbeiten** `toolkit.legacyUserProfileCustomizations.stylesheets` auf `true` setzen.
   2. Über **Hilfe → Weitere Informationen zur Fehlerbehebung → Profilordner öffnen** den Profilordner öffnen.
   3. Dort einen Ordner `chrome` anlegen und `userChrome.css` hineinkopieren.
   4. Thunderbird komplett neu starten.

3. **userContent.css (für das Adressbuch):** Die Adressbuch-Seite behandelt Thunderbird wie Webinhalt, die `userChrome.css` erreicht sie nicht. Damit „Neuer Kontakt“ in der Akzentfarbe erscheint, `userContent.css` zusätzlich in denselben `chrome`-Ordner legen und Thunderbird neu starten.

Ohne `userChrome.css` funktioniert der automatische Hell/Dunkel-Wechsel, die Akzentfarbe bleibt dann aber Blau.

## Hinweise

- Das Manifest-Theme kann die Akzentfarbe nicht dynamisch übernehmen, deshalb stehen dort feste Blautöne (`#3584e4` hell, `#78aeed` dunkel). Die `userChrome.css` überschreibt sie mit `AccentColor`.
- Ob `AccentColor` die GNOME-Farbe liefert, hängt von der Thunderbird-Version ab. Thunderbird liest sie über das XDG-Desktop-Portal (`org.freedesktop.appearance`, `accent-color`). Wenn sich die Farbe bei dir nicht ändert, ist eine ältere Version oder eine aktivierte Fingerprinting-Schutzfunktion (`privacy.resistFingerprinting`) die wahrscheinliche Ursache.
- Die Farben entsprechen den Werten von libadwaita ab Version 1.6 (GNOME 47).
- Die Selektoren in der `userChrome.css` hängen von der Thunderbird-Version ab und sind nicht für jede Version getestet.
- Wer das Manifest ändert, muss die `.xpi` neu packen (sie enthält nur die `manifest.json`).

## Projektstruktur

```
adwaita-thunderbird/
├── README.md, CHANGELOG.md
├── manifest.json                   Theme-Quelle (hell und dunkel)
├── adwaita-accent-thunderbird.xpi  fertig gepackt
├── userChrome.css                  Akzentfarbe, Menüs, Listen, Termine-Seitenleiste
└── userContent.css                 Regel für "Neuer Kontakt" im Adressbuch
```
