# RustyFritz

GTK4/libadwaita-App für Linux, die Informationen aus der FRITZ!Box ausliest – optimiert für
Kabelanschlüsse (DOCSIS). RustyFritz ist die in **Rust** neu geschriebene Fassung von
[FritzInfo](../fritzinfo/): gleiche Reiter, gleiche Daten, gleiche Designs – aber ein einziges
Programm (ca. 5 MB) ohne Python, das schnell startet und Anfragen an die Box parallel abarbeitet.

## Screenshots

| Internet | DOCSIS | WLAN |
|---|---|---|
| ![Internet](screenshots/internet.png) | ![DOCSIS](screenshots/docsis.png) | ![WLAN](screenshots/wlan.png) |
| **LAN** | **Ereignisse** | **Verbrauch** |
| ![LAN](screenshots/lan.png) | ![Ereignisse](screenshots/events.png) | ![Verbrauch](screenshots/usage.png) |
| **System** | **Tools** | **Internet: Adressen und DNS** |
| ![System](screenshots/system.png) | ![Tools](screenshots/tools.png) | ![DNS](screenshots/dns.png) |

**Designs** Hell, Dunkel und Gruvbox:

![Designs](screenshots/designs.png)

Stand: Version 1.1.0 (Demo-Modus, Beispieldaten, Design Gruvbox)

## Reiter

| Icon | Reiter | Inhalt |
|---|---|---|
| 🌐 Globus | **Internet** | Verbindungsstatus, Zugangsart, bereitgestellte Geschwindigkeit, Online-Dauer, öffentliche IPv4/IPv6, Präfix, optional die Adressen „aus Sicht des Internets“, aktuell genutzte DNS-Server (Betreiber wie Quad9, NextDNS oder DNS4EU, verschlüsselt oder Klartext), DNS over TLS mit Auflösungsnamen, Modell/FRITZ!OS, Live-Durchsatz-Diagramm, DOCSIS-Kurzübersicht |
| 〰 Welle | **DOCSIS** | Alle Down-/Upstream-Kanäle (DOCSIS 3.0 und 3.1): Frequenz, Modulation, Pegel, MSE/MER, Latenz, Fehlerzähler, Pegeldiagramme mit farbiger Bewertung nach Richtwerten |
| 🔌 Netzwerkbuchse | **LAN** | Kabelgebundene Geräte mit IP, MAC, LAN-Port, Verbindungsgeschwindigkeit, Internetzugang; Suche, inaktive Geräte einblendbar |
| 📶 WLAN | **WLAN** | Funknetze (SSID, Band, Kanal, Standard) und WLAN-Geräte mit Signalstärke, Band, Datenrate |
| 📋 Liste | **Ereignisse** | Ereignisprotokoll nach Tagen gruppiert, Kategorien-Filter und Suche |
| 📊 Balken | **Verbrauch** | Onlinezähler (Heute, Gestern, Woche, Monat, Vormonat) als Diagramm und Tabelle, Datenvolumen der laufenden Verbindung live |
| 🔲 Chip | **System** | CPU-Temperatur und -Auslastung mit Verlauf, Taktfrequenz, Arbeitsspeicher sowie interner Speicher und USB-Speicher mit Belegung |
| ⌨ Terminal | **Tools** | Netzwerk-Tools: ping, traceroute, DNS-Abfrage mit dig, nslookup, Rückwärtssuche (Reverse-Lookup) und whois, mit Live-Ausgabe |

Die Reiter stehen in einer eigenen Zeile unter der Kopfleiste. Bei schmalem Fenster wandern sie
in eine Leiste am unteren Rand (Mindestbreite des Fensters 640 px). Alle Funktionen,
Hinweise und Richtwerte sind dieselben wie in FritzInfo – Details dort im
[README](../fritzinfo/README.md) (Adressen aus Sicht des Internets, Betreiber der DNS-Server,
Richtwerte DOCSIS).

## Netzwerk-Tools

Der Reiter **Tools** startet die bekannten Kommandozeilenprogramme und zeigt ihre Ausgabe live:

| Werkzeug | Programm | Einstellungen |
|---|---|---|
| Ping | `ping` | Anzahl, IPv4/IPv6 |
| Traceroute | `traceroute`, sonst `tracepath` | maximale Sprünge, IPv4/IPv6 |
| DNS (dig) | `dig` | Eintragstyp (A, AAAA, MX, TXT, NS, CNAME, SOA, CAA, SRV, PTR, ANY), DNS-Server, Kurzausgabe |
| nslookup | `nslookup` | Eintragstyp, DNS-Server |
| Reverse | `nslookup` (sonst `dig -x`) | DNS-Server; Ziel muss eine IP-Adresse sein |
| whois | `whois` | – |

