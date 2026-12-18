# Andys Linux-Projekte – Webseite

Statische Projektseite für den Strato-Webspace. Sie stellt alle Projekte aus diesem Repository
vor: LED-Steuerung, OpenDeck-Plugin „Tuya Schalter“, FritzInfo, Keep-Notizen, Konverter, Abfahrten, WLAN-Scanner, RustyFritz und Mailnag.

Stand: RustyFritz 1.0.1, WLAN-Scanner 1.1.0, Abfahrten 1.1.0, Konverter 1.4.1, Keep-Notizen 1.1.2, FritzInfo 1.5.3, LED-Steuerung 3.19.2, Tuya Schalter 1.5.2

- Nur HTML und CSS – kein JavaScript, keine Cookies, keine externen Schriften oder Tracker
- Heller, klassischer Look; bei dunklem System automatisch Gruvbox dunkel (`prefers-color-scheme`)
- `impressum.html` und `datenschutz.html` (beide `noindex`) liegen **nicht** in diesem öffentlichen
  Repository, sondern im privaten Repository `YoMama78/webseite-privat` – sie enthalten Anschrift
  und Telefonnummer. Die Links im Seitenfuß zeigen trotzdem darauf; auf Strato liegen beide Dateien
  im selben Ordner wie `index.html`. Telefon und E-Mail sind dort per CSS gegen Bots verschleiert.

## Dateien

```
webseite/
├── index.html          Startseite mit allen Projekten
├── style.css           Gestaltung, Hell und Dunkel
└── img/                Screenshots, je Projekt ein Ordner (Kopien aus <projekt>/screenshots/)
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
