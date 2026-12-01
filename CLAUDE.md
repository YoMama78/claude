# Hinweise für Claude

## Changelogs pflegen (Wunsch von Andy)

Bei **jeder** Änderung an einem Projekt in diesem Repository den passenden Changelog im selben Commit aktualisieren:

- `tuya-led/` → `tuya-led/CHANGELOG.md` (Versionsnummer auch in `tuya_led/app.py`, `VERSION = "…"`)
- `opendeck-tuya/` → `opendeck-tuya/CHANGELOG.md` (Version auch in `manifest.json`)

Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/) auf Deutsch, neueste Version oben, Abschnitte „Neu“, „Geändert“, „Behoben“, „Sicherheit“, Datum im Format JJJJ-MM-TT. Einträge aus Sicht der Nutzerin bzw. des Nutzers schreiben (was ändert sich in der App?), technische Ursache kurz dazu.

## Markenliste aktuell halten (Wunsch von Andy)

`tuya-led/MARKEN.md` listet alle unterstützten Marken und Plattformen. Bei **jeder** Änderung, die neue Hersteller, Marken, Gerätetypen oder Einschränkungen betrifft, die Liste im selben Commit anpassen und die Zeile „Stand: LED-Steuerung **x.y.z**“ auf die neue Version setzen. Marken nur aufnehmen, wenn belegt ist, dass sie auf einer unterstützten Plattform laufen (Quelle prüfen, nicht raten).

## Weitere Regeln

- Commit-Nachrichten auf Deutsch; vor dem Commit `__pycache__`-Ordner entfernen.
- Keine Zugangsdaten, Local Keys oder Kamera-Passwörter einchecken (`account.json`, `devices.json`, `groups.json`, `favorites.json`, `colours.json` stehen in `.gitignore`).