- Über den Listenknopf neben dem Eingabefeld lassen sich Ziele direkt übernehmen: die FRITZ!Box, die
  aktuell genutzten DNS-Server (mit Betreiber), die öffentliche IPv4 der Box und Beispielziele.
- **Stopp** bricht einen laufenden Befehl ab (erst wie Strg+C, nach zwei Sekunden hart).
- Fehlt ein Programm, steht der passende Installationsbefehl in der Ausgabe. `install.sh` bringt
  alle mit (Fedora: `iputils traceroute bind-utils whois`, Debian/Ubuntu:
  `iputils-ping traceroute dnsutils whois`).
- Die Programme laufen ohne Shell; Ziel und DNS-Server werden vorher geprüft.

## Unterschiede zu FritzInfo

- **Ein Programm statt Python-Paket:** keine Laufzeitabhängigkeit außer GTK 4, libadwaita und libsecret.
- **Übernahme der Zugangsdaten:** Beim ersten Start liest RustyFritz die Verbindung aus
  `~/.config/fritzinfo/config.json` und das Passwort aus dem Schlüsselbund-Eintrag von FritzInfo.
  Klappt die Verbindung, speichert RustyFritz beides als eigene Einstellungen
  (`~/.config/rustyfritz/config.json`, Schlüsselbund-Eintrag „RustyFritz – …“). FritzInfo bleibt unverändert.
- **Diagnose im Terminal:** `rustyfritz --check` ruft alle Bereiche ab und gibt sie samt Rohdaten
  als JSON aus – praktisch, wenn ein FRITZ!OS-Update etwas umgestellt hat.
- **Icons im Programm:** Die Reiter-Icons stecken in der Programmdatei, RustyFritz läuft daher auch
  direkt aus dem Build-Ordner.
- Eigene App-ID (`io.github.rustyfritz.RustyFritz`), beide Apps lassen sich parallel installieren.

## Designs

Über Menü › **Design** wählst du **Hell**, **Dunkel** oder **Gruvbox** (Standard) – dieselben
Paletten wie in FritzInfo und der LED-Steuerung, auch in den Diagrammen. Die App-Stile werden mit
höherer Priorität als ein eigenes `~/.config/gtk-4.0/gtk.css` geladen.

## Installation

```bash
cd ~/Projects/claude/rustyfritz
./install.sh             # baut und installiert für deinen Benutzer (~/.local), Abhängigkeiten per dnf/apt/pacman/zypper
./install.sh --system    # systemweit nach /usr/local
./install.sh --uninstall # entfernen (bei Bedarf mit --system)
```

Zum Bauen nötig (macht `install.sh` automatisch):

- **Fedora:** `sudo dnf install cargo rust gcc gtk4-devel libadwaita-devel libsecret-devel iputils traceroute bind-utils whois`
- **Debian/Ubuntu:** `sudo apt install cargo rustc build-essential pkg-config libgtk-4-dev libadwaita-1-dev libsecret-1-dev librsvg2-common iputils-ping traceroute dnsutils whois`

