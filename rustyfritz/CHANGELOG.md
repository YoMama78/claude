# Changelog – RustyFritz

Alle Änderungen an RustyFritz. Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [Unveröffentlicht]

### Geändert
- Screenshots in der README mit der aktuellen Version neu aufgenommen; an der App selbst ändert sich nichts.

## [1.0.1] – 2026-12-18

### Behoben
- Reiter LAN und WLAN blieben leer mit „Keine Antwort von „192.168.178.1“ innerhalb von 10 s.“. Ursache: Die Zeitgrenze von 10 Sekunden galt für die ganze Anfrage samt Anmeldung, die FRITZ!Box erzeugt die Geräteliste aber erst auf Anfrage und braucht dafür bei vielen Geräten länger. Die Zeitgrenze gilt jetzt wie in FritzInfo je Verbindungsaufbau und Lesevorgang; Geräteliste, WLAN-Geräteliste und Ereignisprotokoll dürfen bis zu 45 Sekunden brauchen.
- Verbindungen zur Box werden nicht mehr wiederverwendet (wie in FritzInfo). Die TR-064-Schnittstelle schließt offene Verbindungen teils stillschweigend, eine wiederverwendete Verbindung lief dann in die Zeitüberschreitung.
- Hakt der WLAN-Teil (Funknetze, Signalstärken), zeigt die App die Geräte trotzdem an; was nicht klappte, steht in den Rohdaten unter „Geräte › wlan_fehler“.

### Geändert
- Fehlermeldungen nennen den betroffenen Bereich, z. B. „… innerhalb von 45 s. (Geräteliste)“.

## [1.0.0] – 2026-12-18

### Neu
- Erste Version: **FritzInfo 1.5.2 komplett in Rust neu geschrieben** (gtk4-rs, libadwaita). Alle Reiter wie im Original – Internet mit Live-Durchsatz, DNS-Servern samt Betreiber und DNS over TLS sowie „Aus Sicht des Internets“, DOCSIS mit Pegeldiagrammen und Bewertung, LAN, WLAN, Ereignisse, Verbrauch und System.
- Designs Hell, Dunkel und Gruvbox (Standard) mit denselben Paletten wie FritzInfo; App-Stile haben Vorrang vor einem eigenen `~/.config/gtk-4.0/gtk.css`.
- Beim ersten Start übernimmt RustyFritz die Verbindungsdaten von FritzInfo (Konfiguration und Passwort aus dem Schlüsselbund) und speichert sie nach erfolgreicher Verbindung als eigene Einstellungen.
- `rustyfritz --check` ruft alle Bereiche im Terminal ab und gibt sie samt Rohdaten als JSON aus.
- Reiter-Icons sind ins Programm eingebettet; RustyFritz läuft auch direkt aus dem Build-Ordner.
- Über-Dialog mit Entwickler, GPL 3.0, Knopf „Quellcode auf GitHub“ und Hinweis auf Claude AI.

### Geändert
- Kanal-Überschriften im Reiter DOCSIS lauten korrekt „… – 32 Kanäle“ (in FritzInfo ab 1.5.3 ebenso behoben).
