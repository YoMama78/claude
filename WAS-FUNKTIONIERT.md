# Was funktioniert

Lehren, die bleiben. Je Eintrag eine Zeile: Datum, was funktioniert oder schiefging, warum. Nur anhängen, nie löschen. Das Datum ist der Tag des Eintrags.

- 21.12.2026: App-Stile mit `STYLE_PROVIDER_PRIORITY_USER + 1` laden, weil Andys eigenes `gtk.css` sonst die Farben der App überdeckt (so geschehen bei der Farbauswahl in Keep-Notizen).
- 21.12.2026: Screenshots gehen ohne `xvfb-run` (hier nicht installiert) mit `dbus-run-session mutter --headless --virtual-monitor 1920x1200 -- <befehl>`; Meldungen wie „Lost connection to Wayland compositor“ am Ende sind harmlos, wenn das Bild da ist.
- 21.12.2026: Wer Demo-Daten ändert, muss auch die Bilder neu aufnehmen: Bei FritzInfo 1.6.1 blieb die alte Beispieladresse in `dns.png` stehen, weil nur der Code geändert wurde.
- 21.12.2026: LibreOffice als Flatpak sieht Ordner wie `/tmp` nicht; Dateien vorher nach `~/.cache/konverter` kopieren, sonst schlägt die Umwandlung fehl.
- 21.12.2026: typst mit `--root /` und fester Schrift aufrufen, weil es absolute Pfade relativ zum Projektordner liest und neuere Versionen eine leere Schriftliste ablehnen.
- 21.12.2026: Die FRITZ!Box braucht für die Geräteliste bei vielen Geräten länger als 10 Sekunden; Zeitgrenze je Lesevorgang statt für die ganze Anfrage setzen (RustyFritz 1.0.1).
- 21.12.2026: TR-064-Verbindungen zur FRITZ!Box nicht wiederverwenden, weil die Box offene Verbindungen teils stillschweigend schließt und die nächste Anfrage dann hängt.
- 21.12.2026: Fehlt eine Angabe der FRITZ!Box (z. B. das leere Feld `dot` in FRITZ!OS 8.25), „nicht gemeldet“ anzeigen statt zu raten, sonst steht Falsches in der App.
- 21.12.2026: libadwaita hält den Countdown von Meldungen an, solange das Fenster nicht aktiv ist; Meldungen deshalb selbst ausblenden.
- 21.12.2026: Externe Programme ohne Shell mit fester Argumentliste starten und Eingaben vorher prüfen, damit ein Ziel nicht als Option oder Befehl wirkt (Reiter Tools).
- 21.12.2026: Claude Code findet Anleitungen nur in `.claude/skills/` von selbst, nicht in `skills/`; deshalb liegt dort das Original und in `skills/` nur ein Link.
- 21.12.2026: Einzelne Bilder passend zu den vorhandenen aufnehmen: in der `mutter`-Sitzung mit eigenem `HOME` per `gsettings` Schrift „Adwaita Sans 10“ und `button-layout` `:minimize,maximize,close` setzen, Fenster 1050 × 890; sonst weichen Schriftgröße, Knöpfe und Maße ab.
- 21.12.2026: `xvfb-run` allein reicht in einer Wayland-Sitzung nicht, GTK öffnet die Fenster sonst auf dem echten Bildschirm (falsche Maße, fehlendes WLAN-Symbol). Für RustyFritz geht `env -u WAYLAND_DISPLAY GDK_BACKEND=x11 GTK_A11Y=none GSETTINGS_BACKEND=memory GSK_RENDERER=cairo xvfb-run -a -s "-screen 0 1920x1200x24" tools/screenshots.sh <ordner>`, ohne `dbus-run-session`, weil die App damit abbrach.
- 21.12.2026: `onnxruntime` gibt es für Python 3.15 noch nicht als fertiges Paket; das Freistellen der Bildwerkstatt läuft deshalb als eigener Prozess in einer Umgebung mit Python 3.12.
- 21.12.2026: Mehrere Testläufe einer App gleichzeitig brauchen `Gio.ApplicationFlags.NON_UNIQUE`, sonst reicht die zweite Instanz alles über den D-Bus an die erste weiter und endet ohne Bild und ohne Fehler.
- 21.12.2026: Tests auch mit leerem `HOME` laufen lassen: Unter `~/.local` liegt ein neueres Pillow als im System, das AVIF kann; das Pillow-Paket von Fedora kann es nicht.
- 22.12.2026: `realesrgan-ncnn-vulkan` erkennt die Modelle am Pfad: Der Modellordner muss „models“ heißen, sonst bricht es mit „unknown model dir type“ ab.
- 22.12.2026: Chrome headless (`--headless=new`) ignoriert `--force-prefers-color-scheme`; das Design Dunkel geht mit `--blink-settings=preferredColorScheme=0` (1 = Hell).
- 23.12.2026: Upload auf Strato per `sftp -b` mit Schlüssel und `put -r` je Ordner aus dem entpackten ZIP: überschreibt nur, löscht nichts, Impressum und Datenschutz auf dem Server bleiben stehen.
- 23.12.2026: Die Handyansicht der Webseite geht ohne Playwright mit Chromium headless über eine Hilfsseite mit 390 px breitem iframe (`--allow-file-access-from-files`).
- 26.12.2026: Der DWD-Kartenserver antwortet oft erst nach vielen Sekunden oder bricht ab; große Kartenbilder als JPEG holen (Satellitenbild 62 statt 794 kB) und Fehlschläge einmal wiederholen.
- 26.12.2026: Für das Regenradar im Browser ist Bright Sky `/radar` (0,2 s, alle Zeitschritte in einer Antwort) viel besser als Bilder vom DWD-Kartenserver (oft Zeitüberschreitung); die Seite muss das stereografische Raster dann selbst auf die Karte umrechnen.
- 30.12.2026: Vor Screenshots `unset GTK_THEME`: Die Sitzung setzt `Adwaita:dark`, damit verlieren libadwaita-Apps ihren Stil und alle Designs sehen grau aus.
- 30.12.2026: PyTorch für die CPU: `torchvision` aus demselben CPU-Index mitinstallieren, sonst holt `timm` die PyPI-Fassung und bricht mit „torchvision::nms does not exist“ ab.
- 30.12.2026: Vor Änderungen an `wetter/` mit `webseite-privat` vergleichen, weil die lokale Kopie hinterherhinken kann (dort fehlte der Changelog-Eintrag 1.2.1).
