# Changelog – FritzInfo

Alle Änderungen an FritzInfo. Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.6.1] – 2026-12-21

### Geändert
- Demo-Modus: Die Beispieladresse bei „Aus Sicht des Internets“ (IPv6) ist jetzt vollständig erfunden. An der App selbst ändert sich nichts.
- Screenshot `dns.png` mit der neuen Beispieladresse neu aufgenommen; `tools/screenshot.py` kann dieses Bild jetzt selbst erzeugen (Aufnahme „dns“).

## [1.6.0] – 2026-12-21

### Neu
- Neuer Reiter **Tools** (Terminal-Icon) mit Netzwerk-Tools: **Ping**, **Traceroute**, **DNS-Abfrage mit dig**, **nslookup**, **Rückwärtssuche** (Reverse-Lookup) und **whois**. Die Ausgabe erscheint live, lässt sich kopieren und leeren. Laufende Befehle kann man mit „Stopp“ abbrechen; `ping` zeigt dabei noch seine Statistik.
- Tools: Einstellungen je Werkzeug, z. B. Anzahl und IPv4/IPv6 bei Ping, maximale Sprünge bei Traceroute sowie Eintragstyp und eigener DNS-Server bei dig und nslookup.
- Tools: Zielvorschläge per Listenknopf, darunter die FRITZ!Box, die aktuell genutzten DNS-Server mit Betreiber und die öffentliche IPv4 der Box.
- Tools: Fehlt ein Programm, nennt die App den passenden Installationsbefehl für die Distribution. Ist `traceroute` nicht installiert, nutzt sie `tracepath`.
- Im Demo-Modus zeigen die Tools Beispielausgaben.

### Geändert
- Die Reiter stehen jetzt in einer eigenen Zeile unter der Kopfleiste, damit alle acht Titel voll lesbar bleiben. In der Kopfleiste steht dafür der Name der verbundenen FRITZ!Box. Die Mindestbreite des Fensters liegt bei 640 px, und unter 900 px wandern die Reiter nach unten.
- `install.sh` installiert zusätzlich ping, traceroute, dig/nslookup und whois (Fedora: `iputils traceroute bind-utils whois`, Debian/Ubuntu: `iputils-ping traceroute dnsutils whois`).
- Alle Screenshots neu aufgenommen, neues Bild `tools.png`.

### Sicherheit
- Die Tools starten Programme ohne Shell mit fester Argumentliste. Ziele und DNS-Server werden vorher geprüft, sodass Eingaben weder als Option (`-…`) noch als weiterer Befehl wirken können.

## [1.5.3] – 2026-12-18

### Behoben
- Reiter DOCSIS: Die Überschriften der Kanaltabellen lauteten „… – 32 Kanale“, jetzt korrekt „… – 32 Kanäle“ (bei einem Kanal weiterhin „1 Kanal“). Ursache: Die Mehrzahl wurde durch Anhängen von „e“ gebildet.

### Geändert
- Screenshot `docsis.png` neu aufgenommen.

## [1.5.2] – 2026-12-15

### Geändert
- Über-Dialog überarbeitet: Entwickler „Andreas Rohr“, Lizenz GPL 3.0, kein Copyright-Vermerk mehr, Knopf „Quellcode auf GitHub“ unter Details, ausführlicher Beschreibungstext unter Details und der Hinweis, dass die App mit Claude AI realisiert wurde (Details und Credits).
- Lizenz von MIT auf **GNU GPL 3.0** umgestellt (auch `LICENSE`).
- README nennt jetzt ebenfalls GPL 3.0 statt MIT.

## [1.5.1] – 2026-12-12

### Neu
- Internet › DNS-Server: **IPv64.net** wird als Betreiber erkannt, mit Server und Standort (z. B. „IPv64.net (srv02, Nürnberg)“). Aufgenommen sind die vier auf ipv64.net/dns-server veröffentlichten Server srv01–srv04.dns64.de mit IPv4 und IPv6, und zwar als einzelne Adressen, weil die Netze zu Hetzner gehören. Auch Reverse-DNS-Namen unter dns64.de werden IPv64.net zugeordnet.

## [1.5.0] – 2026-12-12

