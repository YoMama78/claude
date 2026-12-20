# Changelog – Keep-Notizen

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [Unveröffentlicht]

### Geändert
- Screenshots in der README mit der aktuellen Version neu aufgenommen; an der App selbst ändert sich nichts.

## [1.1.3] – 2026-12-19

### Geändert
- Neues App-Symbol im Stil der anderen eigenen Apps: dunkle, abgerundete Gruvbox-Kachel mit gelbem Notizzettel, Checkliste und grünem Haken.

## [1.1.2] – 2026-12-15

### Geändert
- Über-Dialog überarbeitet: Entwickler „Andreas Rohr“, Lizenz GPL 3.0, kein Copyright-Vermerk mehr, Knopf „Quellcode auf GitHub“ unter Details, ausführlicher Beschreibungstext unter Details und der Hinweis, dass die App mit Claude AI realisiert wurde (Details und Credits).
- Lizenzdatei `LICENSE` mit dem Text der GNU GPL 3.0 hinzugefügt; README mit Abschnitt „Lizenz“.

## [1.1.1] – 2026-12-14

### Behoben
- Leere Checkboxen in Checklisten waren auf hellen Notizfarben (z. B. Gelb im Design Hell) kaum zu sehen, wenn ein eigenes GTK-Theme sie als blasse Punkte zeichnet. Sie haben jetzt im Editor immer einen deutlichen Rand.

## [1.1.0] – 2026-12-14

### Neu
- Design-Auswahl im Menü: **Hell**, **Dunkel** und **Gruvbox** (Standard) – dieselben Paletten wie in FritzInfo und der LED-Steuerung. Die Auswahl wird gespeichert.
- Eigene Notizfarben je Design; im Gruvbox-Design stammen sie aus der Gruvbox-Palette.

### Behoben
- Die Farbauswahl zeigte nur leere Kreise und der Farbpunkt in der Kopfleiste blieb dunkel. Ursache: Ein eigenes `~/.config/gtk-4.0/gtk.css` hatte Vorrang vor den Farben der App; die App-Stile laufen jetzt mit höherer Priorität.

## [1.0.0] – 2026-12-14

### Neu
- Google-Keep-Notizen und Checklisten ansehen, bearbeiten und neu anlegen (über die inoffizielle Bibliothek gkeepapi).
- Checklisten wie in Keep: abhaken, mit Tab einrücken, Enter für neuen Eintrag, Rücktaste löscht leere Einträge, erledigte Einträge in eigenem Bereich.
- Anheften, Notizfarben (passend für helles und dunkles Design), Labels zuweisen und neu anlegen, Archiv und Papierkorb mit „Rückgängig“.
- Suche und Filter nach Labels; schmale Fenster werden unterstützt.
- Automatische Synchronisation kurz nach jeder Änderung und jede Minute, lokale Kopie für den Offline-Betrieb.
- Anmeldung direkt im App-Fenster (WebKitGTK) oder per eingefügtem Token; der Zugang liegt im GNOME-Schlüsselbund.
- Installationsskript für Fedora und Ubuntu/Debian.
