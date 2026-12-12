# Gruvbox Green – Themes für Thunderbird und Chrome

Dunkle Themes in der Gruvbox-Palette mit Grün als Akzentfarbe. Stand: Version 1.0.

| Ordner | Inhalt |
|---|---|
| [`thunderbird/`](thunderbird/) | Theme für Thunderbird (`manifest.json`, fertig gepackt als `.xpi`) und `userChrome.css` für Menüs, Ordner- und Nachrichtenliste, Termine-Seitenleiste und größere Symbole |
| [`chrome/`](chrome/) | Theme für Chrome (`manifest.json`, fertig gepackt als `.zip`) |

## Farben

| Verwendung | Farbe |
|---|---|
| Rahmen, Seitenleiste | `#1d2021` |
| Symbolleiste, Menüs | `#282828` |
| Eingabefelder | `#3c3836` |
| Text | `#ebdbb2` (im Fokus `#fbf1c7`) |
| Akzent hell | `#b8bb26` |
| Akzent dunkel (Auswahl) | `#98971a` |

## Thunderbird

1. **Theme installieren:** In Thunderbird Add-ons und Themes öffnen (`Strg+Shift+A`), auf das Zahnrad klicken, **Add-on aus Datei installieren…** wählen und `thunderbird/gruvbox-green-thunderbird.xpi` auswählen. Danach unter **Themes** aktivieren.
2. **userChrome.css (optional):**
   1. Unter **Einstellungen → Allgemein → Konfiguration bearbeiten** `toolkit.legacyUserProfileCustomizations.stylesheets` auf `true` setzen.
   2. Über **Hilfe → Weitere Informationen zur Fehlerbehebung → Profilordner öffnen** den Profilordner öffnen.
   3. Dort einen Ordner `chrome` anlegen und `thunderbird/userChrome.css` hineinkopieren.
   4. Thunderbird komplett neu starten.

Die Größe der Symbole in der Symbolleiste steht am Ende der `userChrome.css` (`width` und `height`, Standard dort 24 px).

Hinweis: Die Selektoren in der `userChrome.css` hängen von der Thunderbird-Version ab und sind nicht für jede Version getestet.

## Chrome

1. `chrome/gruvbox-green-chrome.zip` in einen eigenen Ordner entpacken. Der Ordner muss dauerhaft bleiben.
2. In Chrome `chrome://extensions` öffnen und den **Entwicklermodus** einschalten.
3. **Entpackte Erweiterung laden** wählen und den Ordner auswählen.

Chrome-Themes können nur Rahmen, Tabs, Symbolleiste, Adressleiste und die Seite „Neuer Tab“ färben. Menüs und Seitenleisten lassen sich nicht anpassen.

## Projektstruktur

```
gruvbox-themes/
├── README.md, CHANGELOG.md
├── thunderbird/
│   ├── manifest.json                    Theme-Quelle
│   ├── gruvbox-green-thunderbird.xpi    fertig gepackt
│   └── userChrome.css                   Menüs, Listen, Termine-Seitenleiste, Symbolgröße
└── chrome/
    ├── manifest.json                    Theme-Quelle
    └── gruvbox-green-chrome.zip         fertig gepackt
```

Die `.xpi` und die `.zip` enthalten nur die jeweilige `manifest.json`. Nach Änderungen an der `manifest.json` müssen sie neu gepackt werden.