### Neu
- Internet › DNS-Server: Zu jedem Server steht jetzt der Betreiber, wo bekannt mit Filtervariante, z. B. „DNS4EU (Schutz + Werbeblocker)“, „AdGuard DNS (Werbe- und Trackerblocker)“ oder „Quad9 (Schutz vor Schadseiten)“. Die eingebaute Liste umfasst Quad9, DNS4EU, AdGuard DNS, NextDNS (ganzes Anycast-Netz, auch Profil-Adressen), DNS.SB, Cloudflare und Google, belegt mit den Angaben der Anbieter.
- Unbekannte Adressen werden über Reverse-DNS gedeutet und als „laut Reverse-DNS“ gekennzeichnet. Bleibt der Betreiber offen, steht „Betreiber unbekannt“ da. Die Ergebnisse bleiben für die Sitzung gespeichert.
- Internet › DNS over TLS: Hinter den Auflösungsnamen steht der Anbieter, z. B. „noads.joindns4.eu (DNS4EU)“.

### Geändert
- Screenshot `dns.png` neu aufgenommen.

## [1.4.0] – 2026-12-12

### Neu
- Internet: Gruppe **„Aus Sicht des Internets“** mit der IPv4- und IPv6-Adresse, mit der dieser Rechner bei Webseiten ankommt. Ein Hinweis erklärt jeweils den Zusammenhang mit der Box: bei DS-Lite die gemeinsam genutzte IPv4-Adresse des Anbieters, die die Box nicht kennt, und bei IPv6 die Adresse dieses Rechners aus dem Heimnetz-Präfix. Weicht eine Adresse unerwartet ab, deutet der Hinweis auf ein mögliches VPN. Abfrage über ipify.org (`api.ipify.org` für IPv4, `api6.ipify.org` für IPv6), mit Knopf zum erneuten Abfragen.

### Sicherheit
- Die Abfrage bei ipify.org ist standardmäßig aus, weil der Dienst dabei deine Adressen erfährt. Ein- und ausschalten lässt sie sich direkt in der Gruppe oder über Menü › „Adressen aus Sicht des Internets“. Die Wahl wird gespeichert.

### Geändert
- Screenshot `dns.png` zeigt jetzt auch die neue Gruppe.

## [1.3.4] – 2026-12-12

### Behoben
- Die Meldung „Verbunden mit FRITZ!Box …“ blieb stehen, bis man sie wegklickte. Sie verschwindet jetzt nach 5 Sekunden. Ursache: libadwaita hält den Countdown einer Meldung an, solange das Fenster nicht aktiv ist. Die App blendet sie deshalb selbst aus.

### Geändert
- Screenshots ohne die Verbindungsmeldung neu aufgenommen.

## [1.3.3] – 2026-12-12

### Behoben
- Internet › DNS-Server: Eine eingetragene Adresse, die zugleich als DoT-Server dient (z. B. `2a13:1001::86:54:11:13`), stand als „Klartext“ da, die FRITZ!Box zeigt sie aber als „verschlüsselt mit DoT“. Ursachen: Die App übertrug den Schalter eines Einstellungsblocks (mehrere Server plus „Rückgriff: aus“) auf jeden Server darin. Jetzt zählen nur noch Einträge mit genau einer Adresse. Außerdem führt die Box solche Adressen doppelt in ihrer Serverliste, einmal als DNS- und einmal als DoT-Server. Bei aktivem DoT gelten sie jetzt wie in der Box-Oberfläche als verschlüsselt.

## [1.3.2] – 2026-12-12

### Behoben
- Internet › DNS-Server: Alle Server erschienen als unverschlüsselt, obwohl die FRITZ!Box sie als „verschlüsselt mit DoT“ anzeigt. Ursache: FRITZ!OS 8.25 lässt das Feld `dot` in `query.lua` leer, die App wertete das als „Klartext“. Fehlt die Angabe, behauptet die App jetzt nichts mehr („Verschlüsselung von der Box nicht gemeldet“) und sucht die DoT-Kennzeichnung zusätzlich auf Seiten der Weboberfläche (`data.lua` netMoni/dnsSrv). Was dort gefunden wurde, steht in den Rohdaten unter „DNS-Quellen“.
- Internet › DNS-Server: Doppelte Einträge (dieselbe Adresse als DNS- und als DoT-Server) werden zusammengefasst.

### Neu
- Internet › DNS-Server: Der Server, den die Box aktuell für Standardanfragen nutzt (`state` = „best“), steht oben und ist mit „Standard“ markiert.

## [1.3.1] – 2026-12-12

