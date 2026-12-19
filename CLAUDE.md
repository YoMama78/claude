# Hinweise für Claude

## Changelogs pflegen (Wunsch von Andy)

Bei **jeder** Änderung an einem Projekt in diesem Repository den passenden Changelog im selben Commit aktualisieren:

- `tuya-led/` → `tuya-led/CHANGELOG.md` (Versionsnummer auch in `tuya_led/app.py`, `VERSION = "…"`)
- `opendeck-tuya/` → `opendeck-tuya/CHANGELOG.md` (Version auch in `manifest.json`)
- `fritzinfo/` → `fritzinfo/CHANGELOG.md` (Version auch in `fritzinfo/fritzinfo/__init__.py`, `VERSION = "…"`); bei sichtbaren Änderungen die Bilder in `fritzinfo/screenshots/` neu aufnehmen (`tools/screenshot.py`, Demo-Modus, Design Gruvbox, 1060 px breit; `designs.png` = Reiter Internet in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `fritzinfo/README.md` anpassen
- `rustyfritz/` → `rustyfritz/CHANGELOG.md` (Version auch in `rustyfritz/Cargo.toml`, `version = "…"`, danach `cargo build`, damit `Cargo.lock` mitzieht); vor dem Commit `cargo test` und `cargo build --release` laufen lassen; bei sichtbaren Änderungen die Bilder in `rustyfritz/screenshots/` mit `tools/screenshots.sh` neu aufnehmen (Demo-Modus, eigenes `HOME`, Design Gruvbox, 1060 px breit, unter Xvfb mit `GSK_RENDERER=cairo xvfb-run -a`; erzeugt auch `designs.png`) und „Stand: Version x.y.z“ in `rustyfritz/README.md` anpassen. Funktionen von FritzInfo, die neu dazukommen, möglichst in beiden Apps nachziehen bzw. Andy darauf hinweisen.
- `keep-notizen/` → `keep-notizen/CHANGELOG.md` (Version auch in `keep-notizen/keep_notizen/config.py`, `VERSION = "…"`); bei sichtbaren Änderungen die Bilder in `keep-notizen/screenshots/` nur mit Testdaten neu aufnehmen und „Stand: Version x.y.z“ in `keep-notizen/README.md` anpassen. Master-Token, `config.json` und `state.json` niemals einchecken.
- `konverter/` → `konverter/CHANGELOG.md` (Version auch in `konverter/konverter/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `konverter/screenshots/` mit `tools/screenshot.py` neu aufnehmen (eigenes `HOME`, Testdateien, Design Gruvbox, 1020 × 640; `designs.png` = Reiter Bilder in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `konverter/README.md` anpassen

- `abfahrten/` → `abfahrten/CHANGELOG.md` (Version auch in `abfahrten/abfahrten/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `abfahrten/screenshots/` mit `tools/screenshot.py` neu aufnehmen (Demo-Modus, eigenes `HOME`, Design Gruvbox; `designs.png` = Haltestelle in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `abfahrten/README.md` anpassen

- `wlan-scanner/` → `wlan-scanner/CHANGELOG.md` (Version auch in `wlan-scanner/wlanscanner/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `wlan-scanner/screenshots/` mit `tools/screenshot.py` neu aufnehmen (Demo-Modus mit erfundenen Netzen, eigenes `HOME`, Design Gruvbox; `designs.png` = Reiter Kanäle in Hell, Dunkel, Gruvbox per `tools/designs.py`) und „Stand: Version x.y.z“ in `wlan-scanner/README.md` anpassen. Keine echten BSSIDs/SSIDs aus Andys Umgebung in Screenshots, Tests oder Beispielen.

Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/) auf Deutsch, neueste Version oben, Abschnitte „Neu“, „Geändert“, „Behoben“, „Sicherheit“, Datum im Format JJJJ-MM-TT. Einträge aus Sicht der Nutzerin bzw. des Nutzers schreiben (was ändert sich in der App?), technische Ursache kurz dazu.

## Webseite aktuell halten (Wunsch von Andy)

`webseite/` ist Andys Projektseite „Andys Linux-Projekte“ (nur HTML und CSS, kein JavaScript, keine Cookies, keine externen Dateien; Schrift IBM Plex Sans lokal in `fonts/`). Aufbau: `index.html` (Startseite mit Verzeichnis aller Projekte), `apps.html` (alle Apps), `tools.html` (Tuya Schalter für OpenDeck, Mailnag), gemeinsame `style.css`. Bei **jeder** Änderung an einem Projekt im selben Commit prüfen und nachziehen:

- Version an **zwei** Stellen: im Verzeichnis der Startseite (`<small>Version x.y.z</small>` in `index.html`) und unter der Überschrift des Abschnitts (`<div class="title">` in `apps.html` bzw. `tools.html`); dazu die Zeile „Stand: …“ in `webseite/README.md`
- Funktionsliste (`<dl class="facts">`, je Punkt `<div><dt>…</dt><dd>…</dd></div>`), wenn sich Funktionen ändern – Texte aus Sicht von Besuchern, nichts behaupten, was nicht belegt ist
- Screenshots immer als Paar: `webseite/img/<projekt>/<name>-hell.webp` (Design Hell) und `<name>-dunkel.webp` (Design Gruvbox), verlustfreies WebP, gleiche Größe und gleicher Inhalt. Im HTML stehen beide Bilder mit `class="in-light"` bzw. `class="in-dark"`; `width`/`height` anpassen. Nur Demo- oder Testdaten, eigenes `HOME`, Schrift Adwaita Sans. Ohne `xvfb-run` geht es unsichtbar mit `mutter --headless --virtual-monitor 1920x1200`. LED-Steuerung und Keep-Notizen haben keinen Demo-Modus: mit erfundenen Geräten bzw. Notizen und ohne Netzwerk starten
- Die PNG-Bilder in `<projekt>/screenshots/` (für die READMEs) sind davon unabhängig und werden weiter nach den Regeln oben gepflegt
- Neues Projekt: Abschnitt in `apps.html` oder `tools.html` im gleichen Aufbau, Eintrag in der Sprungliste (`<ul class="jump">`) und im Verzeichnis der Startseite, Icon nach `webseite/img/icons/`, Anzahl in den Einleitungen („Sieben Programme …“, „Zwei Helfer …“) und die `meta`-Beschreibungen anpassen
- `webseite/CHANGELOG.md` mit Datum ergänzen; vor dem Commit alle Seiten hell, dunkel und in Handybreite (390 px) prüfen (Playwright oder Chrome headless, `prefers-color-scheme`)
- Danach Andy ein frisches ZIP schicken (Inhalt von `webseite/`, aber ohne `README.md`, `CHANGELOG.md`, `.htaccess` und `speeddial_v2/`) und an den Upload nach `projekte/` auf Strato erinnern. Das ZIP enthält Impressum und Datenschutz und darf deshalb nicht ins Repository

Dieses Repository ist **öffentlich**. `webseite/impressum.html` und `webseite/datenschutz.html` enthalten Andys Anschrift und Telefonnummer und liegen deshalb **nur** im privaten Repository `YoMama78/webseite-privat` (in `.gitignore` eingetragen, niemals hier einchecken). Für das ZIP beide Dateien von dort holen (`add_repo` YoMama78/webseite-privat, dann klonen) und neben den Inhalt von `webseite/` legen; ist es nicht erreichbar, das ZIP ohne sie schicken und Andy darauf hinweisen (die Dateien liegen ohnehin auf Strato). Die Fassungen im privaten Repository haben noch Kopf- und Fußzeile der alten Seite: fürs ZIP `<header>` und `<footer>` aus `apps.html` übernehmen (ohne `aria-current`) und `id="inhalt"` an `<main>` setzen, den Text unverändert lassen. Dort nur auf seinen Wunsch etwas ändern.

## Markenliste aktuell halten (Wunsch von Andy)

`tuya-led/MARKEN.md` listet alle unterstützten Marken und Plattformen. Bei **jeder** Änderung, die neue Hersteller, Marken, Gerätetypen oder Einschränkungen betrifft, die Liste im selben Commit anpassen und die Zeile „Stand: LED-Steuerung **x.y.z**“ auf die neue Version setzen. Marken nur aufnehmen, wenn belegt ist, dass sie auf einer unterstützten Plattform laufen (Quelle prüfen, nicht raten).

## Screenshots aktuell halten (Wunsch von Andy)

`tuya-led/screenshots/` enthält die Bilder für die README (`favoriten.png`, `lampe.png`, `alle-geraete.png`, `gruppe.png`, `konten.png`, `designs.png`). Bei **jeder** sichtbaren Änderung der Oberfläche die betroffenen Screenshots im selben Commit neu aufnehmen und die Zeile „Stand: Version x.y.z“ unter der Bildtabelle in `tuya-led/README.md` anpassen. Nur mit Testgeräten bzw. Simulatoren aufnehmen – keine echten IP-Adressen, Geräte-IDs, Local Keys oder Kontodaten. Fenstergröße 620 × 960, Design Gruvbox (außer `designs.png`: Hell, Dunkel, Gruvbox nebeneinander).

## Designs und CSS für neue Apps (Wunsch von Andy)

Jede neue GTK4/libadwaita-App bekommt:

- **Design-Auswahl Hell, Dunkel und Gruvbox** – Gruvbox als Standard, Untermenü „Design“ im Hauptmenü (zustandsbehaftete Aktion `app.theme`), Auswahl in der Konfiguration gespeichert. Paletten und CSS aus `fritzinfo/fritzinfo/theme.py` übernehmen (gleiche Farben wie LED-Steuerung und Keep-Notizen); passend `Adw.ColorScheme.FORCE_DARK` bzw. `FORCE_LIGHT` setzen.
- **Robustes CSS** – alle App-Stile mit `Gtk.STYLE_PROVIDER_PRIORITY_USER + 1` (oder höher) laden, damit Andys eigenes `~/.config/gtk-4.0/gtk.css` nichts überdeckt. Eigene Farben mit spezifischen Selektoren setzen (z. B. `button.swatch.keep-red`) und `background-color` plus `background-image: none` angeben. Vor dem Ausliefern mit Andys echtem Theme testen: `tests/andy-gtk.css` (Kopie seines `~/.config/gtk-4.0/gtk.css`, ein komplettes Gruvbox-GTK4-Theme) per `Gtk.CssProvider.load_from_path` mit `Gtk.STYLE_PROVIDER_PRIORITY_USER` laden und alle drei Designs prüfen – inklusive Popover, Checkboxen (sein Theme zeichnet sie als blasse runde Punkte) und farbiger Hintergründe.

## Über-Dialog in allen Apps (Wunsch von Andy)

Jede eigene GTK4/libadwaita-App – bestehende und künftige – bekommt denselben `Adw.AboutDialog`:

- `developer_name="Andreas Rohr"`, `license_type=Gtk.License.GPL_3_0`, **kein** `copyright`
- `comments` = aussagekräftiger Text für „Details“ (was die App kann, wie sie arbeitet, Besonderheiten), immer mit `GLib.markup_escape_text(…)` setzen – libadwaita liest ihn als Markup, ein „&“ lässt sonst den ganzen Text verschwinden; letzter Absatz: „Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic.“
- Knopf zum Repo: `about.add_link("Quellcode auf GitHub", "https://github.com/YoMama78/claude/tree/main/<ordner>")` (kein `website`, sonst steht der Link doppelt da)
- `about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])`
- Jedes eigene Projekt bekommt eine `LICENSE` mit dem vollständigen Text der GNU GPL 3.0 und in der README einen Abschnitt „Lizenz“ (GPL 3.0, Verweis auf `LICENSE`, „Realisiert von Andreas Rohr mit Claude AI.“).
- Gilt nicht für Portierungen fremder Projekte (z. B. `Mailnag/`): dort bleiben Autoren, Copyright und Lizenz des Originals.

## Weitere Regeln

- Das Repository ist öffentlich: keine persönlichen Daten (Anschrift, Telefon, private E-Mail-Adressen), keine echten IP-/MAC-Adressen, Geräte-IDs oder Kontodaten – auch nicht in Screenshots, Testdaten, Logs oder Commit-Nachrichten. Andys Commits laufen über `YoMama78@users.noreply.github.com`.
- Commit-Nachrichten auf Deutsch; vor dem Commit `__pycache__`-Ordner entfernen. Rust-Build-Ordner (`target/`) nie einchecken.
- Keine Zugangsdaten, Local Keys oder Kamera-Passwörter einchecken (`account.json`, `devices.json`, `groups.json`, `favorites.json`, `colours.json` stehen in `.gitignore`).
