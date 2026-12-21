# FritzInfo

GTK4/libadwaita-App für Linux, die Informationen aus der FRITZ!Box ausliest – optimiert für
Kabelanschlüsse (DOCSIS). Reine Python-Standardbibliothek plus PyGObject, keine pip-Pakete.

## Screenshots

| Internet | DOCSIS | WLAN |
|---|---|---|
| ![Internet](screenshots/internet.png) | ![DOCSIS](screenshots/docsis.png) | ![WLAN](screenshots/wlan.png) |
| **LAN** | **Ereignisse** | **Verbrauch** |
| ![LAN](screenshots/lan.png) | ![Ereignisse](screenshots/ereignisse.png) | ![Verbrauch](screenshots/verbrauch.png) |
| **System** | **Tools** | **Internet: Adressen und DNS** |
| ![System](screenshots/system.png) | ![Tools](screenshots/tools.png) | ![DNS](screenshots/dns.png) |

**Designs** Hell, Dunkel und Gruvbox:

![Designs](screenshots/designs.png)

Stand: Version 1.6.0 (Demo-Modus, Beispieldaten, Design Gruvbox)

## Reiter

| Icon | Reiter | Inhalt |
|---|---|---|
| 🌐 Globus | **Internet** | Verbindungsstatus, Zugangsart, bereitgestellte Geschwindigkeit, Online-Dauer, öffentliche IPv4/IPv6, Präfix, optional die Adressen „aus Sicht des Internets“, aktuell genutzte DNS-Server (IPv4/IPv6, Betreiber wie Quad9, NextDNS oder DNS4EU, verschlüsselt oder Klartext), DNS over TLS mit Auflösungsnamen, Modell/FRITZ!OS, Live-Durchsatz-Diagramm, DOCSIS-Kurzübersicht |
| 〰 Welle | **DOCSIS** | Alle Down-/Upstream-Kanäle (DOCSIS 3.0 und 3.1): Frequenz, Modulation, Pegel, MSE/MER, Latenz, korrigierbare/nicht korrigierbare Fehler, Pegeldiagramme mit farbiger Bewertung nach Richtwerten |
| 🔌 Netzwerkbuchse | **LAN** | Kabelgebundene Geräte mit IP, MAC, LAN-Port, Verbindungsgeschwindigkeit, Internetzugang; Suche, inaktive Geräte einblendbar |
| 📶 WLAN | **WLAN** | Funknetze (SSID, Band, Kanal, Standard) und WLAN-Geräte mit Signalstärke, Band, Datenrate |
| 📋 Liste | **Ereignisse** | Ereignisprotokoll nach Tagen gruppiert, Kategorien-Filter (Internet, WLAN, System, Telefonie, USB …) und Suche |
| 📊 Balken | **Verbrauch** | Onlinezähler (Heute, Gestern, Woche, Monat, Vormonat) als Diagramm und Tabelle, Datenvolumen der laufenden Verbindung live |

| 🔲 Chip | **System** | CPU-Temperatur und -Auslastung mit Verlauf, Taktfrequenz, Arbeitsspeicher (belegt, Cache, frei) sowie interner Speicher und USB-Speicher mit Belegung |
| ⌨ Terminal | **Tools** | Netzwerk-Tools: ping, traceroute, DNS-Abfrage mit dig, nslookup, Rückwärtssuche (Reverse-Lookup) und whois, mit Live-Ausgabe |

Die Reiter stehen in einer eigenen Zeile unter der Kopfleiste. Bei schmalem Fenster wandern sie
in eine Leiste am unteren Rand (Mindestbreite des Fensters 640 px).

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
- **Stopp** bricht einen laufenden Befehl ab; `ping` zeigt dabei noch seine Statistik.
- Die Programme laufen ohne Shell, Ziele und DNS-Server werden vorher geprüft. Eingaben wie `-f`
  oder `x; rm …` werden abgelehnt.
- Fehlt ein Programm, nennt die App den passenden Installationsbefehl für die Distribution.
  `install.sh` installiert die Programme mit (Fedora: `iputils traceroute bind-utils whois`).
- Im Demo-Modus zeigen die Tools Beispielausgaben mit Dokumentationsadressen.

## Adressen aus Sicht des Internets