### Behoben
- WLAN: Alle Geräte erschienen im Funknetz „Gastzugang“. Ursache: Die Geräteliste der Box (`X_AVM-DE_GetWLANDeviceListPath`) enthält bei neueren FRITZ!OS-Versionen alle WLAN-Geräte, egal für welches Funknetz man sie abruft, und das zuletzt abgefragte Gastnetz überschrieb die Zuordnung. Die App fragt die Geräte jetzt pro Funknetz einzeln ab (`GetTotalAssociations`/`GetGenericAssociatedDeviceInfo`, wie fritzconnection). Die Geräteliste liefert nur noch Zusatzwerte wie die Kanalbandbreite.
- WLAN: Statt „unknown“ steht beim Frequenzband jetzt das tatsächliche Band. Der Gastzugang meldet sein Band als „unknown“; die App leitet es dann aus dem Funkkanal ab.
- WLAN: Die Geräteanzahl je Funknetz unter „Funknetze“ stimmt jetzt.

## [1.3.0] – 2026-12-12

### Neu
- Internet: Gruppe **DNS-Server** mit den Servern, die die FRITZ!Box aktuell nutzt, getrennt nach IPv4 und IPv6. Jeder Server ist als verschlüsselt (DoT, geschlossenes Schloss) oder Klartext gekennzeichnet, mit Status und gegebenenfalls der Domain, für die er gilt. Quelle: `query.lua` (`dnsserver:status/dnsserver/list`).
- Internet: Gruppe **DNS over TLS (DoT)** mit Status der verschlüsselten Namensauflösung, den Auflösungsnamen der DoT-Server, erzwungener Zertifikatsprüfung, Rückgriff auf unverschlüsseltes DNS (orange markiert, wenn erlaubt) und den eingestellten DNS-Servern. Quelle: `query.lua` (`dnscfg`, `ipv6`).

### Geändert
- Internet: Die DNS-Server stehen nicht mehr unter „Adressen“. Liefert die Box die genutzten Server nicht, zeigt die Gruppe „DNS-Server“ wie bisher die vom Anbieter zugewiesenen Server (TR-064).
- Neuer Screenshot `dns.png`, übrige Screenshots neu aufgenommen.

## [1.2.1] – 2026-12-12

### Behoben
- Internet: Bei Anschlüssen ohne eigene IPv4-Adresse (DS-Lite, z. B. Vodafone-Kabel) stand die IPv6-Adresse als „Öffentliche IPv4-Adresse“ da, auch in der Statuszeile oben. Ursache: TR-064 liefert dort in `NewExternalIPAddress` die IPv6-Adresse. Die App prüft Adressen jetzt nach ihrem tatsächlichen Typ und zeigt „Keine eigene“ mit dem Hinweis auf DS-Lite. Die Statuszeile nennt dann die IPv6-Adresse.
- Internet: DNS-Server werden ebenfalls nach IPv4 und IPv6 einsortiert, egal in welchem Feld die Box sie liefert.

### Neu
- Internet: Liegt die IPv4-Adresse im Bereich des Anbieters (Carrier-NAT, 100.64.0.0/10) oder in einem privaten Netz, steht das als Hinweis dabei.

## [1.2.0] – 2026-12-11

### Neu
- Designs **Hell**, **Dunkel** und **Gruvbox** (Standard) über Menü › Design – mit denselben Paletten wie in der LED-Steuerung. Der Wechsel wirkt sofort, auch in allen Diagrammen, und wird gespeichert.

### Geändert
- Diagramme und Ampelfarben (DOCSIS-Pegel, Durchsatz, Onlinezähler, Temperatur, Arbeitsspeicher) kommen jetzt aus dem aktiven Design. Im Gruvbox-Design ist „Grenzwertig“ orange statt gelb, damit es sich vom Gruvbox-Grün klar unterscheidet.
- Die Farben haben jetzt Vorrang vor einem eigenen `~/.config/gtk-4.0/gtk.css`.
- Screenshots im Gruvbox-Design neu aufgenommen, neues Vergleichsbild `designs.png`.

## [1.1.1] – 2026-12-11

### Behoben
- System: Der interne Speicher wurde unter FRITZ!OS 8.25 nicht angezeigt. Die App liest die Belegung jetzt über die FRITZ!NAS-Schnittstelle (`/nas/api/data.lua`, `c=files&a=browse` mit `diskInfo`). Angeschlossene USB-Speicher erscheinen als eigene Zeile. Der alte Weg über `query.lua` bleibt als Rückfallebene.

### Geändert
- System: Wird kein Speicher gefunden, nennt der Hinweis die nötige Einstellung („Speicher (NAS)“ aktiv, Benutzerrecht „Zugang zu NAS-Inhalten“). Die Rohdaten zeigen jeden Versuch.

## [1.1.0] – 2026-12-11

