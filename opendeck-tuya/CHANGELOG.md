# Changelog – Tuya Schalter (OpenDeck-Plugin)

Alle Änderungen am Stream-Deck-Plugin, die neueste Version oben.
Das Format folgt [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.5.2] – 2026-12-15

### Geändert
- Lizenz: GNU GPL 3.0 wie bei der LED-Steuerung – Lizenzdatei `LICENSE` hinzugefügt, README mit Abschnitt „Lizenz“. Keine Änderung am Plugin.

## [1.5.1] – 2026-12-03

### Geändert
- **README:** neuer Abschnitt „Projektstruktur“ mit allen Plugin-Dateien und wie das Plugin die LED-Steuerung nutzt; Liste der Konten und Rubriken auf den aktuellen Stand gebracht (WiZ, Ledvance, Xiaomi, Govee, Nanoleaf, Ventilatoren). Keine Änderung am Plugin.

## [1.5.0] – 2026-12-01

### Neu
- **Govee und Nanoleaf auf Tasten:** In der LED-Steuerung (ab 3.15.0) eingerichtete Govee-Lampen und Nanoleaf-Panels erscheinen unter „Lichter“ mit dem Zusatz „(Govee)“ bzw. „(Nanoleaf)“ und lassen sich per Taste schalten. Laufen App und Plugin gleichzeitig, teilen sie sich den für Govee nötigen UDP-Port 4002 (jeder belegt ihn nur kurz).

## [1.4.2] – 2026-11-29

### Neu
- **Ubuntu/Debian:** `install.sh` installiert websocket-client je nach System per dnf (`python3-websocket-client`) oder apt (`python3-websocket`).

### Geändert
- Das Plugin startet mit demselben Python wie die LED-Steuerung (aus `~/.local/share/tuya-led/python`, angelegt von deren `install.sh` ab 3.14.0), sonst wie bisher mit `python3`.

## [1.4.1] – 2026-11-28

### Behoben
- **Ventilatoren fehlten in der Geräteauswahl:** Die Auswahl im Property Inspector kannte nur die Rubriken Gruppen, Lichter, Steckdosen und Weitere Geräte. Die mit der LED-Steuerung 3.13.0 neue Rubrik „Ventilatoren“ wurde deshalb nicht angezeigt, obwohl das Plugin die Geräte lieferte. Jetzt gibt es die Rubrik „Ventilatoren“, und Geräte aus künftigen, hier noch unbekannten Rubriken erscheinen unter „Weitere Geräte“, statt zu verschwinden.

## [1.4.0] – 2026-11-28

### Neu
- **Xiaomi-Ventilatoren auf Tasten:** In der LED-Steuerung (ab 3.13.0) eingerichtete Xiaomi-Ventilatoren erscheinen in der Geräteauswahl mit dem Zusatz „(Xiaomi)“ und lassen sich per Taste ein- und ausschalten.

## [1.3.0] – 2026-11-27

### Neu
- **WiZ- und Ledvance-Geräte auf Tasten:** Was in der LED-Steuerung (ab 3.12.0) unter „Philips WiZ“ oder „Ledvance“ eingerichtet ist, erscheint auch in der Geräteauswahl, mit dem Zusatz „(WiZ)“ bzw. „(Ledvance)“. Das Plugin nutzt dafür die Gerätefabrik der App.

### Voraussetzung
- LED-Steuerung ab Version 3.12.0; für WiZ zusätzlich das Python-Paket `pywizlight`.

## [1.2.0] – 2026-11-21

### Neu
- **Gruppen der LED-Steuerung auf einer Taste:** Eine Gruppentaste schaltet alle Geräte der Gruppe gemeinsam. Sie leuchtet grün, sobald mindestens eines an ist.
- In der Auswahl heißt es jetzt „Gerät / Gruppe“, die Gruppen stehen ganz oben.

### Behoben
- Ein Fehler beim Abfragen mehrerer Geräte einer Gruppe: Lampen-Objekte ließen sich nicht in Python-Mengen ablegen. Doppelte werden jetzt über die Geräte-ID entfernt.

### Voraussetzung
- LED-Steuerung ab Version 2.1

## [1.1.0] – 2026-11-21

### Neu
- **Mehrere Konten und TP-Link Tapo:** Das Plugin nutzt alle Konten der LED-Steuerung.
- Bei Leisten lassen sich einzelne Steckdosen wählen. Bei Tapo stehen die Steckdosennamen aus der Tapo-App in der Auswahl.

### Voraussetzung
- LED-Steuerung ab Version 2.0

## [1.0.0] – 2026-11-21

### Neu
- Erste Version: Tuya-Geräte per Stream-Deck-Taste ein- und ausschalten (OpenDeck unter Linux).
- Aktionen: Umschalten, nur einschalten oder nur ausschalten. Der Gerätename kann als Titel auf der Taste stehen.
- Die Taste zeigt den echten Zustand (grün = an) und wird alle 15 Sekunden aktualisiert. Ein Warndreieck heißt, dass das Gerät nicht erreichbar war.
- Nutzt Geräte, Local Keys und Anmeldung der LED-Steuerung. Geschaltet wird lokal im Heimnetz, mit Cloud-Fallback.