Benötigt **Rust ≥ 1.92** und libadwaita ≥ 1.5. Ist das Rust der Distribution älter, hilft
[rustup](https://rustup.rs). Der erste Build dauert einige Minuten.

Starten: `rustyfritz` oder über das App-Menü. Ohne Box ausprobieren: `rustyfritz --demo`.
Direkt aus dem Quellordner: `cargo run --release -- --demo`.

## Einrichtung der FRITZ!Box

Wie bei FritzInfo:

1. **Benutzer** mit dem Recht **„FRITZ!Box Einstellungen“** (System › FRITZ!Box-Benutzer).
2. **TR-064:** Heimnetz › Netzwerk › Netzwerkeinstellungen › **„Zugriff für Anwendungen zulassen“**.
3. Für den Live-Durchsatz **„Statusinformationen über UPnP übertragen“** (sonst rechnet die App selbst).
4. Onlinezähler: Internet › Online-Monitor › Onlinezähler aktiv.
5. Speicheranzeige: Heimnetz › Speicher (NAS) aktiv und Recht **„Zugang zu NAS-Inhalten“**.

In der App: Menü › **Verbindung einrichten …** → Adresse (`fritz.box` oder `192.168.178.1`),
Benutzer, Passwort. Das Passwort landet im GNOME-Schlüsselbund (libsecret).

## Technik

| Daten | Quelle |
|---|---|
| Verbindung, IP-Adressen, Box-Infos | TR-064 (`DeviceInfo`, `WANCommonInterfaceConfig`, `WANIPConnection`) mit Digest-Anmeldung |
| Genutzte DNS-Server, DNS over TLS | `query.lua` (`dnsserver:…`, `dnscfg:…`, `ipv6:…`), Kennzeichnung zusätzlich aus `data.lua` netMoni/dnsSrv |
| Live-Durchsatz | IGD-UPnP `GetAddonInfos`, Fallback TR-064-Byte-Zähler |
| LAN/WLAN-Geräte | TR-064 `Hosts` (Hostliste) + `WLANConfiguration:1–4` |
| DOCSIS | Weboberfläche `data.lua?page=docInfo` (Login über `login_sid.lua?version=2`, PBKDF2) |
| Ereignisse | TR-064 `X_AVM-DE_GetDeviceLogPath`, Fallback `data.lua?page=log` und `GetDeviceLog` |
| System, Speicher | `query.lua` (`cpu:status/…`), FRITZ!NAS `/nas/api/data.lua`, Fallback `ctlusb` |
| Onlinezähler | `query.lua` (`inetstat:status/…`), Fallback `data.lua?page=netCnt` und `/api/v0` |
| Adressen aus Sicht des Internets | ipify.org (nur wenn eingeschaltet) |

Verwendete Crates: `gtk4`, `libadwaita`, `libsecret` (gtk-rs), `ureq` (HTTP, TLS mit rustls/ring nur
für ipify.org), `roxmltree`, `serde_json`, `pbkdf2`/`sha2`/`md-5`, `chrono`, `regex`, `dns-lookup`.

Die Weboberflächen-Seiten sind keine offizielle API und ändern sich gelegentlich mit FRITZ!OS-Updates;
die Parser sind deshalb tolerant gebaut. Fehlt etwas: Menü › **Rohdaten anzeigen (Diagnose)** oder
`rustyfritz --check`. Fehler zusätzlich im Terminal: `RUSTYFRITZ_DEBUG=1 rustyfritz`.

### Entwicklung

- `cargo test` – Tests der Parser, Formatierung, Netz-Helfer, Anmeldung und DNS-Betreiber.
- Simulierte Box: `python3 ../fritzinfo/tools/mockbox.py`, dann in der App `127.0.0.1:8080`,
  Benutzer `andy`, Passwort `geheim` (oder `RUSTYFRITZ_PASSWORD=geheim rustyfritz --check`).
- `tools/screenshots.sh` – Screenshots aller Reiter im Demo-Modus und `designs.png`
  (intern: `rustyfritz --screenshots ORDNER [BREITE] [DESIGN] [REITER,…]`).
- Test mit fremdem GTK-Theme: `RUSTYFRITZ_TEST_CSS=../tests/andy-gtk.css rustyfritz --demo`.

## Projektstruktur

```
rustyfritz/
├── README.md, CHANGELOG.md, LICENSE
├── Cargo.toml, Cargo.lock   Abhängigkeiten
├── install.sh               Bauen und Installieren (Fedora, Debian/Ubuntu, Arch, openSUSE)
├── data/                    Eintrag im Anwendungsmenü, Icons (werden ins Programm eingebettet)
├── screenshots/             Bilder für diese README
├── tools/screenshots.sh     Screenshots erzeugen
└── src/
    ├── main.rs, app.rs      Start, Kommandozeile, Designs, Über-Dialog
    ├── backend.rs           gemeinsame Schnittstelle für echte Box und Demo-Modus
    ├── fritzbox.rs, http.rs TR-064- und Weboberflächen-Client (Digest, PBKDF2-Login)
    ├── parse.rs, model.rs   tolerante Parser, Datenmodell
    ├── demo.rs              Beispieldaten für --demo
    ├── window.rs, dialogs.rs  Hauptfenster, Verbindung einrichten, Rohdaten
    ├── widgets.rs, charts.rs  Seitengerüst, Kacheln, Tabellen, Diagramme
    ├── config.rs, theme.rs  Einstellungen/Schlüsselbund, Designs
    ├── nettools.rs          Netzwerk-Tools: Befehle, Eingabeprüfung, Demo-Ausgaben
    ├── external.rs, dnsproviders.rs, net.rs, util.rs
    └── pages/               ein Modul je Reiter
```

## Lizenz

GNU General Public License 3.0 – siehe [LICENSE](LICENSE). Realisiert von Andreas Rohr mit Claude AI.

FRITZ!Box ist eine Marke der FRITZ! GmbH. RustyFritz ist ein unabhängiges Projekt.
