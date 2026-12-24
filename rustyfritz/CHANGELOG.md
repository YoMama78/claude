# Changelog – RustyFritz

Alle Änderungen an RustyFritz. Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [Unveröffentlicht]

### Geändert
- Projektstruktur in der README um `src/backend.rs` ergänzt.
- `tools/screenshots.sh` nimmt die Bilder jetzt von selbst unsichtbar und mit der Schrift Adwaita Sans auf (braucht `xvfb-run`). Bisher öffnete GTK die Fenster trotz `xvfb-run` in der laufenden Wayland-Sitzung. An der App selbst ändert sich nichts.
- Alle Screenshots in der README mit diesem Skript neu aufgenommen, damit sie zueinander passen (die Reiterzeile ist darin etwas höher als in den bisherigen Bildern).

## [1.1.0] – 2026-12-21

### Neu
- Neuer Reiter **Tools** (Terminal-Icon) mit Netzwerk-Tools wie in FritzInfo 1.6.0: **Ping**, **Traceroute**, **DNS-Abfrage mit dig**, **nslookup**, **Rückwärtssuche** (Reverse-Lookup) und **whois**. Die Ausgabe erscheint live, lässt sich kopieren und leeren. Laufende Befehle kann man mit „Stopp“ abbrechen; `ping` zeigt dabei noch seine Statistik.
- Tools: Einstellungen je Werkzeug, z. B. Anzahl und IPv4/IPv6 bei Ping, maximale Sprünge bei Traceroute sowie Eintragstyp und eigener DNS-Server bei dig und nslookup.
- Tools: Zielvorschläge per Listenknopf, darunter die FRITZ!Box, die aktuell genutzten DNS-Server mit Betreiber und die öffentliche IPv4 der Box.
- Tools: Fehlt ein Programm, nennt die App den passenden Installationsbefehl für die Distribution. Ist `traceroute` nicht installiert, nutzt sie `tracepath`.
- Im Demo-Modus zeigen die Tools Beispielausgaben.

### Geändert
- Die Reiter stehen jetzt in einer eigenen Zeile unter der Kopfleiste, damit alle acht Titel voll lesbar bleiben. In der Kopfleiste steht dafür der Name der verbundenen FRITZ!Box. Die Mindestbreite des Fensters liegt bei 640 px, und unter 900 px wandern die Reiter nach unten.
- `install.sh` installiert zusätzlich ping, traceroute, dig/nslookup und whois.
- Alle Screenshots neu aufgenommen (Schrift Adwaita Sans), neues Bild `tools.png`.

### Sicherheit
- Die Tools starten Programme ohne Shell mit fester Argumentliste. Ziele und DNS-Server werden vorher geprüft, sodass Eingaben weder als Option (`-…`) noch als weiterer Befehl wirken können.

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
