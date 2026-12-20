# Unterstützte Marken

Stand: LED-Steuerung **3.19.2** (2026-12-15). Diese Liste wird bei jeder Erweiterung um Hersteller oder Gerätetypen aktualisiert.

Die App spricht sieben **Plattformen** an. Viele Marken bauen auf einer davon auf. Entscheidend ist deshalb meist nicht die Marke auf der Verpackung, sondern **mit welcher App das Gerät eingerichtet wird**.

## Auf einen Blick

| Plattform / Marke | Eingerichtet in der App | Gerätetypen in der LED-Steuerung | Verbindung | Seit |
|---|---|---|---|---|
| **Tuya / Smart Life** | Smart Life, Tuya Smart (und Marken-Apps auf Tuya-Basis, s. u.) | Lampen, LED-Strips, Steckdosen, Leisten, Schalter, Ventilatoren, Sensoren, Rollläden, Kameras (Live-Bild über die Cloud) | lokal, sonst Cloud | 1.0 |
| **TP-Link Tapo** | Tapo | Lampen, LED-Strips (mit Effekten), Steckdosen, Leisten, Schalter, Kameras (Live-Bild, Schwenken/Neigen) | lokal | 2.0 |
| **TP-Link Kasa** | Kasa | Lampen, LED-Strips, Steckdosen, Leisten, Schalter | lokal | 2.0 |
| **Philips WiZ** | WiZ | Lampen (Farbe, Weiß), Steckdosen | lokal | 3.12.0 |
| **Ledvance / Osram Smart+ WiFi** | Ledvance | Lampen, Steckdosen, Leisten | lokal | 3.12.0 |
| **Xiaomi / Mi Home** | Mi Home (Xiaomi Home) | Ventilatoren | lokal | 3.13.0 |
| **Govee** | Govee Home („LAN Control“ einschalten) | Lampen, LED-Strips, Lichtleisten | lokal | 3.15.0 |
| **Nanoleaf** | Nanoleaf | Light Panels, Canvas, Shapes, Elements, Lines (mit Effekten) | lokal | 3.15.0 |

„Lokal“ heißt: gesteuert wird direkt im Heimnetz, ohne Umweg über die Hersteller-Cloud.

## 1. Tuya / Smart Life

Tuya liefert Technik und App für sehr viele Marken. Funktioniert ein Gerät mit der App **Smart Life** oder **Tuya Smart**, funktioniert es in der Regel auch hier. Viele Marken-Apps sind Tuya-Apps unter anderem Namen; Geräte daraus lassen sich meist auch in Smart Life einbinden.

Bekannte Marken auf Tuya-Basis (Auswahl, nicht vollständig):

| Marke | Hinweis |
|---|---|
| **Lidl Home** (Silvercrest, Livarno) | Lidl-Home-App ist Tuya-basiert |
| **LSC Smart Connect** (Action) | App „LSC Smart Connect“ |
| **Nedis SmartLife** | |
| **EMOS GoSmart** | |
| **Immax NEO PRO** | |
| **Tesla Smart** | |
| **ETA SMART** | |
| **Moes** | |
| **Avatto** | |
| **Teckin** | |
| **Koogeek** | |

**Effekte und Szenen (ab 3.16.0)** – gilt für alle Tuya-Marken oben, auch künftige Modelle:

