# Installation: Mailnag + GNOME-Shell-Erweiterung

Installiert werden zwei Teile, in dieser Reihenfolge: zuerst der Mailnag-Daemon, dann die Erweiterung. Beide Ordner in diesem Verzeichnis enthalten bereits die Anpassungen für GNOME 51, es muss nichts mehr gepatcht werden.

| Teil | Ordner | Befehl | Ziel | root nötig |
|---|---|---|---|---|
| Mailnag | `mailnag/` | `sudo ./setup.py install` | `/usr/local/...` | ja |
| Erweiterung | `mailnag-gnome-shell/` | `make install-local` | `~/.local/share/gnome-shell/extensions/mailnag@pulb.github.com` | nein |

## 1. Voraussetzungen (Fedora)

```
sudo dnf install git python3-gobject libnotify gtk3 gdk-pixbuf2 \
    gstreamer1-plugins-base python3-dbus python3-pyxdg gettext libsecret \
    vala folks-devel
```

Das sind die üblichen Fedora-Paketnamen. Meldet `dnf` ein Paket als nicht gefunden, hilft `dnf search <name>`. `vala` und `folks-devel` braucht nur die Erweiterung (der Avatar-Helfer wird beim Installieren übersetzt), `gettext` beide Teile.

## 2. Repository holen

```
git clone https://github.com/YoMama78/claude
cd claude/Mailnag
```

## 3. Mailnag installieren

```
cd mailnag
sudo ./setup.py install
mailnag-config
```

In `mailnag-config` richtest du die Konten ein. Schließt du das Fenster, startet Mailnag automatisch. Mit dem Schalter für den Autostart legt das Programm `~/.config/autostart/mailnag.desktop` an.

## 4. Erweiterung installieren und aktivieren

Ohne `sudo`, als normaler Benutzer:

```
cd ../mailnag-gnome-shell
make install-local
gnome-extensions enable mailnag@pulb.github.com
```

Melde dich danach einmal ab und wieder an. Unter Wayland lädt die Shell neue Erweiterungen nur beim Anmelden. Danach erscheint das Mail-Symbol im Panel, sobald Mailnag läuft. Die Erweiterungs-Einstellungen findest du im Menü unter „Settings“.

## 5. Vor einer Neuinstallation aufräumen

Deine Einstellungen unter `~/.config/mailnag` und die Konten im Schlüsselbund bleiben dabei erhalten. Beende zuerst den laufenden Daemon.

```
pkill -f '/usr/local/bin/mailnag$'

sudo rm -rf /usr/local/lib/python3.15/site-packages/Mailnag
sudo rm -rf /usr/local/lib/python3.15/site-packages/mailnag-*.egg-info
sudo rm -f /usr/local/bin/mailnag /usr/local/bin/mailnag-config
sudo rm -rf /usr/local/share/mailnag
sudo rm -f /usr/local/share/applications/mailnag.desktop
sudo rm -f /usr/local/share/applications/mailnag-config.desktop
sudo rm -f /usr/local/share/metainfo/mailnag.appdata.xml
sudo find /usr/local/share/locale -name mailnag.mo -delete
sudo find /usr/local/share/icons -name mailnag.png -delete
```

Die Erweiterung entfernst du so:

```
gnome-extensions disable mailnag@pulb.github.com
rm -rf ~/.local/share/gnome-shell/extensions/mailnag@pulb.github.com
```

Der Pfad `python3.15` gilt für die aktuelle Python-Version. Bei einem Python-Update ändert er sich, prüfe ihn dann mit `ls /usr/local/lib`.

## 6. Fehlersuche

| Meldung oder Symptom | Ursache | Lösung |
|---|---|---|
| `PROTOCOL_TLSv1`, `No module named 'imp'` | Mailnag ohne die Anpassungen installiert | Aufräumen (Abschnitt 5), aus diesem Ordner neu installieren |
| `FileNotFoundError` für `/usr/share/applications/mailnag.desktop` | Mailnag mit dem alten `setup.py` installiert | Aufräumen, neu installieren |
| `SSLCertVerificationError` | Mailnag prüft das Zertifikat des Mailservers jetzt (selbstsigniert oder abgelaufen fällt auf) | Zertifikat des Servers korrigieren |
| `msgfmt` oder `valac` nicht gefunden | `gettext` oder `vala` fehlt | Paket nachinstallieren, Befehl wiederholen |
| Keine Absender-Avatare im Menü | Der Helfer `aggregate-avatars` fehlt oder findet keine Kontaktfotos | Siehe „Avatare prüfen“ unten |
| Symbol fehlt im Panel | Erweiterung nicht aktiviert, nicht neu angemeldet oder Mailnag läuft nicht | `gnome-extensions info mailnag@pulb.github.com`, `pgrep -af mailnag`, neu anmelden |

Bei allem anderen helfen die Meldungen der Shell: `journalctl --user -b | grep -i mailnag` zeigt das Protokoll der aktuellen Sitzung. Fehler der Erweiterung stehen außerdem in Looking Glass (Alt+F2, dann `lg`).

### Avatare prüfen

Die Avatare kommen nicht von Mailnag, sondern aus deinen Kontakten: Der Helfer `aggregate-avatars` fragt über libfolks (Evolution-Kontakte, Online-Konten wie Google oder Nextcloud) alle Kontakte mit Foto und E-Mail-Adresse ab und legt die Bilder in `$XDG_RUNTIME_DIR/aggregate-avatars-cache/` ab. Die Erweiterung ordnet sie der Absenderadresse zu. Prüfen:

```
which aggregate-avatars || ls ~/.local/share/gnome-shell/extensions/mailnag@pulb.github.com/aggregate-avatars
aggregate-avatars        # Ausgabe: adresse;pfad;adresse;pfad;…
```

Bleibt die Ausgabe leer, hat libfolks keine Kontakte mit Foto und Adresse. Ist der Befehl nicht da, `make install` oder `make install-local` neu ausführen (braucht `vala` und `folks-devel`). In der Erweiterung muss „Avatare anzeigen“ eingeschaltet sein.

**Google-Kontakte:** Synchronisiert werden nur Kontakte unter „Meine Kontakte“. Adressen unter „Weitere Kontakte“ (die Google automatisch aus Mails ablegt) kommen nicht an, auch ihre Fotos nicht. Fehlt ein Avatar, den Kontakt auf contacts.google.com zu „Meine Kontakte“ hinzufügen und die nächste Synchronisierung abwarten. Er braucht dort ein echtes Foto, ein Buchstaben-Avatar von Google zählt nicht, und die E-Mail-Adresse muss genau die des Absenders sein.

## Eine Sprache hinzufügen

Die Erweiterung ist mit gettext übersetzbar (Textdomäne `mailnag-gnome-shell`, Quellsprache Englisch, Deutsch ist enthalten):

```
cd mailnag-gnome-shell
msginit -l fr -i po/mailnag-gnome-shell.pot -o po/fr.po
echo fr >> po/LINGUAS
make install-local
```

Nach Änderungen an übersetzbaren Texten aktualisiert `make update-po` die Vorlage und die vorhandenen Übersetzungen.
