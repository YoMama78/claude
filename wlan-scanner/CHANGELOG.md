# Changelog – WLAN-Scanner

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.1.0] – 2026-12-17

### Neu
- Spaltenbreiten und Spaltenreihenfolge der Netzliste werden gespeichert: Wer eine Spalte breiter zieht oder verschiebt, findet sie beim nächsten Start genauso wieder (gespeichert kurz nach der Änderung und beim Schließen in `~/.config/wlan-scanner/settings.json`).
- Menü → Spalten zurücksetzen stellt die ursprünglichen Breiten und die Reihenfolge wieder her.
- Ein maximiertes Fenster startet wieder maximiert.

### Behoben
- Das Fenster wurde bei jedem Start um 10 Pixel kleiner, weil die gespeicherte Größe ohne den Fensterschatten gemessen wurde. Gespeichert wird jetzt die Standardgröße des Fensters, die GTK beim Größenziehen mitführt.

## [1.0.0] – 2026-12-17

### Neu
- Erste Version, angelehnt an Sparrow-wifi: Scan aller Funknetze ohne Root-Rechte über NetworkManager (`nmcli`) und den Scan-Speicher des Kernels (`iw … scan dump`); beide Quellen werden je BSSID zusammengeführt.
- Netzliste mit SSID, BSSID, Hersteller (IEEE-OUI-Liste), Band, Kanal, Kanalbreite, Signal (Balken und dBm), Sicherheit, WLAN-Standard, verbundenen Geräten, zuletzt/zuerst gesehen – sortierbar, verschiebbar, mit Suche und Bandfilter 2,4 / 5 / 6 GHz.
- Detailbereich mit kleinem Signalverlauf, Mittenkanal, DFS, Datenrate, Land, Min/Max/Durchschnitt, Anmeldung, Verschlüsselung, PMF, WPS-Gerätename, BSS Load und Beacon-Intervall.
- Kanalbelegung für 2,4, 5 und 6 GHz als Spektrum mit DFS-Bereich, Klick wählt ein Netz aus; Karten mit dem eigenen Netz und Kanalempfehlungen (2,4 GHz: 1/6/11, 5 GHz: 80-MHz-Bereiche).
- Signalverlauf aller Netze über 2, 5, 10 oder 30 Minuten.
- „Verfolgen“ mit großer dBm-Anzeige, Tendenz und Zwei-Minuten-Verlauf.
- Schnellscan: Root-Helfer per pkexec löst alle 2 Sekunden einen Scan aus und endet mit der App.
- Speichern als CSV (Semikolon, mit BOM) oder JSON mit allen Messwerten.
- Designs Hell, Dunkel und Gruvbox, robuste App-Stile gegen ein eigenes `gtk.css`, Über-Dialog, Tastenkürzel.
- Demo-Modus (`WLANSCANNER_DEMO=1`), Selbsttest ohne WLAN, Installations- und Deinstallationsskript für Fedora und Ubuntu/Debian.
