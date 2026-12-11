# Changelog – FritzInfo

Alle Änderungen an FritzInfo. Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.0.1] – 2026-12-11

### Behoben
- Verbrauch: Der Onlinezähler brach mit „Keine Antwort … timed out“ ab. Die App fragt die Seiten der Weboberfläche (DOCSIS, Ereignisse, Onlinezähler) jetzt nacheinander statt gleichzeitig ab, wartet bis zu 45 Sekunden und versucht es bei einer Zeitüberschreitung einmal erneut.

### Geändert
- Verbrauch: Ist der Onlinezähler nicht erreichbar, bleibt das Live-Datenvolumen der laufenden Verbindung trotzdem sichtbar; der Fehler steht oben mit „Erneut versuchen“.
- Fehlermeldungen bei Zeitüberschreitung nennen jetzt die Wartezeit und die betroffene Seite.

## [1.0.0] – 2026-12-11

### Neu
- GTK4/libadwaita-App mit sechs Reitern und eigenen Icons: Internet, DOCSIS, LAN, WLAN, Ereignisse, Verbrauch; bei schmalem Fenster Reiterleiste unten.
- Internet: Verbindungsstatus, Zugangsart, bereitgestellte Geschwindigkeit, öffentliche IPv4/IPv6, Präfix, DNS, Box-Infos und ein Live-Diagramm für Download/Upload.
- DOCSIS: alle Down- und Upstream-Kanäle (3.0 und 3.1) mit Frequenz, Modulation, Pegel, MSE/MER, Latenz und Fehlerzählern, Pegeldiagramme mit Ampelbewertung nach üblichen Richtwerten.
- LAN und WLAN: Geräte mit IP, MAC, Port bzw. Signalstärke, Band und Datenrate; Funknetze; Suche und inaktive Geräte einblendbar.
- Ereignisse: Protokoll nach Tagen gruppiert mit Kategorien-Filter und Suche.
- Verbrauch: Onlinezähler (Heute bis Vormonat) als Diagramm und Tabelle, Datenvolumen der laufenden Verbindung live.
- Passwort im GNOME-Schlüsselbund, Demo-Modus (`--demo`), Rohdaten-Ansicht zur Diagnose.
- Installationsskript für Fedora, Debian/Ubuntu, Arch und openSUSE.
- Technik: TR-064 mit Digest-Auth und Login an der Weboberfläche (PBKDF2, Fallback MD5) nur mit der Python-Standardbibliothek; simulierte FRITZ!Box zum Testen (`tools/mockbox.py`).
