# Keep-Notizen

GTK4/libadwaita-App für GNOME, mit der du deine **Google-Keep-Notizen und Checklisten** ansehen,
bearbeiten und neu anlegen kannst. Änderungen werden automatisch mit Google Keep abgeglichen.

![Checkliste im Design Gruvbox](screenshots/checkliste.png)

![Designs Hell, Dunkel und Gruvbox](screenshots/designs.png)

Stand: Version 1.1.3 (Testdaten)

## Funktionen

- Notizen und Checklisten ansehen, bearbeiten, neu anlegen
- Checklisten wie in Keep: abhaken, Einträge einrücken (Tab), neue Zeile mit Enter,
  leere Zeile mit Rücktaste löschen, erledigte Einträge in eigenem Bereich
- Anheften, Farben, Labels (auch neue Labels anlegen), Archiv, Papierkorb mit Wiederherstellen
- Suche und Filter nach Labels
- Automatische Synchronisation (kurz nach jeder Änderung und jede Minute) – mit Offline-Kopie:
  Ohne Internet kannst du weiterarbeiten, die Änderungen werden später übertragen
- Designs **Hell**, **Dunkel** und **Gruvbox** (Menü → Design) – dieselben Paletten wie FritzInfo und die LED-Steuerung; die Notizfarben passen sich dem Design an
- Schmale Fenster werden unterstützt

## Installation

```bash
cd ~/Projects/keep-notizen
./install.sh
```

Das Skript installiert die Systempakete (Fedora: `dnf`, Ubuntu/Debian: `apt`), legt eine
Python-Umgebung mit `gkeepapi` unter `~/.local/lib/keep-notizen` an und richtet Starter,
Menüeintrag und Symbol ein. Danach startest du die App über die Aktivitäten-Übersicht oder mit
`keep-notizen`.

## Anmeldung

Google bietet für private Konten keine offizielle Keep-Schnittstelle an. Die App nutzt daher die
inoffizielle Bibliothek [gkeepapi](https://github.com/kiwiz/gkeepapi). Die Anmeldung läuft
einmalig über Googles Seite „EmbeddedSetup“:

1. **Im App-Fenster anmelden** (empfohlen, braucht `webkitgtk6.0`): Google-Adresse eingeben,
   anmelden, „Ich stimme zu“ klicken. Bleibt die Seite danach beim Laden hängen, ist das normal –
   die App übernimmt den Token automatisch.
2. **Token manuell einfügen**: Falls Google die Anmeldung im App-Fenster ablehnt, die Seite im
   normalen Browser öffnen, anmelden, „Ich stimme zu“ klicken und dann in den
   Entwicklerwerkzeugen (F12) den Wert des Cookies `oauth_token` von accounts.google.com kopieren.
   Er ist nur wenige Minuten gültig.

Der Token wird gegen einen dauerhaften **Master-Token** getauscht und im GNOME-Schlüsselbund
gespeichert (nur ohne Schlüsselbund als Datei mit Rechten 0600 unter `~/.config/keep-notizen`).
Wichtig: Der Master-Token gewährt vollen Zugriff auf dein Google-Konto – behandle ihn wie ein
Passwort. Über **Menü → Abmelden** wird er wieder entfernt.

## Tastenkürzel

| Kürzel | Aktion |
|---|---|
| Strg+N | Neue Notiz |
| Strg+L / Strg+Umschalt+N | Neue Checkliste |
| Strg+F | Suchen |
| Strg+R / F5 | Synchronisieren |
| Enter (in Checkliste) | Neuer Eintrag darunter |
| Rücktaste in leerem Eintrag | Eintrag löschen |
| Tab / Umschalt+Tab | Einrücken / Ausrücken |

## Grenzen

- Bilder, Zeichnungen, Sprachaufnahmen und Erinnerungen werden nicht angezeigt oder bearbeitet
  (sie bleiben in Keep erhalten).
- Da die Schnittstelle inoffiziell ist, kann eine Änderung bei Google die App vorübergehend
  stören. Meist hilft dann ein Update: `./install.sh` erneut ausführen.

## Dateien

| Pfad | Inhalt |
|---|---|
| `~/.local/lib/keep-notizen` | Programm und Python-Umgebung |
| `~/.config/keep-notizen/config.json` | Google-Adresse, Geräte-ID, gewähltes Design |
| `~/.local/share/keep-notizen/state.json` | Lokale Kopie der Notizen (Offline-Betrieb) |

## Projektstruktur

```
keep-notizen/
├── README.md, CHANGELOG.md, LICENSE, requirements.txt
├── install.sh, uninstall.sh
├── data/                 Vorlage für den Menüeintrag
├── screenshots/          Bilder für diese README
└── keep_notizen/
    ├── main.py           Start der Anwendung
    ├── window.py         Hauptfenster: Liste, Filter, Notizaktionen
    ├── editor.py         Editor für Notizen und Checklisten
    ├── login.py          Anmeldedialog (WebKit oder Token)
    ├── backend.py        gkeepapi, Sync-Warteschlange, Offline-Kopie
    ├── credentials.py    Schlüsselbund und Einstellungen
    ├── colors.py         Keep-Farben und CSS
    ├── theme.py          Designs Hell, Dunkel, Gruvbox
    ├── config.py         Pfade und Version
    └── icons/            App-Symbol und Symbolbilder
```

## Deinstallation

```bash
./uninstall.sh          # nur das Programm
./uninstall.sh --alles  # zusätzlich Zugang und lokale Kopie
```

## Lizenz

GNU General Public License 3.0 (GPL 3.0), siehe [LICENSE](LICENSE). Realisiert von Andreas Rohr mit Claude AI.
