# Andys Linux-Projekte – Webseite

Statische Projektseite für den Strato-Webspace. Sie stellt alle Projekte aus diesem Repository
vor: LED-Steuerung, OpenDeck-Plugin „Tuya Schalter“, FritzInfo, Keep-Notizen, Konverter, Abfahrten, WLAN-Scanner, RustyFritz, Bildwerkstatt, SlopCheck, Claude-Limits und Mailnag.

Stand: SlopCheck 1.0.0, Bildwerkstatt 1.3.1, RustyFritz 1.1.0, WLAN-Scanner 1.1.0, Abfahrten 1.1.0, Konverter 1.4.1, Keep-Notizen 1.1.3, FritzInfo 1.6.1, LED-Steuerung 3.19.2, Tuya Schalter 1.5.2, Claude-Limits 1.2.0

- Nur HTML und CSS – kein JavaScript, keine Cookies, keine externen Schriften oder Tracker
- Schriften IBM Plex Sans (Text) und Iosevka (Überschriften, Listen, Befehle) liegen lokal in `fonts/` (SIL Open Font License 1.1)
- Die Projektauswahl der Startseite arbeitet mit Radioknöpfen und `:has()` in `style.css`; Browser ohne `:has()` zeigen alle Vorschauen untereinander
- Hell und Dunkel schalten automatisch mit dem System um (`prefers-color-scheme`), auch die Screenshots:
  Jedes Bild gibt es als `…-hell.webp` (Design Hell) und `…-dunkel.webp` (Design Gruvbox)
- Alle Screenshots zeigen Demo- oder Testdaten, keine echten Geräte, Netze oder Konten
- `impressum.html` und `datenschutz.html` (beide `noindex`) liegen **nicht** in diesem öffentlichen
  Repository, sondern im privaten Repository `YoMama78/webseite-privat` – sie enthalten Anschrift
  und Telefonnummer. Die Links im Seitenfuß zeigen trotzdem darauf; auf Strato liegen beide Dateien
  im selben Ordner wie `index.html`. Telefon und E-Mail sind dort per CSS gegen Bots verschleiert.

## Dateien

```
webseite/
├── index.html          Startseite: Projektauswahl mit Vorschau, letzte Änderungen, Installation
├── apps.html           Alle Apps mit Funktionen und Screenshots
├── tools.html          Tuya Schalter, Claude-Limits und Mailnag
├── favicon.ico, favicon.svg, apple-touch-icon.png   Seitensymbole
├── style.css           Gestaltung, Hell und Dunkel
├── fonts/              IBM Plex Sans und Iosevka (lokal) mit Lizenzhinweis
└── img/                Screenshots je Projekt (WebP, hell und dunkel), App-Icons in img/icons/
```

## Hochladen (Strato, Unterordner `projekte/`)

Im Wurzelverzeichnis läuft WordPress, deshalb kommt die Seite in einen Unterordner.
Das ZIP, das Claude dir schickt, enthält `impressum.html` und `datenschutz.html` aus dem privaten
Repository mit – die Seite ist also nach dem Hochladen vollständig.

```bash
cd ~/Projects/claude
sftp DEINE-DOMAIN.de@ssh.strato.de
```

In der SFTP-Sitzung:

```
mkdir projekte
put -r webseite/* projekte/
bye
```

Alternativ in Nautilus: „Andere Orte“ → `sftp://ssh.strato.de` → Inhalt von `webseite/` in den
Ordner `projekte` ziehen. Danach ist die Seite unter `https://deine-domain.de/projekte/` erreichbar.

**Hinweis:** Die GitHub-Knöpfe funktionieren für Besucher erst, wenn das Repository „claude“
öffentlich ist – solange es privat ist, landen sie auf einer 404-Seite.
