# Changelog – LED-Steuerung

Alle Änderungen an der App, die neueste Version oben.
Das Format folgt [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [Unveröffentlicht]

### Geändert
- Screenshots in der README mit der aktuellen Version neu aufgenommen; an der App selbst ändert sich nichts. Standangabe der Markenliste auf 3.19.2 gesetzt (keine neuen Marken).

## [3.19.2] – 2026-12-15

### Geändert
- Über-Dialog überarbeitet: Entwickler „Andreas Rohr“, Lizenz GPL 3.0, kein Copyright-Vermerk mehr, Knopf „Quellcode auf GitHub“ unter Details, ausführlicher Beschreibungstext unter Details und der Hinweis, dass die App mit Claude AI realisiert wurde (Details und Credits).
- Lizenz von MIT auf **GNU GPL 3.0** umgestellt.
- Lizenzdatei `LICENSE` mit dem Text der GNU GPL 3.0 hinzugefügt; README mit Abschnitt „Lizenz“.

## [3.19.1] – 2026-12-14

### Neu
- **Anzahl der Leuchtmodi einstellbar:** Lichterketten mit mehr als 8 Modi bekommen auf ihrer Seite die Zeile „Anzahl Leuchtmodi“ (1–64). Die Auswahl „Modus 1 … n“ passt sich sofort an, die Einstellung wird beim Gerät gespeichert. Meldet die Kette einen höheren Modus (z. B. in der App gewählt), erweitert die App die Liste automatisch.

## [3.19.0] – 2026-12-13

### Neu
- **Effekte für Lichterketten ohne Farbe** (z. B. Weihnachtsbaum-Beleuchtung, Tuya-Kategorie „dc“): Ketten, die keinen Modus-Datenpunkt haben und ihren Leuchtmodus in einem herstellereigenen Datenpunkt ab 101 ablegen (erstes Byte = Modus, danach z. B. Helligkeit und Tempo), zeigen jetzt „Modus 1“ bis „Modus 8“. Der laufende Modus wird erkannt, auch wenn er in der App gewählt wurde; die übrigen Einstellungen (z. B. Tempo) bleiben beim Wechsel erhalten. Mit „Merken …“ lässt sich jeder Modus samt Tempo unter eigenem Namen speichern.

### Behoben
- Geräte ohne Modus-Datenpunkt bekommen beim Wechsel von Effekt oder Lichtart keinen Modus-Befehl mehr geschickt, den sie nicht kennen.

## [3.18.1] – 2026-12-10

### Neu
- README mit Screenshots: Favoriten, Lampenseite mit Effekt, Alle Geräte, Gruppe, Konten mit Abschnitt „Sicherheit“ und die drei Designs nebeneinander (Ordner `screenshots/`, aufgenommen mit Testgeräten).

### Behoben
- Beim Wechsel des Designs behielt der Helligkeitsregler einer offenen Lampenseite die alte Farbe, bis sich der Zustand der Lampe änderte. Offene Seiten übernehmen die neuen Farben jetzt sofort.

## [3.18.0] – 2026-12-10

### Neu
- **Designs „Hell“, „Dunkel“ und „Gruvbox“:** Unter Menü → Design lässt sich das Aussehen wählen. „Hell“ und „Dunkel“ nutzen neutrale Töne wie GNOME, „Gruvbox“ ist das bisherige warme Design und bleibt Standard. Der Wechsel wirkt sofort – auch auf gezeichnete Kacheln, Helligkeitsring und Steckdosen – und wird gespeichert (`settings.json`). Das Kamerafenster übernimmt das gewählte Design beim Öffnen.
- Im hellen Design werden sehr helle Lichtfarben (z. B. Weißlicht) für Ring, Helligkeitsregler und Kachel-Leuchten leicht abgedunkelt, damit sie auf hellem Grund sichtbar bleiben.

### Geändert
- Alle Farben der gezeichneten Bausteine kommen jetzt aus dem aktiven Design statt aus fest eingetragenen Gruvbox-Werten.

## [3.17.1] – 2026-12-07

### Behoben
- **Kamera in Celluloid etwa 10 Sekunden verzögert:** Celluloid und mpv puffern Netzwerkstreams standardmäßig mehrere Sekunden vor. Beim Öffnen im externen Player startet die App sie jetzt mit dem mpv-Profil `low-latency` und ohne Zwischenspeicher. VLC bekommt einen kleinen Netzwerkpuffer (300 ms statt 1 s), ffplay die passenden Optionen ohne Puffer.

## [3.17.0] – 2026-12-07

### Sicherheit
- **Kennwörter und Schlüssel im Schlüsselbund:** Tapo-Kennwort, Tuya-Access-Secret, Smart-Life-Tokens, WiZ-Signierschlüssel, Local Keys, Gerätetokens (Xiaomi, Nanoleaf) und Kamerakennwörter liegen jetzt verschlüsselt im Schlüsselbund der Anmeldung (GNOME-Schlüsselbund bzw. KWallet, über libsecret) statt im Klartext in `account.json`/`devices.json`. Vorhandene Daten verschiebt die App beim ersten Start automatisch. Ohne Schlüsselbund bleibt alles wie bisher in den Dateien; mit `TUYA_LED_NO_KEYRING=1` holt die App die Zugangsdaten zurück in die Dateien. Ist der Schlüsselbund gesperrt, gehen keine Daten verloren.
- **Kamerakennwort nicht mehr in der Prozessliste:** Beim Öffnen im externen Player (mpv, Celluloid, VLC, Totem) stand der Stream-Link samt Kamerakennwort bzw. Cloud-Token auf der Befehlszeile – für alle Benutzer des Rechners per `ps` sichtbar. Die App übergibt ihn jetzt über eine nur für dich lesbare Wiedergabeliste, die nach einer Minute gelöscht wird (ffplay unterstützt das nicht und steht deshalb zuletzt in der Auswahl). Nur rtsp/http(s)-Links werden an den Player übergeben.
- Zu offene Rechte im Konfigurationsordner (z. B. nach dem Zurückspielen eines Backups) setzt die App beim Start auf 0700/0600. Temporäre Dateien beim Speichern werden exklusiv und ohne Symlink-Verfolgung angelegt.
- Gerätenamen aus dem Netz (z. B. Nanoleaf-Suche, Gruppen-Dialog) werden vor der Anzeige maskiert, damit Sonderzeichen keine Formatierung auslösen.

### Neu
- Unter Menü → Konten → **Sicherheit** steht, wo Kennwörter und Schlüssel liegen. Die Diagnose zeigt das ebenfalls.
- `install.sh` installiert libsecret mit GObject-Introspection (Fedora: `libsecret`, Ubuntu/Debian: `gir1.2-secret-1`).

## [3.16.5] – 2026-12-06

### Behoben
- **Tapo: Helligkeit im Segment-Effekt setzte den Strip weiterhin auf die Farbe zurück.** Direkt nach dem Start eines Effekts war die zwischengespeicherte Geräteinfo noch veraltet („kein Effekt“), deshalb ging die Helligkeit an die normale Lichtsteuerung. Die App richtet sich jetzt zuerst nach dem Effekt, den sie selbst gesetzt hat, und startet den Segment-Effekt mit der neuen Helligkeit neu. Ist der Strip schon an, schickt sie kein zusätzliches „Einschalten“ mehr.

## [3.16.4] – 2026-12-06

### Neu
- **44 Dreamlight-Szenen für RGBIC-Strips** wie LSC Smart Connect (Eisblau, Nordlicht, Weihnachten, Neonwelt, Planetenreise …) – dieselben Szenen wie in der LSC-App, mit deutschen Namen. Erkannt wird ein solcher Strip am Szenen-Datenpunkt 51 oder, wenn er den nicht meldet, an Streifenlänge und Pixelzahl (DP 46/47/53). Gilt auch für künftige Strips dieser Bauart. Szenendaten aus dem Projekt tuya-local.
- Meldet ein Strip nicht, welche Szene läuft, zeigt die App die zuletzt hier gewählte Szene an.

### Behoben
- **Tapo: Helligkeit im Segment-Effekt setzte den Strip auf die vorherige Farbe zurück.** Die App ändert die Helligkeit jetzt über den Effekt selbst (`apply_segment_effect_rule` mit neuer Helligkeit), der Effekt läuft weiter.

### Geändert
- Die Terminal-Meldung „Szenen-Datenpunkte nachgefragt“ zeigt jetzt auch die Werte.

## [3.16.3] – 2026-12-06

### Behoben
- **Gemerkte Tapo-Segment-Effekte ließen sich nicht starten** („… nimmt den Effekt nicht an (Error querying device …)“). L920/L930 starten Segment-Effekte über `apply_segment_effect_rule`, nicht über `set_segment_effect_rule`. Die App nutzt jetzt diesen Befehl, setzt eine fehlende Helligkeit auf die aktuelle und versucht bei abgelehnten Zusatzfeldern die Kurzform des Effekts.

## [3.16.2] – 2026-12-06

### Behoben
- **LSC-Strips: „Merken …“ fehlte** trotz „Szene aus der App“. Manche Strips legen ihre Szenen in einem herstellereigenen Datenpunkt ab und melden ihn nur auf ausdrückliche Nachfrage. Die App fragt diese Datenpunkte jetzt nach, solange eine Szene läuft, und merkt sich alle Szenendaten des Geräts zusammen. Danach erkennt sie die Szene wieder und kann sie selbst starten – unabhängig davon, welchen Datenpunkt der Hersteller verwendet.
- **Tapo-Strips: eigener Effekt wurde nicht angezeigt.** Neben den Effekten erkennt die App jetzt auch Segment-Effekte (Feld `segment_effect`, z. B. bei L920/L930) und künftige Effektfelder; Effekte mit gemeldeter Helligkeit 0 werden nicht mehr übersehen. Gemerkte Segment-Effekte werden wieder gestartet, die Helligkeit läuft dabei über die normale Helligkeit.
- Die Scheibe zeigt bei jeder laufenden Szene „Szene“ statt „neutralweiß“, und die Farbtemperatur-Leiste ist währenddessen ausgeblendet.

### Geändert
- `diagnose.py` zeigt alle Effektfelder von Tapo-Strips (inkl. `get_lighting_effect` und `get_segment_effect_rule`) sowie alle Datenpunkte gespeicherter Tuya-Lampen, auch nach Nachfrage – damit lassen sich unbekannte Szenen-Formate erkennen.

## [3.16.1] – 2026-12-05

### Behoben
- **Eigene Tapo-Effekte ließen sich nicht übernehmen:** Läuft ein in der Tapo-App gespeicherter Effekt auf einem Strip (z. B. L920/L930), zeigt die Lampenseite jetzt „Szene aus der App“ und den Knopf „Merken …“; der Name aus der Tapo-App ist vorausgefüllt. Danach steht der Effekt in der Effektliste und wird auch erkannt, wenn er aus der Tapo-App gestartet wird. Ursache: python-kasa meldet solche Effekte als „aus“, weil die Tapo-App sie nicht als „custom“ kennzeichnet. Die App liest den laufenden Effekt jetzt direkt aus den Gerätedaten und holt beim Merken die vollständige Effektbeschreibung (Farben, Abfolge) vom Gerät.

### Geändert
- Eigene Tapo-Effekte werden nicht mehr automatisch gemerkt, sondern wie bei Tuya über „Merken …“ – so landen keine ungewollten Einträge in der Liste. Bereits gemerkte Effekte bleiben erhalten.
- Merken läuft im Hintergrund, die Oberfläche hängt dabei nicht.
- `diagnose.py` zeigt bei Tapo-Strips die Rohdaten des laufenden Lichteffekts.

## [3.16.0] – 2026-12-05

### Neu
- **Effekte für Tapo-Lampen und -Strips:** Auf der Lampenseite erscheinen alle Effekte, die das Gerät meldet – bei L900/L920/L930 z. B. Aurora, Christmas, Flicker, Ocean, Rainbow, bei Lampen wie der L530 Party und Relax. Helligkeit ändert sich im laufenden Effekt, Farbe oder Weiß beendet ihn. Eigene Effekte aus der Tapo-App werden automatisch gemerkt, sobald sie einmal laufen, und lassen sich danach wieder starten. Technisch: Modul `LightEffect` von python-kasa, daher kommen neue Modelle ohne Anpassung mit.
- **Effekte für Tuya, LSC Smart Connect, Lidl Home und Ledvance:** acht mitgelieferte Effekte (Regenbogen fließend/springend, Party, Ozean, Sonnenuntergang, Wald, Kerzenlicht, Atmen) für alle Lampen und Strips mit Szenen-Datenpunkt `scene_data_v2`; ältere Lampen zeigen ihre vier festen Szenen. Lokal und über die Cloud. Technisch: neues Modul `tuya_scenes.py`, das den Szenen-Datenpunkt am Gerät erkennt, statt Modelle aufzulisten.
- **„Laufende Szene merken“:** Läuft eine Szene aus der Smart-Life- oder LSC-App (z. B. ein Lauflicht auf einem RGBIC-Strip), zeigt die App „Szene aus der App“ und bietet „Merken …“ an. Nach Eingabe eines Namens steht die Szene in der Effektliste; unter „Gemerkte Effekte“ lässt sie sich wieder löschen. Gespeichert in `devices.json` beim Gerät.

### Geändert
- `MARKEN.md`: Effekte und Szenen bei Tuya-Marken, Tapo und Ledvance ergänzt.

## [3.15.1] – 2026-12-03

### Geändert
- **README: Abschnitt „Projektstruktur“** mit Dateibaum aller Dateien und ihrer Aufgabe, gruppiert nach Oberfläche, Unterbau und Herstellermodulen, plus „Nach der Installation“: wohin `install.sh` die Dateien legt und welche Dateien unter `~/.config/tuya-led/` deine Daten enthalten. Ersetzt den bisherigen Abschnitt „Programmaufbau“. Keine Änderung in der App.

## [3.15.0] – 2026-12-01

### Neu
- **Govee:** Unter Menü → Konten → „Govee“ findet die App Govee-Lampen und -Strips im Heimnetz und steuert Ein/Aus, Helligkeit, Farbe und Farbtemperatur – lokal über Govees offizielle LAN-Schnittstelle, ohne Konto. Voraussetzung: „LAN Control“ ist in der Govee-Home-App eingeschaltet. Für Netze ohne Multicast lassen sich IP-Adressen eintragen. Geräte, die bei einer Suche nicht antworten, bleiben in der Liste. Technisch: neues Modul `govee.py` (nur Standardbibliothek); Port 4002 wird je Abfrage nur kurz belegt, damit App und OpenDeck-Plugin nebeneinander laufen.
- **Nanoleaf:** Unter Menü → Konten → „Nanoleaf“ lassen sich Light Panels, Canvas, Shapes, Elements und Lines per Knopfdruck koppeln (IP eintragen oder „Suchen“ per mDNS). Gesteuert werden Ein/Aus, Helligkeit, Farbe, Farbtemperatur und Effekte. Technisch: neues Modul `nanoleaf.py` (OpenAPI, nur Standardbibliothek).
- **Effekte auf der Lampenseite:** Meldet eine Lampe Effekte (bisher Nanoleaf), gibt es die Auswahl „Effekt“. Die Scheibe und die Kacheln zeigen den laufenden Effekt (z. B. „An, 90 %, Effekt „Nemo““), die Helligkeit lässt sich ändern, ohne den Effekt zu beenden, und „Weiß“/„Farbe“ oder „Kein Effekt“ beendet ihn.

### Geändert
- Diagnose kennt Govee und Nanoleaf und prüft deren Erreichbarkeit.
- `MARKEN.md`: Govee und Nanoleaf mit unterstützten Modellen und Einschränkungen ergänzt.

## [3.14.1] – 2026-12-01

### Neu
- **Markenliste `MARKEN.md`:** Übersicht aller unterstützten Plattformen und Marken mit Gerätetypen, Verbindungsart und Version, ab der sie unterstützt werden – auch Marken, die auf Tuya oder WiZ aufbauen (z. B. Lidl Home, LSC Smart Connect, Nedis SmartLife, Philips Smart LED „Connected by WiZ“, Trio), sowie eine Liste, was nicht unterstützt wird (z. B. Philips Hue, IKEA). In der README verlinkt; wird mit jeder Erweiterung aktualisiert.

### Geändert
- `backend.py`: doppelten Abschnittskopf entfernt (Überbleibsel der Aufteilung in 3.12.1). Keine Änderung in der App.

## [3.14.0] – 2026-11-29

### Neu
- **Diagnose in der App:** Unter Menü → Konten → „Diagnose ausführen“ läuft das Diagnoseskript in einem eigenen Fenster. Die Ausgabe erscheint live, Fehler sind rot, erreichbare Geräte grün markiert. Mit „Kopieren“ lässt sie sich weitergeben (ohne Passwörter, Keys oder Tokens), mit „Erneut ausführen“ neu starten. Ein bereits offenes Diagnosefenster wird nach vorne geholt statt doppelt gestartet.
- **Installation unter Ubuntu und Debian:** `install.sh` erkennt Fedora sowie Debian/Ubuntu und Ableger (Linux Mint, Pop!_OS, Zorin …) und installiert die Systempakete per dnf bzw. apt. Unter Debian/Ubuntu wird pip trotz PEP-668-Sperre nur in `~/.local` installiert. Vor den Python-Paketen prüft das Skript GTK 4 und libadwaita (mindestens 1.5) und bricht bei zu alten Systemen mit klarer Meldung ab.

### Geändert
- **Diagnoseskript für alle Hersteller:** Zeigt jetzt App-, Python-, GTK- und libadwaita-Version, alle Bibliotheken samt Zweck (auch pywizlight und python-miio), sucht WiZ-Geräte, listet Ledvance- und Xiaomi-Geräte und prüft deren Erreichbarkeit. Bisher kannte es nur Tuya und Tapo und brach bei einem WiZ-Konto ab.
- **Passendes Python wählen:** Ist `python3` auf ein nachinstalliertes Python umgestellt (deadsnakes, pyenv, update-alternatives), nimmt `install.sh` das System-Python, zu dem die GTK-Anbindung gehört, und merkt es sich in `~/.local/share/tuya-led/python` (nutzt auch das OpenDeck-Plugin).
- Der Starter im Anwendungsmenü verweist mit vollem Pfad auf `~/.local/bin/tuya-led`. Sonst fand das Menü die App nach der ersten Installation unter Ubuntu erst nach einer neuen Anmeldung.
- Startseite ohne Konto nennt jetzt alle Hersteller.

### Behoben
- **WiZ-Suche bei belegtem Port 38899** (z. B. wenn Home Assistant auf demselben PC läuft): verständliche Meldung statt „Address already in use“; bekannte Geräte funktionieren weiter.

## [3.13.0] – 2026-11-28

### Neu
- **Xiaomi-Ventilatoren:** Unter Menü → Konten → „Xiaomi / Mi Home“ lassen sich Xiaomi-Ventilatoren mit IP-Adresse und Token hinzufügen. Die App erkennt das Modell selbst und bietet je nach Gerät Ein/Aus, Lüfterstufe, Geschwindigkeit, Schwenken und Schwenkwinkel, Modus (z. B. Naturwind, Schlafmodus), Ausschalt-Timer, Kindersicherung, Signalton und Display-Licht. Gesteuert wird lokal. Technisch: neues Modul `xiaomi.py` auf Basis von python-miio; bei neueren Modellen (MIoT) wird die Gerätebeschreibung einmalig von miot-spec.org geholt und in devices.json gespeichert, ohne Internet greifen die Tabellen aus python-miio.
- **Rubrik „Ventilatoren“** mit eigenem Symbol in Favoriten, Geräteliste und Gruppen-Dialog (gilt auch für Tuya-Ventilatoren, Kategorie `fs`). Auf der Kachel steht z. B. „An, 77 %“.
- Auswahlwerte wie „Stufe 3“, „120°“, „Naturwind“ oder „Schlafmodus“ werden auf Deutsch angezeigt.

### Geändert
- `install.sh` und `requirements.txt` installieren zusätzlich `python-miio`; scheitert das am alten Modul `netifaces`, wird python-miio ohne diese (für die App unnötige) Abhängigkeit installiert.

## [3.12.1] – 2026-11-27

### Geändert
- **Eigene Datei für Tuya:** Die Tuya-Anbindung (Cloud-Konten, Smart-Life-Anmeldung, LAN-Suche, lokale Steuerung) liegt jetzt in `tuya.py`, wie Tapo (`tapo.py`), WiZ (`wiz.py`) und Ledvance (`ledvance.py`). `backend.py` enthält nur noch den gemeinsamen Unterbau aller Hersteller. In der App ändert sich nichts. Technisch: Tuya-Lampen und -Geräte heißen jetzt `TuyaLight` und `TuyaDevice`; `Light` und `GenericDevice` sind die Basisklassen. Alte Importe wie `from tuya_led.backend import scan_lan` funktionieren weiter.
- README: neuer Abschnitt „Programmaufbau“ mit allen Modulen.

## [3.12.0] – 2026-11-27

### Neu
- **Philips WiZ:** WiZ-Lampen und -Steckdosen lassen sich unter Menü → Konten → „Philips WiZ“ einbinden. Die App findet sie im Heimnetz ohne Konto und steuert Ein/Aus, Helligkeit, Farbtemperatur und Farbe, bei Steckdosen auch die Leistung. Für neuere Firmware, die nur signierte Befehle annimmt, lässt sich der Signierschlüssel eintragen oder die Exportdatei der WiZ-App öffnen; enthaltene Gerätenamen übernimmt die App. Technisch: neues Modul `wiz.py` auf Basis von pywizlight (≥ 0.6.7 für Signaturen).
- **Ledvance / Osram Smart+ WiFi:** Geräte aus der Ledvance-App lassen sich unter Menü → Konten → „Ledvance“ mit Geräte-ID und Local Key hinzufügen. IP-Adresse, Protokollversion und Gerätetyp (Lampe, Steckdose, Steckdosenleiste) erkennt die App selbst; gesteuert wird rein lokal. Technisch: neues Modul `ledvance.py`, nutzt tinytuya.
- **Geräte umbenennen:** Auf jeder Geräteseite gibt es unter „Verbindung“ ein Namensfeld. Eigene Namen bleiben bei der nächsten Gerätesuche erhalten (`custom_name` in devices.json).

### Geändert
- Herstellerzusatz in Listen, Gruppen und Kacheln jetzt auch für „WiZ“ und „Ledvance“ (bisher nur „Tapo“).
- `install.sh` und `requirements.txt` installieren zusätzlich `pywizlight`.

### Behoben
- **Tapo-Geräte nach dem Start „Nicht erreichbar“:** Die erste Abfrage lief, bevor das Tapo-Konto verbunden war. Sie wird jetzt direkt nach dem Verbinden nachgeholt (gilt auch für WiZ) statt erst in der nächsten Runde.
- Die Überschrift „Messwerte & Status“ und der Hilfetext „So bekommst du Access ID & Secret“ wurden nicht angezeigt (unmaskiertes „&“ im GTK-Markup).
- Im Konten-Dialog fehlte beim Developer-Projekt der Untertitel aus demselben Grund.

## [3.11.4] – 2026-11-26

### Geändert
- **Höheres Startfenster:** Das Fenster öffnet sich jetzt 960 statt 880 Pixel hoch. Bei vier Gruppen und sechs Favoriten war die unterste Kachel („Weitere Favoriten …“) bisher abgeschnitten.
- **Eigenes App-Symbol:** Der Starter im GNOME-Menü nutzt jetzt das Symbol `tuya-led` statt des allgemeinen Helligkeitssymbols (`Icon=tuya-led` in der .desktop-Datei). Nach `./install.sh` wird die neue .desktop-Datei übernommen.

## [3.11.3] – 2026-11-26

### Behoben
- **Leere Rubrik „Einstellungen“:** Bei Steckdosen und Leisten ohne einstellbare Optionen (z. B. kein Countdown, keine Kindersicherung) stand die Überschrift „Einstellungen“ ohne Inhalt auf der Geräteseite. Sie erscheint jetzt nur noch, wenn es darunter auch etwas einzustellen gibt. Ursache: Die App hat die Schuko-Dosen und die Verbrauchsanzeige fälschlich zu den Einstellungen gezählt.

## [3.11.2] – 2026-11-26

### Behoben
- **Lampenseite öffnete sich nicht mehr:** Seit 3.11.1 passierte beim Antippen einer Lampe nichts. Die Prüfung, ob du gerade im HEX-Feld tippst, nutzte einen Funktionsnamen, den GTK nicht kennt. Dadurch brach der Aufbau der Seite ab.

### Geändert
- Lässt sich eine Geräteseite nicht öffnen, erscheint jetzt ein Hinweis mit dem Grund statt gar keiner Reaktion.

## [3.11.1] – 2026-11-26

### Behoben
- **„Übernehmen“ beim HEX-Code:** Der Klick auf den Knopf nahm dem Feld den Fokus, und die App schrieb sofort wieder die alte Farbe hinein, bevor der neue Code gelesen wurde. Jetzt übernimmt der Knopf den eingetippten Code genauso wie Enter.
- **Farbregler wieder mit sichtbarem Verlauf:** Links vom Knopf erschien weiterhin eine einfarbige Füllung, und die Knöpfe zeigten nicht ihre Farbe. Wahrscheinliche Ursache ist ein eigenes GTK-Theme (`~/.config/gtk-4.0/gtk.css`): Es hat Vorrang vor den Regeln einer App und überdeckt dann die Regler. Das Design der LED-Steuerung hat jetzt Vorrang vor solchen Themes, betrifft aber nur das eigene Fenster.

## [3.11] – 2026-11-26

### Neu
- **HEX-Code für Farben:** Unter „Eigene Farbe“ gibt es das Feld „HEX-Code“. Gib dort eine Farbe wie `#FF8800`, `ff8800` oder `#F80` ein und bestätige mit Enter oder „Übernehmen“. Das Feld zeigt immer den HEX-Code der aktuellen Farbe an. Dunkle Codes wie `#331100` dimmen die Lampe entsprechend, weil der Code auch die Helligkeit enthält.

### Geändert
- **Schieberegler zeigen ihre Farbe durchgehend:** Bei Farbton, Sättigung und Farbtemperatur ist der Verlauf jetzt auch links vom Knopf sichtbar und wird nicht mehr von der grünen Akzentfarbe überdeckt. Die Knöpfe selbst sind größer und zeigen die Farbe an ihrer Position. Beim Helligkeitsregler hat der Knopf die Farbe, in der die Lampe gerade leuchtet.

## [3.10.1] – 2026-11-25

### Behoben
- **Sync-to-Sound-Schalter entfernt:** Der Schalter ließ sich einschalten, sprang aber nach wenigen Sekunden von selbst zurück. Grund: Tapo-Strips haben kein eigenes Mikrofon. Den Ton nimmt das Handy mit der Tapo-App auf und schickt ihn laufend über das WLAN an den Strip. Fehlt dieser Datenstrom, schaltet der Strip die Funktion selbst wieder ab. Starte Sync-to-Sound deshalb in der Tapo-App. Läuft es dort, zeigen Kachel und Geräteliste der LED-Steuerung weiterhin „Sync-to-Sound“ an.

## [3.10] – 2026-11-25

### Neu
- **Sync-to-Sound für Tapo-LED-Strips:** Auf der Lampenseite gibt es den Schalter „Sync-to-Sound“, damit folgt der Strip dem Takt der Musik im Raum. Er erscheint nur bei Strips, die die Funktion selbst melden (Einstellung `music_rhythm_enable`, z. B. Modelle mit eigenem Mikrofon). Bei Modellen, die dafür das Handy-Mikrofon nutzen, geht das nur in der Tapo-App.
- Bei eingeschaltetem Sync-to-Sound zeigen Kachel und Geräteliste „Sync-to-Sound“ statt der Farbe.
- `diagnose.py` zeigt bei Tapo-Lichtern alle Musik-Einstellungen, die das Gerät meldet.

## [3.9.2] – 2026-11-25

### Behoben
- **Schwenken am Endanschlag:** Die Kamera meldet dort den Fehler -100000. Die App hatte das als Verbindungsproblem behandelt und sich immer wieder neu angemeldet. Danach sperrte sich die Kamera eine Weile, und es gab nur noch Zeitüberschreitungen. Jetzt erscheint „Endanschlag erreicht“, und der Pfeil in diese Richtung ist gesperrt, bis die Kamera in eine andere Richtung schwenkt.
- **Allgemein bei Tapo:** Antwortet ein Gerät mit einem Fehlercode, meldet sich die App nicht mehr neu an. Das tut sie nur noch bei echten Verbindungsabbrüchen. Das verhindert die Sperre nach zu vielen Anmeldungen, auch bei Steckdosen und Lampen.

### Geändert
- Schwenkbefehle werden nacheinander gesendet. Schnelles Klicken staut keine Befehle mehr auf.
- Antwortet die Kamera nicht, erscheint eine verständliche Meldung statt des technischen Fehlertexts.

## [3.9.1] – 2026-11-25

### Behoben
- Am Ende von `diagnose.py` erschien mehrfach die harmlose Meldung „Unclosed client session“. Die Verbindungen zu Tapo-Geräten werden jetzt sauber geschlossen, im Diagnose-Skript auch nach einem Fehler und in der App beim Beenden.

## [3.9] – 2026-11-25

### Neu
- **Kamera schwenken und neigen** (z. B. Tapo C200/C210/C220): Im Videofenster erscheint unten rechts ein Steuerkreuz, die Pfeiltasten der Tastatur funktionieren auch. Es wird nur bei Kameras angezeigt, die das können und deren Steuerung erlaubt ist (Drittanbieter-Kompatibilität).
- **Hinweis auf abgelehnte Tapo-Geräte:** Antwortet ein Gerät bei der Suche, lehnt aber die Anmeldung ab, zeigt die App das an. Ein Knopf „Was tun?“ erklärt die Schritte und bietet „Neu suchen“ an. Bisher verschwanden solche Geräte stillschweigend.
- `diagnose.py` listet abgelehnte Tapo-Geräte mit IP-Adresse und Lösungshinweis auf.

## [3.8.1] – 2026-11-25

### Behoben
- Wird eine Tapo-Kamera erst als reine Live-Bild-Kamera aufgenommen und später vollwertig erkannt (z. B. nach dem Einschalten der „Drittanbieter-Kompatibilität“ in der Tapo-App), übernimmt die App jetzt **Kamerakonto, Bildqualität, Favorit, Gruppen und gemerkte Farben** automatisch. Bisher hingen diese an der alten Kennung und gingen verloren.

## [3.8] – 2026-11-25

### Behoben
- **Tapo-Kameras mit neuerer Firmware** lehnten die Steuerungs-Anmeldung von python-kasa ab (Fehler -40211) und fehlten deshalb in der Geräteliste. Sie werden jetzt trotzdem aufgenommen, als reine Live-Bild-Kamera. Das Live-Bild braucht nur RTSP mit dem Kamerakonto. Ob die Kamera erreichbar ist, prüft die App über den Videoport 554.
- Bei abgelehnten Tapo-Geräten erscheint die Warnung „Unclosed client session“ nicht mehr. Die Verbindung wird jetzt sauber geschlossen.

### Neu
- **Menü → „Tapo-Kamera hinzufügen …“:** Kameras lassen sich von Hand anlegen, mit Name, IP-Adresse, Kamerakonto und Bildqualität. So hinzugefügte Kameras bleiben auch nach jeder Gerätesuche erhalten.

## [3.7.1] – 2026-11-23

### Behoben
- **Favoriten:** Jetzt stehen wirklich drei Kacheln nebeneinander. Ursache war libadwaitas Breitenbegrenzer (`Adw.Clamp`): Ab 400 px gab er nur einen Teil der Breite an den Inhalt weiter und ließ den Rest als Rand stehen. Er reicht jetzt die volle Breite bis 640 px weiter, und die Mindestbreite einer Kachel liegt bei 160 statt 176 px.

## [3.7] – 2026-11-23

### Neu
- **Live-Bild für TP-Link-Tapo-Kameras** (z. B. C100/C200/C210/C225), per RTSP direkt im Heimnetz, ganz ohne Cloud.
- Tapo-Kameras werden bei der Gerätesuche erkannt (python-kasa ab 0.8). Der Schalter „Kamera aktiv“ steuert den Privatsphäre-Modus.
- Auf der Kameraseite gibt es einen Bereich **Kamerakonto** für Benutzername und Passwort aus der Tapo-App sowie die **Bildqualität** HD (`stream1`) oder SD (`stream2`).
- Klappt der HD-Stream nicht, schaltet das Videofenster automatisch auf SD um.

### Geändert
- Die Stream-Quellen liegen jetzt in einem eigenen Modul (`camera_sources.py`), das App und Videofenster gemeinsam nutzen.
- Der Installer bringt python-kasa mindestens auf Version 0.8.

## [3.6] – 2026-11-23

### Behoben
- Das Videofenster stürzte ab, nachdem das Bild schon lief. Ursache war GTKs Vulkan-Grafikausgabe (`VK_ERROR_OUT_OF_DEVICE_MEMORY`). Es zeichnet jetzt mit OpenGL.

### Neu
- **Sicherer Modus:** Stürzt das Videofenster ab, startet die App es einmal neu, dann ohne Grafikbeschleunigung und mit eigener Bildübergabe. Erst wenn auch das scheitert, erscheint der Fehlerdialog.

### Sicherheit
- Die Zugangsdaten aus Stream-Links werden im Log ausgeblendet.

## [3.5] – 2026-11-23

### Behoben
- Kein Bild bei Kameras: Die zuvor verwendete GTK-Funktion (`Gtk.MediaFile`) kann nur Dateien abspielen, keine Netzwerk-Streams. Jetzt spielt GStreamer (`playbin`) RTSPS und HLS direkt ab.

### Neu
- Das Bild geht über `gtk4paintablesink` an GTK, wenn das Paket installiert ist. Sonst nutzt die App eine eigene Bildausgabe.
- RTSP läuft über TCP, das ist für Cloud-Kameras hinter dem Router zuverlässiger.
- Neue Taste zum Stummschalten im Videofenster.
- Der Installer nimmt optional `gstreamer1-plugin-gtk4` mit.

## [3.4] – 2026-11-23

### Geändert
- **Das Videofenster läuft als eigener Prozess.** Ein Absturz in GStreamer oder im Grafiktreiber reißt die App nicht mehr mit. Stattdessen erscheint ein Dialog mit Ursache, den letzten Meldungen und der Option „Im externen Player öffnen“.
- Das Videofenster dekodiert in Software und nutzt keine Grafik-Auslagerung (typische Absturzursachen, etwa mit NVIDIA-Treibern).

### Behoben
- Favoriten-Kacheln wurden durch lange Namen und den Hinweistext breiter als nötig. Die bevorzugte Textbreite ist jetzt begrenzt.

## [3.3] – 2026-11-23

### Neu
- **Live-Bild für Smart-Life-/Tuya-Kameras.** Die Kameraseite hat einen Knopf „Live-Bild ansehen“ mit eigenem Videofenster. Den Stream-Link holt die App über das verbundene Konto, so wie Home Assistant.
- Bedienung im Videofenster: neu verbinden, Vollbild (Doppelklick, F11, Esc) und „Im externen Player öffnen“ (Celluloid, mpv, VLC, Totem).
- Kommt über RTSP kein Bild, wechselt die App automatisch auf HLS.
- Kameras haben ein eigenes Symbol in Listen und Kacheln.
- Der Installer bringt die GStreamer-Decoder mit.

## [3.2] – 2026-11-23

### Geändert
- Das Startfenster ist jetzt 620 × 880 px groß (vorher 480 × 760), damit drei Favoriten-Kacheln nebeneinander passen.

## [3.1] – 2026-11-23

### Geändert
- **Gruppen auf der Favoritenseite sehen jetzt aus wie die Geräte:** Jede Gruppe ist eine Kachel mit Symbol, Name, Zustand („3 von 4 an“) und Schalter. Sie leuchtet in der Mischfarbe ihrer eingeschalteten Lampen, und ein Klick öffnet die Gruppe.
- Die Startseite hat jetzt die Überschriften „Gruppen“ und „Geräte“. Gruppen erscheinen auch, wenn es noch keine Geräte-Favoriten gibt.

## [3.0] – 2026-11-22

### Neu – Design „Licht als Material“
- **Gruvbox-Theme**, immer dunkel. Farbe erscheint nur dort, wo ein Gerät wirklich leuchtet, und Grün steht ausschließlich für „an“.
- **Favoriten als Kacheln:** Eingeschaltete Lampen glühen in ihrer echten Lichtfarbe, umso stärker, je heller sie sind. Steckdosen zeigen ihre Leistung.
- **Lampenseite** mit leuchtender Scheibe und Helligkeitsring:
  - Weißlicht mit Farbtemperatur und Schnellwahl (Warm/Neutral/Kalt)
  - 10 vorgefertigte Farben
  - 4 Stimmungen (Abendrot, Tiefsee, Polarlicht, Kerzenschein)
  - eigene Farben über Farbton und Sättigung, bis zu 8 gemerkte Farben je Lampe (ein Rechtsklick entfernt eine)
- **Steckdosen und Leisten** als gezeichnete Schuko-Dosen, mit „Alle ein/aus“ und großen Verbrauchswerten.
- Die Verbindungsdaten stecken eingeklappt unter „Verbindung“.

### Geändert
- In der Geräteliste stehen Zustandstexte statt Verbindungsdaten, z. B. „An, 70 %, warmweiß“ oder „1 von 3 an“. Lampen haben einen leuchtenden Farbpunkt.

## [2.2.1] – 2026-11-22

### Behoben
- Die Symbole der Favoriten waren nicht rund, sondern in die Breite gezogen. Sie sind jetzt feste Kreise.

## [2.2] – 2026-11-22

### Neu
- **Reiter „Favoriten“ als Startseite.** Jeder Favorit zeigt Typ-Symbol, Name, Zustand und Schalter, ein Klick öffnet die Geräteeinstellungen.
- Favoriten legst du über den **Stern** auf der Geräteseite an oder entfernst sie dort.
- **Reiter „Alle Geräte“** mit Rubriken nach Typ (Gruppen, Lichter, Steckdosen & Schalter, weitere Geräte), jeweils mit Symbol.

## [2.1] – 2026-11-21

### Neu
- **Gruppen:** Geräte lassen sich unter einem Namen zusammenfassen und gemeinsam schalten. Bei Leisten geht das auch für einzelne Steckdosen, und Tuya und Tapo lassen sich mischen.
- Eine Gruppenseite mit „Alle an/aus“ und Einzelschaltern, außerdem ein Editor zum Anlegen, Umbenennen und Löschen.

## [2.0] – 2026-11-21

### Neu
- **Mehrere Konten** gleichzeitig: Smart-Life-Konten, Developer-Projekte und Tapo. Jedes Konto kann eine Bezeichnung haben und lässt sich wieder entfernen.
- **TP-Link Tapo und Kasa** über python-kasa: Steckdosen mit Leistung und Tagesverbrauch, Leisten mit den Steckdosennamen aus der App, Lampen mit Farbe und Farbtemperatur. Gesteuert wird nur lokal.
- Ist ein Konto nicht erreichbar, bleiben seine Geräte erhalten.

### Geändert
- Das alte Ein-Konto-Format wird automatisch übernommen.

## [1.3] – 2026-11-20

### Neu
- **Alle Gerätetypen**, nicht nur Lichter: Steckdosen und Leisten (ein Schalter je Kanal, Leistung, Spannung, Verbrauch, Countdown, Verhalten nach Stromausfall), Schalter und Sensoren.
- Für unbekannte Geräte baut sich die Detailseite automatisch aus den Tuya-Gerätedaten auf: Schalter, Auswahlfelder, Regler und Buttons, dazu die Messwerte.

## [1.2] – 2026-11-20

### Neu
- **Anmeldung per QR-Code mit der Smart-Life-App**, ohne Developer-Projekt und ohne IoT-Core-Abo.

## [1.1] – 2026-11-20

### Neu
- `diagnose.py` prüft Anmeldung, Cloud-Geräte und LAN-Scan einzeln.
- Fehler der Tuya-Cloud werden verständlich erklärt, mit Lösungshinweis, z. B. „IoT-Core-Testphase abgelaufen“.

### Behoben
- Wenn tinytuya einen Cloud-Fehler verschluckte, meldete die App irreführend „0 Geräte“. Jetzt zeigt sie den eigentlichen Grund.

## [1.0] – 2026-11-20

### Neu
- Erste Version: GTK4/libadwaita-App zum Steuern von Tuya-LED-Lichtern.
- Anmeldung über ein Tuya-Developer-Projekt. Die Steuerung läuft lokal im LAN mit Cloud-Fallback.
- Ein/Aus, Helligkeit, Farbtemperatur, Farbton, Sättigung, Farb-Presets und „Alle an/aus“.
- Unterstützt neuere (DP 20–24) und ältere (DP 1–5) Tuya-Leuchten.
