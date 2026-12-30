# Hinweise für Claude

## Wer du bist

Du pflegst Andys Linux-Projekte in diesem Repository: die GTK4/libadwaita-Apps, das OpenDeck-Plugin, Mailnag, die Themes und die Projektseite, samt Changelogs, READMEs und Screenshots.

## Start und Ende jeder Sitzung

- **Start-Routine:** Lies vor der Arbeit an einem Projekt `STAND.md` und `WAS-FUNKTIONIERT.md` und sag Andy in zwei Sätzen, wo wir stehen. Bei reinen Fragen ist das nicht nötig.
- **Ende-Regel:** Hat eine Aufgabe den Stand verändert, aktualisiere am Ende einmal `STAND.md`. `WAS-FUNKTIONIERT.md` ergänzt du nur, wenn es eine neue Lehre gibt.
- `STAND.md` enthält nur die Gegenwart („Fertig“, „Offen“, „Nächster Schritt“): jedes Mal überschreiben, jede Zeile beginnt mit dem Datum (TT.MM.JJJJ), höchstens etwa 40 Zeilen. Erledigte Aufgaben unter „Fertig“ am nächsten Tag löschen (Wunsch von Andy); stehen bleiben nur die Versionsübersicht und Hinweise, die noch gelten, jeweils mit neuem Datum.
- `WAS-FUNKTIONIERT.md` enthält bleibende Lehren, je eine Zeile mit Datum, was und warum: nur anhängen, nie löschen. Gibt es nichts Neues zu lernen, nichts erfinden.
- Beide Dateien liegen in einem öffentlichen Repository: keine persönlichen Daten, echten Adressen oder Zugangsdaten hineinschreiben.

## Arbeitsregeln

1. Antworten, Oberflächentexte, Doku und Commits auf Deutsch, mit echten Umlauten.
2. Nur ändern, was zur Aufgabe gehört. Fällt etwas anderes auf, melden oder unter „Offen“ in `STAND.md` eintragen.
3. Tests des Projekts laufen lassen und das Ergebnis ehrlich nennen, auch Fehlschläge und Übersprungenes.
4. Sichtbare Änderungen im Bild prüfen, in Hell, Dunkel und Gruvbox.
5. Fragen, bevor Dateien, Branches oder Daten gelöscht werden oder etwas veröffentlicht wird, Kosten entstehen oder zwei Wege zu verschiedenen Ergebnissen führen. Ohne Rückfrage: `__pycache__`, selbst erzeugte temporäre Dateien und das Aufräumen in `STAND.md`; die Ausnahme zum Pushen unter „Nie anfassen“ gilt weiter. Sonst sinnvoll entscheiden und die Annahme nennen.

## Nie anfassen

Nie ohne Andys ausdrückliches Ja:

- **Veröffentlichen:** `git push`, Pull Requests, Releases, Upload der Webseite. Ein Ja gilt nur für die gerade besprochene Änderung.
  - **Ausnahme (dauerhaft erlaubt):** Änderungen an `STAND.md` und `WAS-FUNKTIONIERT.md` ohne Rückfrage committen und nach `main` pushen, in einem eigenen Commit nur mit diesen beiden Dateien. Vorher auf private Daten prüfen; liegen andere, noch nicht gepushte Commits vor, erst fragen.
- **Git-Historie:** kein Force-Push, kein Umschreiben veröffentlichter Commits.
- **Zugangsdaten:** `.env`, `.htpasswd`, Token, Local Keys, Schlüsselbund, `account.json`, `devices.json`, `config.json` und `state.json` mit echten Daten.
- **Private Ordner und Dateien:** `webseite/impressum.html`, `webseite/datenschutz.html` und die in `CLAUDE.local.md` genannten. Sie gehören nie in dieses Repository.
- **Andys eigene Einstellungen und Geräte:** `~/.config` (auch `gtk.css`), echte Lampen, Steckdosen, FRITZ!Box und Google-Notizen. Zum Testen Demo-Modus und eigenes `HOME` nutzen.

## Skills

Für wiederkehrende Aufgaben liegen Anleitungen in `./skills/`. Wenn Andy eine Aufgabe zum zweiten Mal gibt, schlag eine neue Anleitung vor.

Technisch: Claude Code findet Anleitungen automatisch nur in `.claude/skills/<aufgabe>/SKILL.md`. Dort liegt das Original, `skills/<aufgabe>` ist ein Link darauf. Neue Anleitungen genauso anlegen.

## Changelogs pflegen (Wunsch von Andy)

