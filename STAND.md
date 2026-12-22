# Stand

Nur die Gegenwart. Wird am Ende jeder Aufgabe überschrieben, keine Historie.

## Fertig

- 21.12.2026: Apps: LED-Steuerung 3.19.2, FritzInfo 1.6.1, RustyFritz 1.1.0, Keep-Notizen 1.1.3, Konverter 1.4.1, Abfahrten 1.1.0, WLAN-Scanner 1.1.0, Bildwerkstatt 1.1.0 (veröffentlicht); 1.2.0 liegt fertig, aber noch nicht eingecheckt.
- 21.12.2026: Weitere Projekte: Tuya Schalter 1.5.2, Adwaita Accent 1.1.1, Gruvbox Green 1.0, Mailnag für GNOME 51 (ohne eigenen Changelog).
- 21.12.2026: Die Webseite im Repository nennt für alle Apps und Tuya Schalter die aktuellen Versionen.
- 21.12.2026: Selbsttests von Abfahrten und WLAN-Scanner laufen ohne Fehler; die übrigen Tests liefen beim Einrichten nicht.
- 21.12.2026: Agenten-Ordner eingerichtet und im öffentlichen Repository: `CLAUDE.md` ergänzt, Gedächtnisdateien und erste Anleitung angelegt.
- 21.12.2026: FritzInfo: `dns.png` zeigt die erfundene Beispieladresse, README steht auf 1.6.1; `tools/screenshot.py` kennt die Aufnahme „dns“.
- 21.12.2026: „Unveröffentlicht“ bei Keep-Notizen, Konverter und LED-Steuerung bleibt absichtlich stehen (nur neue Bilder) und geht in die jeweils nächste Version über.
- 21.12.2026: Webseite mit Bildwerkstatt 1.0.0 ist auf Strato hochgeladen, ebenso 1.0.1 und am 22.12.2026 1.1.0; die App ist jeweils neu installiert (Angabe von Andy).
- 21.12.2026: Regeln in `CLAUDE.md` und der Anleitung `app-version-herausbringen` geprüft und gekürzt (sechs Stellen).
- 22.12.2026: RustyFritz: alle Screenshots der README mit `tools/screenshots.sh` neu aufgenommen; die Bilder der Webseite bleiben (passen untereinander).
- 21.12.2026: RustyFritz: `tools/screenshots.sh` startet `xvfb-run` selbst, mit X11 und Adwaita Sans; „Unveröffentlicht“ im Changelog geht in die nächste Version über.
- 21.12.2026: Bildwerkstatt 1.0.0 (neue App: zuschneiden mit Seitenverhältnis, Größe, drehen, spiegeln, Hintergrund entfernen) ist veröffentlicht, samt README, Changelog und Webseite im Repository.

- 22.12.2026: Bildwerkstatt 1.2.0 (Hochskalieren mit KI, Real-ESRGAN über Vulkan, 2- und 4-fach) ist umgesetzt, mit Changelog, README, Screenshots und Webseite; Selbsttest läuft, mit und ohne eingerichtetes Real-ESRGAN.

## Offen

- 22.12.2026: Bildwerkstatt 1.2.0 ist noch nicht eingecheckt und nicht gepusht; das wartet auf Andys Ja.

## Nächster Schritt

- 22.12.2026: Nach Andys Ja: Commit „Bildwerkstatt 1.2.0: Hochskalieren mit KI“, Push, Webseiten-ZIP für Strato, danach `./install.sh` erneut starten (lädt Real-ESRGAN, etwa 45 MB).
