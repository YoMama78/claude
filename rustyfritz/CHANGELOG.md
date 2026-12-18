# Changelog – RustyFritz

Alle Änderungen an RustyFritz. Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.0.0] – 2026-12-18

### Neu
- Erste Version: **FritzInfo 1.5.2 komplett in Rust neu geschrieben** (gtk4-rs, libadwaita). Alle Reiter wie im Original – Internet mit Live-Durchsatz, DNS-Servern samt Betreiber und DNS over TLS sowie „Aus Sicht des Internets“, DOCSIS mit Pegeldiagrammen und Bewertung, LAN, WLAN, Ereignisse, Verbrauch und System.
- Designs Hell, Dunkel und Gruvbox (Standard) mit denselben Paletten wie FritzInfo; App-Stile haben Vorrang vor einem eigenen `~/.config/gtk-4.0/gtk.css`.
- Beim ersten Start übernimmt RustyFritz die Verbindungsdaten von FritzInfo (Konfiguration und Passwort aus dem Schlüsselbund) und speichert sie nach erfolgreicher Verbindung als eigene Einstellungen.
- `rustyfritz --check` ruft alle Bereiche im Terminal ab und gibt sie samt Rohdaten als JSON aus.
- Reiter-Icons sind ins Programm eingebettet; RustyFritz läuft auch direkt aus dem Build-Ordner.
- Über-Dialog mit Entwickler, GPL 3.0, Knopf „Quellcode auf GitHub“ und Hinweis auf Claude AI.

### Geändert
- Gegenüber FritzInfo: Kanal-Überschriften im Reiter DOCSIS lauten jetzt korrekt „… – 32 Kanäle“ statt „Kanale“.