- Lampen und Strips mit dem üblichen Szenen-Datenpunkt (`scene_data_v2`) bekommen acht mitgelieferte Effekte (Regenbogen, Party, Ozean, Sonnenuntergang, Wald, Kerzenlicht, Atmen …).
- **Lichterketten ohne Farbe** (z. B. Weihnachtsbaum-Ketten mit 8 Leuchtmodi, Tuya-Kategorie „dc“), die ihren Modus in einem herstellereigenen Datenpunkt ab 101 ablegen: Auswahl „Modus 1“ bis „Modus 8“, Anzahl auf der Geräteseite einstellbar (bis 64) und automatisch erweitert, wenn die Kette einen höheren Modus meldet (ab 3.19.1); jeder Modus aus der App lässt sich mit „Merken …“ unter eigenem Namen speichern – ab 3.19.0.
- **RGBIC-Strips** (Lauflicht-Strips, z. B. LSC Smart Connect RGBIC, Neon-Strips) bekommen die 44 Dreamlight-Szenen, die auch die LSC-App anbietet (Nordlicht, Weihnachten, Neonwelt …) – ab 3.16.4, erkannt am Szenen-Datenpunkt 51 oder an Streifenlänge/Pixelzahl.
- Ältere Lampen mit vier festen Szenen (`scene_1` … `scene_4`) zeigen diese Szenen zur Auswahl.
- **Jede Szene aus der Smart-Life-, LSC- oder Lidl-App** (auch die bunten Lauflicht-Szenen von RGBIC-Strips wie LSC Smart Connect, ab 3.16.2 auch bei Strips mit herstellereigenem Szenen-Datenpunkt) lässt sich mit „Laufende Szene merken“ unter einem Namen speichern und danach in der LED-Steuerung wieder auswählen.
- Viele RGBIC-Strips melden nicht, welche Szene gerade läuft. Eine in der LSC-App gewählte Szene lässt sich dann nicht merken; die mitgelieferten Dreamlight-Szenen stehen trotzdem zur Auswahl.
- Nicht möglich: Musik-Modus (braucht das Handy-Mikrofon) und eigene Szenen direkt in der App entwerfen.

**Wichtig:** Zigbee-Geräte von Tuya-Marken (z. B. Lidl-Zigbee-Lampen) brauchen ein Tuya-Gateway und funktionieren dann über die Cloud-Anbindung; die schnelle lokale Steuerung geht nur bei WLAN-Geräten.

## 2. TP-Link Tapo und Kasa

Beide Marken von TP-Link laufen über dasselbe Konto (Menü → Konten → „TP-Link Tapo“).

- **Tapo:** Steckdosen (z. B. P100, P110, P115), Leisten (z. B. P300), Lampen und Strips (z. B. L530, L900), Schalter, Kameras (z. B. C220, inkl. Schwenken/Neigen)
- **Kasa:** Steckdosen, Leisten, Wandschalter, Lampen und Strips, die lokal mit der Kasa-App steuerbar sind

**Lichteffekte (ab 3.16.0):** Alle Effekte, die das Gerät selbst meldet, erscheinen auf der Lampenseite – bei Strips wie **L900, L920, L930** z. B. Aurora, Christmas, Flicker, Ocean, Rainbow; bei Lampen mit Effekten (z. B. L530) Party und Relax. Erkannt werden Effekte und Segment-Effekte (ab 3.16.2). Eigene Effekte aus der Tapo-App: in der Tapo-App starten, dann in der LED-Steuerung mit „Merken …“ speichern (ab 3.16.1). Neue Modelle bekommen ihre Effekte automatisch, sofern python-kasa sie kennt.

Neuere Tapo-Geräte brauchen in der Tapo-App „Drittanbieter-Kompatibilität“ (Ich → Drittanbieter-Dienste).

## 3. Philips WiZ (WiZ Connected)

WiZ ist eine offene WLAN-Plattform von Signify. Alles, was in der **WiZ-App** läuft, funktioniert hier:

| Marke | Hinweis |
|---|---|
| **WiZ** | Lampen, Strips, Leuchten, Steckdosen |
| **Philips Smart LED / Philips Smart Lighting „Connected by WiZ“** | nicht zu verwechseln mit Philips Hue |
| **Trio Lighting** | Leuchten „mit WiZ-Technologie“ |
| **SLV Play** | |

**Nicht unterstützt: Philips Hue.** Hue ist ein eigenes System (Zigbee mit Bridge) und mit WiZ nicht kompatibel.

