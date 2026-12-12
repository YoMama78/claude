# Changelog

Alle wichtigen Änderungen an den Gruvbox-Themes stehen hier. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.0] – 2026-12-13

### Neu
- Thunderbird-Theme „Gruvbox Green“: dunkle Gruvbox-Farben für Rahmen, Tabs, Symbolleisten, Menüs und Seitenleiste, Grün als Akzent.
- `userChrome.css` für Thunderbird: Ordnerliste und Nachrichtenliste im Gruvbox-Stil (ungelesene Mails in Grün), Kontextmenüs, Menüleiste und Hamburger-Menü, Termine-Seitenleiste mit Mini-Monat, Kalenderliste und Agenda sowie größere Symbole in der Symbolleiste (24 px).
- Chrome-Theme „Gruvbox Green“ mit denselben Farben für Rahmen, Tabs, Symbolleiste, Adressleiste und Seite „Neuer Tab“.

### Behoben
- Menüs zeigten unter Linux (GTK) weiter Standardfarben, weil das System den Menühintergrund selbst zeichnet. Die `userChrome.css` schaltet das mit `appearance: none` ab.