Bei DS-Lite (z. B. Vodafone-Kabel) hat die FRITZ!Box keine eigene öffentliche IPv4-Adresse, und bei
IPv6 hat jedes Gerät eine eigene Adresse. Webseiten zeigen deshalb andere Adressen als die Box.
Die Gruppe **„Aus Sicht des Internets“** im Reiter Internet zeigt, mit welcher IPv4- und
IPv6-Adresse dieser Rechner tatsächlich ankommt, und erklärt den Zusammenhang mit den Adressen
der Box. Dafür fragt die App **ipify.org** (`api.ipify.org` und `api6.ipify.org`); der Dienst
erfährt dabei deine Adressen. Deshalb ist der Abruf aus und wird erst über den Schalter in der
Gruppe oder im Menü eingeschaltet.

## Betreiber der DNS-Server

Zu jedem DNS-Server zeigt die App den Betreiber und – wo bekannt – die Filtervariante, z. B.
„DNS4EU (Schutz + Werbeblocker)“ oder „AdGuard DNS (Werbe- und Trackerblocker)“. Grundlage ist eine
eingebaute Liste mit den beim Anbieter veröffentlichten Adressen von Quad9, DNS4EU, AdGuard DNS,
NextDNS, DNS.SB, IPv64.net, Cloudflare und Google (`fritzinfo/dnsproviders.py`, Quellen im Dateikopf).
Unbekannte Adressen deutet die App über Reverse-DNS; diese Abfrage geht an den normalen
DNS-Server des Rechners. Auch die Auflösungsnamen der DoT-Server bekommen den Anbieter dazu.

## Designs

Über Menü › **Design** wählst du **Hell**, **Dunkel** oder **Gruvbox** (Standard) – dieselben
Paletten wie in der LED-Steuerung. Auch die Diagramme übernehmen die Farben. Die Wahl wird in
`~/.config/fritzinfo/config.json` gespeichert. Im Gruvbox-Design ist die Warnfarbe Orange,
damit sie sich vom Gruvbox-Grün klar abhebt.

## Installation

```bash
./install.sh             # für deinen Benutzer (~/.local), installiert Abhängigkeiten per dnf/apt/pacman
./install.sh --system    # systemweit nach /usr/local
./install.sh --uninstall # entfernen (bei Bedarf mit --system)
```

Abhängigkeiten (macht `install.sh` automatisch):

- **Fedora:** `sudo dnf install python3-gobject gtk4 libadwaita libsecret iputils traceroute bind-utils whois`
- **Debian/Ubuntu:** `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-secret-1 librsvg2-common iputils-ping traceroute dnsutils whois`

Die Netzwerkprogramme (`ping`, `traceroute`, `dig`, `nslookup`, `whois`) braucht nur der Reiter Tools.

Benötigt libadwaita ≥ 1.5 (Fedora 40+, Ubuntu 24.04+, Debian 13).

Starten: `fritzinfo` oder über das App-Menü. Ohne Box ausprobieren: `fritzinfo --demo`.
Direkt aus dem Quellordner: `python3 -m fritzinfo`.

## Einrichtung der FRITZ!Box

1. **Benutzer:** System › FRITZ!Box-Benutzer – am besten einen eigenen Benutzer (z. B. `fritzinfo`)
   mit dem Recht **„FRITZ!Box Einstellungen“** anlegen. Ohne dieses Recht gibt es keine
   DOCSIS-Werte und keinen Onlinezähler.
2. **TR-064:** Heimnetz › Netzwerk › Netzwerkeinstellungen › **„Zugriff für Anwendungen zulassen“** aktivieren.
3. Für den Live-Durchsatz zusätzlich **„Statusinformationen über UPnP übertragen“** aktivieren
   (sonst rechnet die App den Durchsatz aus den Zählern selbst aus).
4. Onlinezähler: Internet › Online-Monitor › Onlinezähler muss aktiv sein.
5. Für die Speicheranzeige im Reiter „System“: Heimnetz › Speicher (NAS) aktiv und beim Benutzer das Recht
   **„Zugang zu NAS-Inhalten“**.

In der App: Menü › **Verbindung einrichten …** → Adresse (`fritz.box` oder `192.168.178.1`),
Benutzer, Passwort. Das Passwort landet im GNOME-Schlüsselbund (libsecret), die übrigen
Einstellungen in `~/.config/fritzinfo/config.json`.

## Technik