## 4. Ledvance / Osram Smart+ WiFi

- **Ledvance Smart+ WiFi** und **Osram Smart+ WiFi** (Ledvance nutzt die Marke Osram weiter): Lampen, Steckdosen, Leisten – eingetragen mit Geräte-ID und Local Key aus der Ledvance-App. Effekte und „Laufende Szene merken“ wie bei Tuya (ab 3.16.0).
- **Nicht unterstützt:** Osram/Ledvance **Zigbee**-Lampen (Smart+ Zigbee, früher Lightify). Tipp: an eine Hue-Bridge koppeln.

## 5. Xiaomi / Mi Home

Bisher nur **Ventilatoren**, eingetragen mit IP-Adresse und Token:

| Marke | Modelle (Beispiele) |
|---|---|
| **Xiaomi / Mi** (Smart Standing Fan, Smart Tower Fan …) | dmaker.fan.p9, p10, p11, p15, p18, p33, 1c und neuere MIoT-Modelle |
| **Smartmi** (Modellkennung „zhimi“) | zhimi.fan.v2, v3, sa1, za1, za3, za4, za5 |
| **Dmaker** | dmaker.fan.p5 |
| **Leshow** | leshow.fan.ss4 |

Neuere Modelle, die nicht in der Liste stehen, funktionieren meist trotzdem: Die App holt ihre Gerätebeschreibung beim Hinzufügen von miot-spec.org.

## 6. Govee

Gesteuert wird über Govees offizielle **LAN-Schnittstelle** – nur bei Modellen, die in der Govee-Home-App beim Gerät den Schalter **„LAN Control“** anbieten (vor allem LED-Strips, Lichtleisten, Stehlampen und neuere Lampen). Dieser Schalter muss einmal eingeschaltet werden.

- Ein/Aus, Helligkeit, Farbe, Farbtemperatur (2000–9000 K)
- **Nicht** über die LAN-Schnittstelle: Szenen/DIY-Effekte und Segmentsteuerung; Geräte ohne „LAN Control“ (z. B. viele Bluetooth-only-Modelle, Sensoren, Luftbefeuchter)
- UDP-Port 4002 darf auf dem PC nicht dauerhaft von einem anderen Programm belegt sein (z. B. Home Assistant mit Govee-Integration).

## 7. Nanoleaf

Über die lokale **Nanoleaf OpenAPI**, einmal per Knopfdruck koppeln:

| Produktlinie | Modell |
|---|---|
| **Light Panels** (früher Aurora) | NL22 |
| **Canvas** | NL29 |
| **Shapes** (Hexagons, Triangles, Mini Triangles) | NL42, NL47, NL48 |
| **Elements** | NL52 |
| **Lines** | NL59 |
| **Essentials mit Matter über WLAN** (Bulbs, Lightstrips) | ab Firmware 3.0.10 |

- Ein/Aus, Helligkeit, Farbe, Farbtemperatur und **Effekte** (die Liste kommt aus der Nanoleaf-App)
- **Nicht unterstützt:** Essentials nur mit **Thread**, **Skylight**, die **Remote**

## Nicht unterstützt (Stand jetzt)

- Philips **Hue**, IKEA **Trådfri / Dirigera**, Osram/Ledvance **Zigbee**, andere reine Zigbee- oder Z-Wave-Systeme ohne Tuya-Gateway
- **Matter**-only-Geräte ohne Hersteller-App einer der Plattformen oben
- **Yeelight**, **Shelly**, **AVM FRITZ!DECT**, **Homematic**
- Govee-Geräte ohne „LAN Control“, Nanoleaf Essentials nur mit Thread, Nanoleaf Skylight
- Andere Xiaomi-Geräte als Ventilatoren (z. B. Luftreiniger, Saugroboter, Lampen)

Wünsche für weitere Marken gerne als Issue oder direkt im Chat.