### Neu
- Neuer Reiter **System** (Chip-Icon): CPU-Temperatur aktuell und als Verlauf, CPU-Auslastung mit Verlauf und Taktfrequenz, Arbeitsspeicher aufgeteilt in fest belegt, Cache und frei (mit Verlauf). Die Werte kommen über `query.lua` aus dem ctlmgr-Modul `cpu`, wie bei der Energieübersicht der Weboberfläche.
- System: interner Speicher und USB-Speicher mit Belegung, sofern die Box sie über `query.lua` herausgibt (unter FRITZ!OS 8 nicht gesichert; sonst erscheint ein Hinweis, Details in den Rohdaten).

### Geändert
- Die Reiterleiste wechselt jetzt schon unter 760 px Breite an den unteren Fensterrand, weil sieben Reiter mehr Platz brauchen.

## [1.0.3] – 2026-12-11

### Neu
- Verbrauch: Der Onlinezähler wird zuerst über `query.lua` gelesen (ctlmgr-Werte `inetstat:status/…`). Diese alte Schnittstelle nutzt auch das Python-Paket fritzconnection noch. Damit soll der Onlinezähler auch unter FRITZ!OS 8.25 wieder erscheinen, jetzt mit Onlinezeit und Anzahl der Verbindungen. Danach probiert die App `data.lua` und `/api/v0`.
- Ereignisse: Das Protokoll kommt jetzt bevorzugt über den offiziellen TR-064-Weg `X_AVM-DE_GetDeviceLogPath` (wie bei fritzconnection) – mit Kategorie und Ereignisnummer, unabhängig von Änderungen an der Weboberfläche.

## [1.0.2] – 2026-12-11

### Behoben
- Verbrauch: Statt „Expecting value: line 1 column 1“ erscheint jetzt eine verständliche Meldung. Ursache: FRITZ!OS 8.25 liefert den Onlinezähler über die alte Seite `data.lua?page=netCnt` nicht mehr aus.

### Neu
- Verbrauch: Liefert die alte Seite keine Daten, probiert die App die REST-Schnittstelle der neuen Weboberfläche (`/api/v0/…`) mit mehreren möglichen Pfaden und erkennt dabei auch andere Datenformate.
- Rohdaten-Ansicht: zeigt für den Onlinezähler jeden probierten Weg mit Ergebnis sowie Antworten der Box, die kein JSON waren – als Grundlage für die Anpassung an neue FRITZ!OS-Versionen.

## [1.0.1] – 2026-12-11

### Behoben
- Verbrauch: Der Onlinezähler brach mit „Keine Antwort … timed out“ ab. Die App fragt die Seiten der Weboberfläche (DOCSIS, Ereignisse, Onlinezähler) jetzt nacheinander statt gleichzeitig ab, wartet bis zu 45 Sekunden und versucht es bei einer Zeitüberschreitung einmal erneut.

### Geändert
- Verbrauch: Ist der Onlinezähler nicht erreichbar, bleibt das Live-Datenvolumen der laufenden Verbindung trotzdem sichtbar; der Fehler steht oben mit „Erneut versuchen“.
- Fehlermeldungen bei Zeitüberschreitung nennen jetzt die Wartezeit und die betroffene Seite.

## [1.0.0] – 2026-12-11

### Neu
- GTK4/libadwaita-App mit sechs Reitern und eigenen Icons: Internet, DOCSIS, LAN, WLAN, Ereignisse, Verbrauch; bei schmalem Fenster Reiterleiste unten.
- Internet: Verbindungsstatus, Zugangsart, bereitgestellte Geschwindigkeit, öffentliche IPv4/IPv6, Präfix, DNS, Box-Infos und ein Live-Diagramm für Download/Upload.
- DOCSIS: alle Down- und Upstream-Kanäle (3.0 und 3.1) mit Frequenz, Modulation, Pegel, MSE/MER, Latenz und Fehlerzählern, Pegeldiagramme mit Ampelbewertung nach üblichen Richtwerten.
- LAN und WLAN: Geräte mit IP, MAC, Port bzw. Signalstärke, Band und Datenrate; Funknetze; Suche und inaktive Geräte einblendbar.
- Ereignisse: Protokoll nach Tagen gruppiert mit Kategorien-Filter und Suche.
- Verbrauch: Onlinezähler (Heute bis Vormonat) als Diagramm und Tabelle, Datenvolumen der laufenden Verbindung live.
- Passwort im GNOME-Schlüsselbund, Demo-Modus (`--demo`), Rohdaten-Ansicht zur Diagnose.
- Installationsskript für Fedora, Debian/Ubuntu, Arch und openSUSE.
- Technik: TR-064 mit Digest-Auth und Login an der Weboberfläche (PBKDF2, Fallback MD5) nur mit der Python-Standardbibliothek; simulierte FRITZ!Box zum Testen (`tools/mockbox.py`).
