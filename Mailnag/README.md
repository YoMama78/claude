# Mailnag für GNOME 51

Angepasste Fassung des Mail-Benachrichtigungs-Daemons **Mailnag** und der passenden **GNOME-Shell-Erweiterung**, damit beides unter GNOME 51 mit aktuellem Python (getestet mit 3.13, im Einsatz unter Fedora mit 3.15) läuft.

| Ordner | Inhalt | Upstream |
|---|---|---|
| [`mailnag/`](mailnag/) | Mailnag-Daemon, komplett gepatcht | [pulb/mailnag](https://github.com/pulb/mailnag), Stand `7ef9105` |
| [`mailnag-gnome-shell/`](mailnag-gnome-shell/) | Panel-Erweiterung für GNOME Shell 51, jetzt mit gettext (Englisch, Deutsch) | [pulb/mailnag-gnome-shell](https://github.com/pulb/mailnag-gnome-shell), Stand `dd05a22` |
| [`patches/`](patches/) | Die Änderungen als Patches gegen den jeweiligen Upstream-Stand | |

Installation, Aufräumen und Fehlersuche: [INSTALLATION.md](INSTALLATION.md).

## Was geändert wurde

### Mailnag (`patches/mailnag-tls-fix.patch`)
- **`Mailnag/common/imaplib2.py`**: TLS-Verbindung über `ssl.SSLContext(PROTOCOL_TLS_CLIENT)` statt der entfernten `ssl.PROTOCOL_TLSv1` und `ssl.wrap_socket()`. Behebt `module 'ssl' has no attribute 'PROTOCOL_TLSv1'`. Das Serverzertifikat und der Hostname werden jetzt geprüft, früher wurde nichts geprüft. Außerdem `Thread.setDaemon()` durch `.daemon` ersetzt und ungültige Escape-Sequenzen im Testblock behoben.
- **`Mailnag/backends/imap.py`**: Raw-String für das `\Seen`-Flag (SyntaxWarning).
- **`Mailnag/common/plugins.py`**: `imp` (in Python 3.12 entfernt) durch `importlib` ersetzt. Der Plugin-Pfad wird aus dem Ort des installierten Pakets abgeleitet, `Mailnag/plugins/` ist ein vollständiges Paket (`__init__.py`).
- **`setup.py`**: Nutzt die tatsächlichen Installationspfade (`--prefix`, `--root`, `--user`, `/usr/local`) statt eines geratenen `/usr`. Behebt `FileNotFoundError` für `mailnag.desktop` beim Aktivieren des Autostarts.

### GNOME-Shell-Erweiterung (`patches/mailnag-gnome-shell-51.patch`)
- Umstellung auf ES-Module und die aktuelle Erweiterungs-API (Klasse `Extension`, Einstellungen mit libadwaita), `convenience.js` entfällt.
- Übersetzbar mit gettext: `po/` mit Vorlage und deutscher Übersetzung, Makefile-Ziele `locale`, `pot`, `update-po`. Behebt außerdem einen falschen Pfad im Ziel `install-local`.

### Neues Icon

Mailnag hat ein neues App-Icon im Stil von LED-Steuerung, FritzInfo & Co.: dunkle Platte, Gruvbox-Farben, gelber Briefumschlag mit roter „1“. Es liegt als `mailnag/data/icons/hicolor/scalable/apps/mailnag.svg` und in allen PNG-Größen (16–256 px) im Quellbaum und wird von `setup.py` mitinstalliert. Es ist nicht Teil der beiden Patches in `patches/`.

## Stand der Prüfung

Mailnag und die GNOME-Shell-Erweiterung sind im **täglichen Einsatz** unter Fedora mit GNOME 51 und Python 3.15 – mit echtem Postfach in einer echten GNOME-Shell-51-Sitzung. Vorab getestet wurde zusätzlich mit Platzhaltern für die GNOME-Module, einem lokalen TLS-Testserver und Testinstallationen in Temp-Verzeichnissen. Direkte Event-Signale (`key-press-event` u. ä.) sind in Shell 51 als veraltet markiert, funktionieren aber noch und wurden bewusst nicht umgestellt.

## Lizenz

Beide Projekte stehen unter der GNU GPL, Version 2 oder (nach Wahl) später, siehe die `LICENSE`-Dateien in den Ordnern. Urheber des Originals ist Patrick Ulbrich.
