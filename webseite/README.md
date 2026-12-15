# Andys Linux-Projekte – Webseite

Statische Projektseite für den Strato-Webspace. Sie stellt alle Projekte aus diesem Repository
vor: LED-Steuerung, OpenDeck-Plugin „Tuya Schalter“, FritzInfo, Keep-Notizen, Konverter und Mailnag.

Stand: Konverter 1.2.2, Keep-Notizen 1.1.1, FritzInfo 1.5.1, LED-Steuerung 3.19.1, Tuya Schalter 1.5.1

- Nur HTML und CSS – kein JavaScript, keine Cookies, keine externen Schriften oder Tracker
- Heller, klassischer Look; bei dunklem System automatisch Gruvbox dunkel (`prefers-color-scheme`)
- `impressum.html` und `datenschutz.html` (beide `noindex`); Telefon und E-Mail sind per CSS
  gegen Bots verschleiert, es gibt keine `mailto:`- oder `tel:`-Links

## Dateien

```
webseite/
├── index.html          Startseite mit allen Projekten
├── impressum.html      Impressum (§ 5 DDG, § 18 MStV)
├── datenschutz.html    Datenschutzerklärung (Strato-Hosting, Server-Logs)
├── style.css           Gestaltung, Hell und Dunkel
└── img/                Screenshots, je Projekt ein Ordner (Kopien aus <projekt>/screenshots/)
```

## Hochladen (Strato, Unterordner `projekte/`)

Im Wurzelverzeichnis läuft WordPress, deshalb kommt die Seite in einen Unterordner.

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
