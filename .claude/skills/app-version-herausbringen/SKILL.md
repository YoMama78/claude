---
name: app-version-herausbringen
description: Bringt eine Änderung an einer App oder dem OpenDeck-Plugin als neue Version heraus, mit Versionsnummer, Changelog, Tests, Screenshots, README und Webseite in einem Commit. Nimm sie bei jeder neuen Funktion oder Fehlerbehebung in einem der Projekte.
---

# App-Version herausbringen

Welche Dateien und Tests zu welchem Projekt gehören, steht in `CLAUDE.md` unter „Changelogs pflegen“ und „Webseite aktuell halten“. Diese Liste gilt; hier steht die Reihenfolge.

## Schritte

1. **Einlesen:** `git status`, README und oberste Changelog-Einträge des Projekts sowie den betroffenen Code lesen. Fremde, nicht eingecheckte Änderungen unberührt lassen.
2. **Umsetzen:** Änderung einbauen. Betrifft sie FritzInfo oder RustyFritz, prüfen, ob sie auch in die andere App gehört.
3. **Version wählen:** Fehlerbehebung = letzte Stelle, neue Funktion = mittlere Stelle. Versionsnummer an der Stelle aus `CLAUDE.md` setzen, bei RustyFritz danach `cargo build` wegen `Cargo.lock`.
4. **Changelog schreiben:** neuer Eintrag oben, aus Sicht der Nutzer, Ursache kurz dazu. Einen Abschnitt „Unveröffentlicht“ in die neue Version übernehmen.
5. **Testen:** `python3 tools/selbsttest.py` (Konverter, Abfahrten, WLAN-Scanner) oder `cargo test` und `cargo build --release` (RustyFritz). Andere Projekte haben keinen Selbsttest: App im Demo-Modus oder mit Testdaten starten.
6. **Bei sichtbaren Änderungen Bilder neu aufnehmen:** PNGs in `<projekt>/screenshots/`, dazu die WebP-Paare in `webseite/img/<projekt>/`. Ohne `xvfb-run` geht es aus dem Projektordner so, hier für den WLAN-Scanner (Argumente je Skript verschieden, siehe Kopf der Datei):
   ```
   mkdir -p <temp>/home <temp>/bilder
   HOME=<temp>/home dbus-run-session mutter --headless --virtual-monitor 1920x1200 -- \
     python3 tools/screenshot.py <temp>/bilder gruvbox netzwerke
   ```
   Jedes Bild öffnen und ansehen, erst dann in den Projektordner kopieren. Das Design auch mit `tests/andy-gtk.css` prüfen.
7. **README nachziehen:** Funktionen und „Stand: Version x.y.z“; bei der LED-Steuerung auch `MARKEN.md`.
8. **Webseite nachziehen:** Version in `index.html` und in `apps.html` bzw. `tools.html`, Funktionsliste, Zeile „Stand“ in `webseite/README.md`, `webseite/CHANGELOG.md`. Seiten hell, dunkel und in 390 px Breite ansehen.
9. **Abschließen:** `STAND.md` überschreiben, `WAS-FUNKTIONIERT.md` ergänzen, `__pycache__` entfernen und Andy den Diff zusammenfassen. Commit (deutsch, „<App> x.y.z: <was ist neu>“) und Push erst nach seinem Ja.
10. **ZIP der Webseite** nach den Regeln in `CLAUDE.md` erstellen und an den Upload auf Strato erinnern.

## Ein gutes Ergebnis

- Der Changelog-Eintrag ist ohne Blick in den Code verständlich.
- App, Changelog, READMEs und Webseite nennen dieselbe Version.
- Die Bilder zeigen die neue Version und nur erfundene Daten.
- Alles steckt in einem Commit, ohne themenfremde Änderungen.

## Drei Prüfpunkte vor der Fertigmeldung

1. **Versionen gleich?** `git grep -nF "<alte Version>" -- <projekt> webseite` zeigt nur noch Changelog-Einträge oder Nummern anderer Projekte.
2. **Tests grün?** In dieser Sitzung nach der letzten Änderung gelaufen, Ergebnis gesehen und genannt.
3. **Nichts Privates dabei?** `git status` und `git diff` sowie alle neuen Bilder auf echte Adressen, Geräte-IDs, Namen und Zugangsdaten durchgesehen.