| Daten | Quelle |
|---|---|
| Verbindung, IP-Adressen, Box-Infos | TR-064 (`DeviceInfo`, `WANCommonInterfaceConfig`, `WANIPConnection`) |
| Adressen aus Sicht des Internets | ipify.org (nur wenn eingeschaltet) |
| Genutzte DNS-Server, DNS over TLS | `query.lua` (`dnsserver:status/dnsserver/list(…)`, `dnscfg:settings/dns_over_tls_…`, `ipv6:settings/…_dns`), Fallback TR-064 `X_AVM_DE_GetDNSServer` |
| Live-Durchsatz | IGD-UPnP `GetAddonInfos`, Fallback TR-064-Byte-Zähler |
| LAN/WLAN-Geräte | TR-064 `Hosts` (Hostliste) + `WLANConfiguration:1–4` (Signal, Datenrate) |
| DOCSIS | Weboberfläche `data.lua?page=docInfo` (Login über `login_sid.lua?version=2`, PBKDF2) |
| Ereignisse | TR-064 `X_AVM-DE_GetDeviceLogPath`, Fallback `data.lua?page=log` und TR-064 `GetDeviceLog` |
| System (Temperatur, CPU, RAM) | `query.lua` (`cpu:status/StatTemperature`, `StatCPU`, `StatRAM…`) |
| Speicher (NAS) | FRITZ!NAS `/nas/api/data.lua` (`c=files&a=browse`, `diskInfo`), Fallback `query.lua` (`ctlusb`) |
| Onlinezähler | `query.lua` (`inetstat:status/…`), Fallback `data.lua?page=netCnt` und `/api/v0` (FRITZ!OS 8.25+) |

Die Weboberflächen-Seiten sind keine offizielle API und ändern sich gelegentlich mit FRITZ!OS-Updates.
Die Parser sind deshalb tolerant gebaut. Falls etwas fehlt: Menü › **Rohdaten anzeigen (Diagnose)**
zeigt, was die Box tatsächlich liefert – das hilft beim Anpassen.

Fehlersuche mit Tracebacks im Terminal: `FRITZINFO_DEBUG=1 fritzinfo`

### Entwicklung

- `tools/mockbox.py` – simulierte FRITZ!Box (TR-064 mit Digest-Auth auf Port 49000, Weboberfläche auf 8080)
  zum Testen ohne echte Box: `python3 tools/mockbox.py`, dann in der App `127.0.0.1:8080`,
  Benutzer `andy`, Passwort `geheim`.
- `tools/screenshot.py` – Screenshots aller Reiter im Demo-Modus.
- `tools/make_icons.py` – erzeugt die Reiter-Icons.

## Projektstruktur

```
fritzinfo/
├── README.md, CHANGELOG.md, LICENSE
├── install.sh            Installation (Fedora, Debian/Ubuntu, Arch, openSUSE)
├── fritzinfo-launcher    Startskript
├── data/                 Eintrag im Anwendungsmenü
├── screenshots/          Bilder für diese README
├── tools/                Simulierte Box, Screenshots, Icon-Generator
└── fritzinfo/            Programm
    ├── fritzbox.py       TR-064- und Weboberflächen-Client, Parser
    ├── demo.py           Beispieldaten für --demo
    ├── window.py, app.py Hauptfenster, Anwendungsstart
    ├── dialogs.py        Verbindung einrichten, Rohdaten
    ├── config.py         Einstellungen und Schlüsselbund
    ├── widgets.py, util.py  Diagramme, Tabellen, Formatierung, Richtwerte
    ├── theme.py          Designs Hell, Dunkel, Gruvbox
    ├── external.py       Adressen aus Sicht des Internets (ipify.org)
    ├── dnsproviders.py   Betreiber bekannter DNS-Resolver
    ├── nettools.py       Netzwerk-Tools: Befehle, Eingabeprüfung, Demo-Ausgaben
    ├── pages/            ein Modul je Reiter
    └── icons/            Reiter-Icons und App-Icon
```

### Richtwerte DOCSIS

Die Farben (grün/gelb/rot) orientieren sich an üblichen Richtwerten der Kabelnetzbetreiber:
Downstream-Pegel −7 … +15 dBmV, Upstream-Pegel 35 … 51 dBmV, MSE ≤ −33 dB, MER ≥ 35 dB.
Sie ersetzen keine Messung durch den Netzbetreiber.

FRITZ!Box ist eine Marke der FRITZ! GmbH. FritzInfo ist ein unabhängiges Projekt. Lizenz: GNU GPL 3.0, siehe [LICENSE](LICENSE).