Bei **jeder** Änderung an einem Projekt in diesem Repository den passenden Changelog im selben Commit aktualisieren:

- `tuya-led/` → `tuya-led/CHANGELOG.md` (Versionsnummer auch in `tuya_led/app.py`, `VERSION = "…"`)
- `opendeck-tuya/` → `opendeck-tuya/CHANGELOG.md` (Version auch in `manifest.json`)
- `fritzinfo/` → `fritzinfo/CHANGELOG.md` (Version auch in `fritzinfo/fritzinfo/__init__.py`, `VERSION = "…"`); bei sichtbaren Änderungen die Bilder in `fritzinfo/screenshots/` neu aufnehmen (`tools/screenshot.py`, Demo-Modus, Design Gruvbox, 1060 px breit; `designs.png` = Reiter Internet in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `fritzinfo/README.md` anpassen
- `rustyfritz/` → `rustyfritz/CHANGELOG.md` (Version auch in `rustyfritz/Cargo.toml`, `version = "…"`, danach `cargo build`, damit `Cargo.lock` mitzieht); vor dem Commit `cargo test` und `cargo build --release` laufen lassen; bei sichtbaren Änderungen die Bilder in `rustyfritz/screenshots/` mit `tools/screenshots.sh` neu aufnehmen (Demo-Modus, eigenes `HOME`, Design Gruvbox, 1060 px breit; startet `xvfb-run` selbst und erzwingt X11, sonst öffnen sich die Fenster in der echten Wayland-Sitzung; erzeugt auch `designs.png`) und „Stand: Version x.y.z“ in `rustyfritz/README.md` anpassen. Funktionen von FritzInfo, die neu dazukommen, möglichst in beiden Apps nachziehen bzw. Andy darauf hinweisen.
- `keep-notizen/` → `keep-notizen/CHANGELOG.md` (Version auch in `keep-notizen/keep_notizen/config.py`, `VERSION = "…"`); bei sichtbaren Änderungen die Bilder in `keep-notizen/screenshots/` nur mit Testdaten neu aufnehmen und „Stand: Version x.y.z“ in `keep-notizen/README.md` anpassen. Master-Token, `config.json` und `state.json` niemals einchecken.
- `konverter/` → `konverter/CHANGELOG.md` (Version auch in `konverter/konverter/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `konverter/screenshots/` mit `tools/screenshot.py` neu aufnehmen (eigenes `HOME`, Testdateien, Design Gruvbox, 1020 × 640; `designs.png` = Reiter Bilder in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `konverter/README.md` anpassen

- `abfahrten/` → `abfahrten/CHANGELOG.md` (Version auch in `abfahrten/abfahrten/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `abfahrten/screenshots/` mit `tools/screenshot.py` neu aufnehmen (Demo-Modus, eigenes `HOME`, Design Gruvbox; `designs.png` = Haltestelle in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `abfahrten/README.md` anpassen

- `wlan-scanner/` → `wlan-scanner/CHANGELOG.md` (Version auch in `wlan-scanner/wlanscanner/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `wlan-scanner/screenshots/` mit `tools/screenshot.py` neu aufnehmen (Demo-Modus mit erfundenen Netzen, eigenes `HOME`, Design Gruvbox; `designs.png` = Reiter Kanäle in Hell, Dunkel, Gruvbox per `tools/designs.py`) und „Stand: Version x.y.z“ in `wlan-scanner/README.md` anpassen. Keine echten BSSIDs/SSIDs aus Andys Umgebung in Screenshots, Tests oder Beispielen.

- `bildwerkstatt/` → `bildwerkstatt/CHANGELOG.md` (Version auch in `bildwerkstatt/bildwerkstatt/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `bildwerkstatt/screenshots/` mit `tools/screenshot.py` neu aufnehmen (Beispielfoto, eigenes `HOME`, Design Gruvbox; `designs.png` = Zuschneiden in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `bildwerkstatt/README.md` anpassen

- `slopcheck/` → `slopcheck/CHANGELOG.md` (Version auch in `slopcheck/slopcheck/config.py`, `VERSION = "…"`); vor dem Commit `python3 tools/selbsttest.py` laufen lassen; bei sichtbaren Änderungen die Bilder in `slopcheck/screenshots/` mit `tools/screenshot.py` neu aufnehmen (erfundene Testbilder, eigenes `HOME`, Design Gruvbox, `GTK_THEME` nicht gesetzt; `designs.png` = Ergebnis in Hell, Dunkel, Gruvbox nebeneinander) und „Stand: Version x.y.z“ in `slopcheck/README.md` anpassen

- `claude-limits/` → `claude-limits/CHANGELOG.md` (Version auch in `claude-limits/metadata.json`, `version-name`); vor dem Commit `gjs -m test.js` laufen lassen; bei sichtbaren Änderungen `claude-limits/screenshots/designs.png` in einer unsichtbaren GNOME Shell mit erfundenen Werten neu aufnehmen (nie echte Kontowerte) und „Stand: Version x.y.z“ in `claude-limits/README.md` anpassen

Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/) auf Deutsch, neueste Version oben, Abschnitte „Neu“, „Geändert“, „Behoben“, „Sicherheit“, Datum im Format JJJJ-MM-TT. Einträge aus Sicht der Nutzerin bzw. des Nutzers schreiben (was ändert sich in der App?), technische Ursache kurz dazu.

## Webseite aktuell halten (Wunsch von Andy)

`webseite/` ist Andys Projektseite „Andys Linux-Projekte“ (nur HTML und CSS, kein JavaScript, keine Cookies, keine externen Dateien; Schriften IBM Plex Sans und Iosevka lokal in `fonts/`). Aufbau: `index.html` (Startseite mit Projektauswahl und Vorschau, „Zuletzt geändert“, Installation), `apps.html` (alle Apps), `tools.html` (Tuya Schalter für OpenDeck, Claude-Limits, Mailnag), gemeinsame `style.css`. Bei **jeder** Änderung an einem Projekt im selben Commit prüfen und nachziehen:

- Version an **zwei** Stellen: in der Projektauswahl der Startseite (`<span class="v">x.y.z</span>` in `index.html`) und unter der Überschrift des Abschnitts (`<div class="title">` in `apps.html` bzw. `tools.html`); dazu die Zeile „Stand: …“ in `webseite/README.md`
- „Zuletzt geändert“ in `index.html` (`<section class="changes">`): neue Funktionen oben eintragen, die fünf neuesten behalten; „Umfang“ in der Vorschau (gerundete Zeilen Python ohne `tools/` bzw. Rust) bei größeren Änderungen anpassen
- Funktionsliste (`<dl class="facts">`, je Punkt `<div><dt>…</dt><dd>…</dd></div>`), wenn sich Funktionen ändern – Texte aus Sicht von Besuchern, nichts behaupten, was nicht belegt ist
- Screenshots immer als Paar: `webseite/img/<projekt>/<name>-hell.webp` (Design Hell) und `<name>-dunkel.webp` (Design Gruvbox), verlustfreies WebP, gleiche Größe und gleicher Inhalt. Im HTML stehen beide Bilder mit `class="in-light"` bzw. `class="in-dark"`; `width`/`height` anpassen. Nur Demo- oder Testdaten, eigenes `HOME`, Schrift Adwaita Sans. Ohne `xvfb-run` geht es unsichtbar mit `mutter --headless --virtual-monitor 1920x1200`. LED-Steuerung und Keep-Notizen haben keinen Demo-Modus: mit erfundenen Geräten bzw. Notizen und ohne Netzwerk starten
- Die PNG-Bilder in `<projekt>/screenshots/` (für die READMEs) sind davon unabhängig und werden weiter nach den Regeln oben gepflegt
- Neues Projekt: Abschnitt in `apps.html` oder `tools.html` im gleichen Aufbau, Eintrag in der Sprungliste (`<ul class="jump">`), auf der Startseite ein Radioknopf (`id="p-…"`) und eine Vorschau (`<section class="pane" id="v-…">`) samt Zeile im `:has()`-Block von `style.css`, Icon nach `webseite/img/icons/`, Anzahl in den Einleitungen („Acht Programme …“, „Drei Helfer …“) und die `meta`-Beschreibungen anpassen
- `webseite/CHANGELOG.md` mit Datum ergänzen; haben sich Aufbau, Texte oder Bilder geändert, die betroffenen Seiten vor dem Commit einmal hell, dunkel und in Handybreite (390 px) ansehen (Playwright oder Chrome headless, `prefers-color-scheme`); bei einer reinen Versionsnummer nicht nötig
- Danach ein frisches ZIP bauen (nur eingecheckte Dateien aus `webseite/`, ohne `README.md`, `CHANGELOG.md`, `.htaccess` und `speeddial_v2/`). Impressum und Datenschutz gehören nur hinein, wenn sie sich geändert haben (siehe unten); ein ZIP mit ihnen darf nicht ins Repository
- Upload der Webseite: nur nach Andys Ja, Ablauf in `CLAUDE.local.md`; fehlt die Datei, Andy darauf hinweisen

Dieses Repository ist **öffentlich**. `webseite/impressum.html` und `webseite/datenschutz.html` enthalten Andys Anschrift und Telefonnummer und liegen deshalb **nur** im privaten Repository `YoMama78/webseite-privat` (in `.gitignore` eingetragen, niemals hier einchecken). Beide Dateien nur holen und ins ZIP legen, wenn sie sich ändern (z. B. neue Navigation oder Andys Wunsch), nicht bei jedem Update der Webseite; sie liegen ohnehin auf dem Server. Dann von dort holen (`add_repo` YoMama78/webseite-privat, dann klonen) und neben den Inhalt von `webseite/` legen; ist es nicht erreichbar, Andy darauf hinweisen. Kopf- und Fußzeile sind dort dieselben wie in `apps.html`; ändert sich die Navigation, beide Dateien mit anpassen (Text unverändert lassen). Dort nur auf seinen Wunsch etwas ändern.

## Favicon für Webseiten (Wunsch von Andy)

Jede Webseite bekommt immer ein passendes Favicon (Motiv und Farben zur Seite, bevorzugt als SVG, auch in 16 px erkennbar) und bindet es per `<link rel="icon">` ein. Hat die Seite ein Web-Manifest, verweist es auf dasselbe Icon.

## Markenliste aktuell halten (Wunsch von Andy)

`tuya-led/MARKEN.md` listet alle unterstützten Marken und Plattformen. Bei **jeder** Änderung, die neue Hersteller, Marken, Gerätetypen oder Einschränkungen betrifft, die Liste im selben Commit anpassen und die Zeile „Stand: LED-Steuerung **x.y.z**“ auf die neue Version setzen. Marken nur aufnehmen, wenn belegt ist, dass sie auf einer unterstützten Plattform laufen (Quelle prüfen, nicht raten).

## Screenshots aktuell halten (Wunsch von Andy)

`tuya-led/screenshots/` enthält die Bilder für die README (`favoriten.png`, `lampe.png`, `alle-geraete.png`, `gruppe.png`, `konten.png`, `designs.png`). Bei **jeder** sichtbaren Änderung der Oberfläche die betroffenen Screenshots im selben Commit neu aufnehmen und die Zeile „Stand: Version x.y.z“ unter der Bildtabelle in `tuya-led/README.md` anpassen. Nur mit Testgeräten bzw. Simulatoren aufnehmen – keine echten IP-Adressen, Geräte-IDs, Local Keys oder Kontodaten. Fenstergröße 620 × 960, Design Gruvbox (außer `designs.png`: Hell, Dunkel, Gruvbox nebeneinander).

## Designs und CSS für neue Apps (Wunsch von Andy)

Eine manuelle Design-Auswahl gibt es nur in Apps. Webseiten haben keinen Umschalter und orientieren sich immer am System (`prefers-color-scheme`).

Jede neue GTK4/libadwaita-App bekommt:

- **Design-Auswahl Hell, Dunkel und Gruvbox** – Gruvbox als Standard, Untermenü „Design“ im Hauptmenü (zustandsbehaftete Aktion `app.theme`), Auswahl in der Konfiguration gespeichert. Paletten und CSS aus `fritzinfo/fritzinfo/theme.py` übernehmen (gleiche Farben wie LED-Steuerung und Keep-Notizen); passend `Adw.ColorScheme.FORCE_DARK` bzw. `FORCE_LIGHT` setzen.
- **Robustes CSS** – alle App-Stile mit `Gtk.STYLE_PROVIDER_PRIORITY_USER + 1` (oder höher) laden, damit Andys eigenes `~/.config/gtk-4.0/gtk.css` nichts überdeckt. Eigene Farben mit spezifischen Selektoren setzen (z. B. `button.swatch.keep-red`) und `background-color` plus `background-image: none` angeben. Vor dem Ausliefern mit Andys echtem Theme testen: die in `CLAUDE.local.md` genannte Testdatei (Kopie seines `~/.config/gtk-4.0/gtk.css`, ein komplettes Gruvbox-GTK4-Theme) per `Gtk.CssProvider.load_from_path` mit `Gtk.STYLE_PROVIDER_PRIORITY_USER` laden und alle drei Designs prüfen – inklusive Popover, Checkboxen (sein Theme zeichnet sie als blasse runde Punkte) und farbiger Hintergründe.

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
