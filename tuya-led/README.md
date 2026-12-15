# LED-Steuerung für Tuya-, Tapo-, WiZ-, Ledvance-, Xiaomi-, Govee- und Nanoleaf-Geräte (GTK4 / libadwaita)

Steuert Tuya-/Smart-Life-, TP-Link-Tapo-/Kasa-, Philips-WiZ-, Ledvance-/Osram-Smart+-WiFi-Geräte und Xiaomi-Ventilatoren unter Linux: LED-Lampen, Strips und Lichterketten, dazu Steckdosen, Steckdosenleisten, Schalter, Sensoren, Rollläden und mehr.

| Favoriten | Lampe mit Effekt | Alle Geräte |
|:---:|:---:|:---:|
| <img src="screenshots/favoriten.png" width="260" alt="Startseite mit Gruppen und Favoriten als leuchtende Kacheln"> | <img src="screenshots/lampe.png" width="260" alt="Lampenseite mit Helligkeitsring und Effekt „Nordlicht“"> | <img src="screenshots/alle-geraete.png" width="260" alt="Alle Geräte nach Rubriken sortiert"> |

<sub>Screenshots mit Testgeräten (Simulatoren), Stand: Version 3.18.1.</sub>

- **Anmeldung über dein Tuya-Konto**: Die Geräteliste und die Local Keys kommen aus der Tuya-Cloud.
- **Lokale Steuerung**: Gesteuert wird direkt im LAN, also schnell und ohne Cloud-Umweg. Wenn das nicht klappt, nimmt die App automatisch die Cloud.
- Ein/Aus, Helligkeit, Farbtemperatur, Farbton und Sättigung, Farb-Presets, eigene Farbe per Regler oder HEX-Code, „Alle an/aus“.
- Unterstützt neue (DP 20–24) und ältere (DP 1–5) Tuya-Leuchten.
- **Steckdosen & Schalter**: ein Schalter pro Kanal (auch Leisten und USB-Ports), Leistung/Spannung/Strom/Verbrauch, Countdown, Verhalten nach Stromausfall, Kindersicherung.
- **Alle anderen Geräte**: Die Detailansicht baut sich aus den Tuya-Gerätedaten selbst auf. Schalter, Auswahlfelder, Regler und Buttons (z. B. Öffnen/Stopp/Schließen) zum Steuern, dazu alle Messwerte nur zum Ablesen.
- **Favoriten als Startseite**: Der Reiter „Favoriten“ erscheint beim Öffnen immer zuerst. Jeder Favorit zeigt Typ-Symbol, Name, Zustand (z. B. „An · 80 % · Farbe“ oder „An · 12,3 W“) und einen Ein/Aus-Schalter. Ein Klick öffnet die Einstellungen des Geräts.
- **Alle Geräte**: Der zweite Reiter zeigt alle Geräte, nach Typ in Rubriken mit Symbol sortiert (Gruppen, Lichter, Steckdosen & Schalter, weitere Geräte).
- **Gruppen**: Geräte zu Gruppen wie „Wohnzimmer“ oder „Fernsehabend“ zusammenfassen und die ganze Gruppe mit einem Schalter ein- oder ausschalten. Lichter, Steckdosen und einzelne Steckdosen einer Leiste lassen sich frei mischen, auch über Hersteller hinweg.

  <img src="screenshots/gruppe.png" width="260" alt="Gruppe „Fernsehabend“ mit zwei Geräten">
- **Umbenennen**: Jedes Gerät lässt sich unter „Verbindung“ umbenennen. Eigene Namen bleiben bei der nächsten Gerätesuche erhalten.
- Geräte ohne eigene IP (z. B. Zigbee-Geräte hinter einem Gateway) werden über die Cloud gesteuert.

## Design „Licht als Material“ (ab Version 3.0)

Die Oberfläche zeigt Licht so, wie es ist. Farbe erscheint nur dort, wo ein Gerät wirklich leuchtet. Die übrige App bleibt in ruhigen Tönen, und Grün steht ausschließlich für „an“.

**Designs (ab 3.18.0):** Unter Menü → Design stehen drei Varianten zur Wahl – **Hell** und **Dunkel** (neutrale Töne wie in GNOME) sowie **Gruvbox** (warme Gruvbox-Töne, Standard). Der Wechsel wirkt sofort und gilt auch für das Kamerafenster; die Wahl steht in `~/.config/tuya-led/settings.json`. Im hellen Design werden sehr helle Lichtfarben (Weißlicht) für Ring und Regler etwas abgedunkelt, damit sie auf hellem Grund sichtbar bleiben.

<img src="screenshots/designs.png" width="780" alt="Die Startseite in den Designs Hell, Dunkel und Gruvbox">

- **Favoriten als Kacheln**: Eingeschaltete Lampen glühen in ihrer echten Farbe, umso stärker, je heller sie sind. Steckdosen zeigen ihre Leistung. Oben stehen die Gruppen als Kacheln im selben Stil. Eine Gruppe leuchtet in der Mischfarbe ihrer eingeschalteten Lampen und zeigt z. B. „3 von 4 an“. Ein Klick öffnet die Gruppe, der Schalter schaltet alle Geräte darin.
- **Lampenseite**: In der Mitte leuchtet eine Scheibe mit Helligkeitsring. Für Weißlicht gibt es Farbtemperatur und Schnellwahl (Warm/Neutral/Kalt). Im Farbmodus gibt es:
  - zehn vorgefertigte Farben
  - vier Stimmungen (Abendrot, Tiefsee, Polarlicht, Kerzenschein), die Farbe und Helligkeit zusammen setzen
  - eigene Farben über Farbton und Sättigung oder als HEX-Code (z. B. `#FF8800`), mit „Farbe merken“. Bis zu acht Farben je Lampe; ein Rechtsklick entfernt eine.
- **Steckdosen und Leisten**: Jede Steckdose ist als Schuko-Dose gezeichnet und schaltet per Klick. Dazu kommen „Alle ein-/ausschalten“ und große Verbrauchswerte.
- **Alle Geräte**: Lampen haben einen kleinen Farbpunkt, der in ihrer Lichtfarbe leuchtet. Der Untertitel zeigt den Zustand, z. B. „An, 70 %, warmweiß“.

## Unterstützte Marken

Tuya/Smart Life (mit vielen Marken wie Lidl Home, LSC Smart Connect, Nedis), TP-Link Tapo und Kasa, Philips WiZ (auch Philips Smart LED „Connected by WiZ“, Trio, SLV Play), Ledvance/Osram Smart+ WiFi, Xiaomi-Ventilatoren, Govee (mit „LAN Control“) und Nanoleaf-Panels. Die vollständige Liste mit Gerätetypen und Ausnahmen steht in **[MARKEN.md](MARKEN.md)**.

## Installation (Fedora, Ubuntu, Debian)

```bash
cd tuya-led
./install.sh
```

Unterstützt werden **Fedora** (ab 40) sowie **Ubuntu** (ab 24.04) und **Debian** (ab 13 „Trixie“) samt Ablegern wie Linux Mint, Pop!_OS oder Zorin. Nötig ist libadwaita ab 1.5; Debian 12 ist dafür zu alt, das Skript bricht dann mit einem klaren Hinweis ab.

Das Skript erkennt das System und installiert GTK 4, libadwaita, PyGObject, GStreamer und weitere Systempakete per **dnf** bzw. **apt**. Dazu kommen `tinytuya`, `tuya-device-sharing-sdk`, `python-kasa`, `pywizlight` und `python-miio` per pip, nur für deinen Benutzer (`~/.local`). Unter Debian/Ubuntu sperrt das System pip für das System-Python (PEP 668); das Skript installiert dort mit `--break-system-packages`, aber ausschließlich in `~/.local`, die Systempakete bleiben unangetastet. Lässt sich python-miio nicht vollständig installieren (meist wegen des alten Moduls `netifaces`), installiert das Skript es ohne diese Abhängigkeit, die App braucht sie nicht.

Ist `python3` auf ein nachinstalliertes Python umgestellt (z. B. deadsnakes-PPA oder pyenv), passt die GTK-Anbindung des Systems nicht dazu. Das Skript nimmt dann automatisch das System-Python, für das GTK installiert ist, und merkt es sich auch fürs OpenDeck-Plugin.

Danach findest du die App im Anwendungsmenü als **LED-Steuerung**, oder du startest sie mit `~/.local/bin/tuya-led` (nach einer neuen Anmeldung auch einfach mit `tuya-led`).

Ohne Installation testen: `python3 -m tuya_led` im Ordner `tuya-led`.

## Konten verbinden

In der App: **Menü → Konten …** Dort siehst du alle verbundenen Konten und kannst weitere hinzufügen oder entfernen.
Du kannst beliebig viele Konten parallel nutzen, z. B. dein eigenes Smart-Life-Konto, das Konto der Eltern, ein Tapo-Konto, WiZ, Ledvance, Xiaomi, Govee und Nanoleaf.
Mit einer optionalen **Bezeichnung** (z. B. „Wohnung“) behältst du den Überblick.

Für Tuya gibt es zwei Methoden:

### A) Mit der Smart-Life-App anmelden (empfohlen)

Du brauchst kein Developer-Konto und kein IoT-Core-Abo.

1. In der Smart-Life- bzw. Tuya-Smart-App: **Ich → Zahnrad → Konto und Sicherheit → Benutzercode**. Den Code abschreiben.
2. In der LED-Steuerung **Mit Smart-Life-App anmelden** wählen, den Code eintragen und auf **QR-Code anzeigen** klicken.
3. In der App: **Ich → Scan-Symbol oben rechts**. Den QR-Code scannen und die Anmeldung bestätigen.

Der Token wird automatisch erneuert und bleibt so dauerhaft gültig.

> Tuya vergibt für diese Anmeldung keine eigenen Kennungen an Privatleute. Die App nutzt deshalb, wie andere Community-Tools auch,
> die Kennung der offiziellen Home-Assistant-Integration. In der Smart-Life-App kann die Anmeldung daher als „Home Assistant“ erscheinen.
> Tuya kann das jederzeit ändern. Die lokale Steuerung mit den gespeicherten Keys läuft trotzdem weiter.

### B) Tuya-Developer-Projekt (Access ID & Secret)

1. Auf <https://iot.tuya.com> ein Cloud-Projekt anlegen (Smart Home, Data Center *Central Europe*).
2. Access ID und Secret aus **Overview** kopieren.
3. Unter **Devices → Link App Account** das App-Konto per QR-Code verknüpfen.
4. Unter **Service API** muss „IoT Core“ aktiv sein. Die kostenlose Testphase muss alle paar Monate verlängert werden.

### C) TP-Link Tapo (auch Kasa)

1. In der Tapo-App: **Ich → Tapo Lab → Kompatibilität mit Drittanbietern** einschalten. Das ist bei neuerer Firmware nötig.
2. In der LED-Steuerung **TP-Link Tapo** wählen und die E-Mail-Adresse und das Passwort deiner Tapo-App eingeben.
3. Die App sucht die Geräte im Heimnetz und steuert sie ausschließlich lokal.
   Die Zugangsdaten braucht sie nur für die verschlüsselte Verbindung zu den Geräten. Sie werden an keinen Server geschickt.

Unterstützt werden Tapo-Steckdosen (mit Leistung und Tagesverbrauch, z. B. P110/P115), Steckdosenleisten (z. B. P300, jede Steckdose mit ihrem Namen aus der App), Lampen und Strips (z. B. L530/L900, mit Farbe und Farbtemperatur) sowie Schalter. Kasa-Geräte funktionieren ebenso.

### D) Philips WiZ

WiZ braucht kein Konto: Die Geräte werden per Broadcast im Heimnetz gefunden und ausschließlich lokal gesteuert (UDP, Port 38899).

1. Die Lampen müssen einmal in der WiZ-App eingerichtet sein.
2. In der LED-Steuerung **Philips WiZ** wählen und **Geräte suchen**.
3. **Nur bei neuerer Firmware:** Lassen sich Lampen anzeigen, aber nicht schalten, braucht die App den **Signierschlüssel** deines Zuhauses. In der WiZ-App das Zuhause für die lokale Integration exportieren (JSON-Datei) und die Datei unter **Konten → Philips WiZ → Exportdatei wählen …** öffnen, oder den Wert `udp_signing_key` (32 Zeichen) einfügen. Enthält die Datei Gerätenamen, übernimmt die App sie.

Die Lampen kennen ihren Namen aus der WiZ-App lokal nicht. Ohne Export heißen sie zunächst z. B. „WiZ Farblampe 3A1F“ (die letzten Stellen der MAC-Adresse) und lassen sich in der App umbenennen. Unterstützt werden Farb- und Weißlichtlampen sowie WiZ-Steckdosen (mit Leistung, sofern sie messen). Geräte, die bei einer Suche nicht antworten (z. B. Lampe am Lichtschalter ausgeschaltet), bleiben in der Liste.

### E) Ledvance / Osram Smart+ WiFi

Ledvance-WLAN-Geräte sind technisch Tuya-Geräte, stecken aber in der Ledvance-App statt in Smart Life. Die App steuert sie lokal mit **Geräte-ID** und **Local Key**:

1. In der Ledvance-App: **Mehr → Sprachassistenten → Home Assistant → WLAN** und das Gerät wählen (je nach App-Version leicht anders benannt). Dort stehen Geräte-ID und Local Key.
2. In der LED-Steuerung **Ledvance** wählen, Name, Geräte-ID und Local Key eintragen und **Hinzufügen**. Die IP-Adresse ist optional, ohne sucht die App im Netz.
3. Die App prüft das Gerät und erkennt Protokollversion (3.1–3.5) und Typ (Lampe, Steckdose oder Steckdosenleiste) selbst. Für jedes weitere Gerät die Seite erneut öffnen.

Der Local Key ändert sich, wenn ein Gerät in der Ledvance-App neu eingerichtet wird. Dann das Gerät einfach erneut eintragen. **Zigbee**-Lampen von Osram/Ledvance gehen auf diesem Weg nicht. Sie lassen sich z. B. an eine Hue-Bridge koppeln.

Bei den Tuya-Methoden scannt die App danach das LAN nach den IP-Adressen (ca. 20 Sekunden) und steuert die Lichter lokal.

### F) Xiaomi / Mi Home (Ventilatoren)

Xiaomi-Ventilatoren werden lokal im Heimnetz gesteuert (miIO-Protokoll, UDP-Port 54321). Dafür braucht die App die **IP-Adresse** und das **Token** des Geräts.

1. **Token holen:** Den [Xiaomi-cloud-tokens-extractor](https://github.com/PiotrMachowski/Xiaomi-cloud-tokens-extractor) herunterladen und starten (`python3 token_extractor.py`), mit dem Mi-Home-Konto anmelden und den Server wählen (in Deutschland meist `de`). Die Liste zeigt Name, IP-Adresse, Modell und Token jedes Geräts.
2. In der LED-Steuerung **Xiaomi / Mi Home** wählen, Name, IP-Adresse und Token eintragen und **Hinzufügen**.
3. Die App erkennt das Modell selbst. Bei neueren Lüftern (MIoT) holt sie beim ersten Hinzufügen die Gerätebeschreibung von [miot-spec.org](https://miot-spec.org) und speichert sie; ohne Internet nutzt sie die in python-miio eingebauten Tabellen (u. a. dmaker.fan.p9/p10/p11/p15/p18/p33/1c, zhimi.fan.za5). Ältere Modelle (zhimi.fan.v2/v3/sa1/za1/za3/za4, dmaker.fan.p5, leshow.fan.ss4) laufen über die Geräteklassen von python-miio.

Je nach Modell lassen sich Ein/Aus, Lüfterstufe, Geschwindigkeit in Prozent, Schwenken und Schwenkwinkel, Modus (z. B. Naturwind, Schlafmodus), Ausschalt-Timer, Kindersicherung, Signalton und Display-Licht einstellen. Ventilatoren stehen in der eigenen Rubrik „Ventilatoren“. Das Token ändert sich, wenn der Lüfter in Mi Home neu eingerichtet wird; dann das Gerät erneut eintragen.

### G) Govee

Govee-Lampen und -Strips werden über Govees offizielle LAN-Schnittstelle gesteuert (UDP, ohne Konto und Cloud).

1. In der **Govee Home**-App das Gerät öffnen → Zahnrad → **LAN Control** einschalten. Fehlt der Schalter, kann das Modell nicht lokal gesteuert werden.
2. In der LED-Steuerung **Govee** wählen und **Geräte suchen**. Findet die Suche nichts (z. B. Geräte in einem anderen Netzsegment), die IP-Adressen eintragen.

Unterstützt: Ein/Aus, Helligkeit, Farbe, Farbtemperatur. Szenen und Segmente bietet die LAN-Schnittstelle nicht. Die Antworten der Geräte kommen immer an UDP-Port 4002 des PCs; App und OpenDeck-Plugin belegen ihn jeweils nur kurz und teilen ihn sich. Dauerhaft belegt (z. B. durch Home Assistant mit Govee-Integration auf demselben PC) lassen sich Govee-Geräte noch schalten, aber ihr Zustand nicht lesen.

### H) Nanoleaf

Light Panels, Canvas, Shapes, Elements und Lines werden über die lokale Nanoleaf-OpenAPI gesteuert – inklusive der **Effekte** aus der Nanoleaf-App.

1. In der LED-Steuerung **Nanoleaf** wählen, die IP-Adresse eintragen oder **Suchen** antippen (findet Geräte per mDNS, wenn das Python-Paket `zeroconf` installiert ist).
2. Am Controller den **Einschaltknopf 5–7 Sekunden** halten, bis die LEDs blinken, und innerhalb von 30 Sekunden **Koppeln** drücken. Bei Geräten ohne Knopf das Koppeln in der Nanoleaf-App starten.

Auf der Lampenseite gibt es dann die Auswahl **Effekt**; Helligkeit lässt sich auch bei laufendem Effekt ändern. Nicht unterstützt: Essentials nur mit Thread, Skylight, Remote.

## Favoriten

- Ein Gerät öffnen und oben rechts auf den **Stern** tippen. Danach erscheint es im Reiter **Favoriten**.
- Ein erneuter Tipp auf den Stern entfernt es wieder. Die Favoriten erscheinen in der Reihenfolge, in der du sie hinzugefügt hast.

## Kameras (Smart Life / Tuya und TP-Link Tapo)

- Auf der Geräteseite einer Kamera gibt es den Knopf **„Live-Bild ansehen“**. Er öffnet ein eigenes Fenster mit dem Live-Video.
- Den Stream-Link holt die App über dein verbundenes Smart-Life-Konto (oder ein Developer-Projekt). Die Kamera muss also zu einem der Konten gehören.
- Zuerst wird RTSP versucht. Kommt nach 25 Sekunden kein Bild, wechselt die App automatisch zu HLS.
- **Bedienung im Videofenster:** ↻ verbindet neu. Doppelklick oder F11 schaltet Vollbild um, Esc beendet es. „Im externen Player öffnen“ startet Celluloid, mpv, VLC oder Totem, falls installiert.
- Das Videofenster läuft als **eigener Prozess**. Stürzt die Video-Wiedergabe ab (GStreamer oder Grafiktreiber), bleibt die App offen. Sie zeigt dann die Ursache und die letzten Meldungen an und bietet den externen Player an.
- Abgespielt wird mit GStreamer (`playbin`), RTSP über TCP. Ist `gstreamer1-plugin-gtk4` installiert, geht das Bild direkt an GTK, sonst nutzt die App ihre eigene Bildausgabe. Die Stummschalt-Taste schaltet den Ton der Kamera.
- Das Videofenster zeichnet mit OpenGL statt Vulkan, dekodiert in Software und nutzt keine Grafik-Auslagerung. Stürzt es trotzdem ab, startet die App es einmal im **sicheren Modus** neu. Der zeichnet ohne Grafikbeschleunigung und funktioniert auf jeder Grafikkarte. Beides vermeidet typische Abstürze, etwa mit NVIDIA-Treibern.
- Zum Testen lässt es sich auch direkt im Terminal starten: `cd ~/.local/share/tuya-led && python3 -m tuya_led.camera_viewer --device <Geräte-ID>`. Die Geräte-ID steht auf der Geräteseite unter „Verbindung“.
- **Tapo-Kameras** (z. B. C100/C200/C210/C225) liefern ihr Bild direkt im Heimnetz per RTSP, ohne Cloud. Dafür braucht die Kamera ein **Kamerakonto**:
  1. In der Tapo-App die Kamera öffnen und dann **Zahnrad → Erweiterte Einstellungen → Kamerakonto** aufrufen. Dort Benutzername und Passwort anlegen. Das ist nicht dein TP-Link-Login.
  2. In der LED-Steuerung auf der Kameraseite unter **Kamerakonto** eintragen und jeweils mit ✓ speichern.
  3. Die **Bildqualität** wählst du zwischen Hoch (HD, `stream1`) und Niedrig (SD, `stream2`). Klappt HD nicht, wechselt das Videofenster automatisch auf SD.
  - Neuere Kamera-Firmware lehnt die Steuerung über python-kasa ab (Fehler -40211). Abhilfe: in der Tapo-App **Ich → Drittanbieter-Dienste (bzw. Tapo Lab) → Drittanbieter-Kompatibilität** einschalten, dann in der App ↻ klicken. Ohne diese Einstellung erscheinen solche Kameras trotzdem, als reine Live-Bild-Kamera. Findet die Suche eine Kamera gar nicht, hilft **Menü → „Tapo-Kamera hinzufügen …“** (Name, IP-Adresse, Kamerakonto).
  - Schwenk-Neige-Kameras (z. B. C200/C210/C220) bekommen im Videofenster ein Steuerkreuz. Die Pfeiltasten funktionieren auch.
  - Der Schalter „Kamera aktiv“ schaltet den Privatsphäre-Modus, sofern die Kamera die Steuerung erlaubt. Erkannt werden Tapo-Kameras mit python-kasa ab Version 0.8.
- Für das Video braucht GStreamer passende Decoder. `install.sh` installiert sie mit: `gstreamer1-plugins-good`, `gstreamer1-plugins-bad-free`, `gstreamer1-plugin-openh264` und `glib-networking`.

## Gruppen

- In der Hauptansicht oben unter **Gruppen** auf **+** klicken.
- Einen Namen vergeben und die Geräte anhaken. Bei Steckdosenleisten kannst du das ganze Gerät oder einzelne Steckdosen wählen.
- Der Schalter in der Liste schaltet die ganze Gruppe: Er steht auf „an“, sobald mindestens ein Gerät der Gruppe an ist. Ausschalten schaltet dann alle aus.
- Auf der Gruppenseite schaltest du alle gemeinsam oder jedes Gerät einzeln. Über das Stift-Symbol bearbeitest oder löschst du die Gruppe.

## Effekte und Szenen

Auf der Lampenseite gibt es die Auswahl **Effekt**, sobald ein Gerät Effekte kann. Helligkeit lässt sich bei laufendem Effekt ändern; „Weiß“, „Farbe“ oder „Kein Effekt“ beendet ihn.

- **Tapo (L900, L920, L930, L530 …) und Kasa:** die Effekte, die das Gerät meldet (z. B. Aurora, Christmas, Ocean, Rainbow). Eigene Effekte aus der Tapo-App: Effekt in der Tapo-App starten, dann zeigt die LED-Steuerung „Szene aus der App“ und **„Merken …“** (der Name aus der Tapo-App ist vorausgefüllt).
- **Tuya, Smart Life, LSC Smart Connect, Lidl Home, Ledvance:** acht mitgelieferte Effekte für Lampen und Strips mit Szenen-Unterstützung, bei RGBIC-Strips (z. B. LSC) die 44 Dreamlight-Szenen der LSC-App, bei älteren Lampen die vier festen Szenen.
- **Szenen aus der Hersteller-App übernehmen** (sofern das Gerät meldet, welche Szene läuft – viele RGBIC-Strips tun das nicht): In der Smart-Life- oder LSC-App eine Szene starten (z. B. ein Lauflicht auf dem Strip). Die LED-Steuerung zeigt dann „Szene aus der App“ und den Knopf **„Merken …“**. Nach Eingabe eines Namens steht die Szene in der Effektliste. Unter **„Gemerkte Effekte“** lassen sich gemerkte Szenen wieder löschen.
- **Nanoleaf:** die Effekte aus der Nanoleaf-App.

Gemerkte Szenen stehen in `devices.json` beim jeweiligen Gerät.

## Sync-to-Sound (Tapo-LED-Strips)

Sync-to-Sound startest du in der Tapo-App: Das Handy nimmt den Ton auf und schickt ihn laufend über das WLAN an den Strip. Ohne diesen Datenstrom schaltet der Strip die Funktion nach wenigen Sekunden wieder ab, deshalb hat die LED-Steuerung dafür keinen Schalter. Läuft Sync-to-Sound, zeigen Kachel und Geräteliste das an. Welche Musik-Einstellungen dein Strip meldet, zeigt `diagnose.py`.

## Tapo-Gerät wird nicht gefunden

Lehnt ein Tapo-Gerät die Anmeldung ab, zeigt die App nach der Suche einen Hinweis mit IP-Adresse. Fast immer hilft dann: in der Tapo-App **Ich → Drittanbieter-Dienste (bzw. Tapo Lab) → Drittanbieter-Kompatibilität** einschalten oder einmal aus- und wieder einschalten. Danach das Gerät in der Tapo-App kurz bedienen und in der LED-Steuerung mit ↻ neu suchen.

## Gespeicherte Daten

Einstellungen liegen in `~/.config/tuya-led/`: `account.json` (Konten), `devices.json` (Geräte, IPs, gemerkte Szenen), `groups.json` (Gruppen), `favorites.json` (Favoriten) und `colours.json` (gemerkte Farben). Ordner und Dateien sind nur für deinen Benutzer lesbar (Rechte 0700/0600); die App korrigiert zu offene Rechte beim Start.

**Kennwörter und Schlüssel im Schlüsselbund (ab 3.17.0):** Tapo-Kennwort, Tuya-Secret, Smart-Life-Tokens, WiZ-Signierschlüssel, Local Keys, Gerätetokens (Xiaomi, Nanoleaf) und Kamerakennwörter speichert die App im Schlüsselbund der Anmeldung – unter GNOME im GNOME-Schlüsselbund, unter KDE in KWallet. Er ist mit dem Anmeldekennwort verschlüsselt und wird beim Anmelden entsperrt. In „Passwörter und Verschlüsselung“ (Seahorse) heißen die Einträge „LED-Steuerung – Konten“ und „LED-Steuerung – Geräte“. Vorhandene Zugangsdaten verschiebt die App beim ersten Start automatisch; unter Menü → Konten → Sicherheit steht, wo sie liegen.

<img src="screenshots/konten.png" width="260" alt="Konten-Dialog mit dem Abschnitt Sicherheit">

- Ohne Schlüsselbund (libsecret fehlt, Anmeldung per SSH ohne Sitzung) bleiben die Zugangsdaten wie bisher in den Dateien.
- Mit `TUYA_LED_NO_KEYRING=1 tuya-led` holt die App sie zurück in die Dateien – z. B. vor dem Umzug auf einen anderen Rechner.
- Backups von `~/.config/tuya-led/` enthalten die Kennwörter dann nicht mehr; nach dem Zurückspielen auf einem neuen Rechner Konten und Local Keys neu eintragen (oder vorher wie oben in die Dateien holen).

## Projektstruktur

```
tuya-led/
├── README.md               diese Anleitung
├── CHANGELOG.md            alle Änderungen, neueste oben
├── LICENSE                 GNU GPL 3.0
├── screenshots/            Bilder für diese README (mit Testgeräten aufgenommen)
├── MARKEN.md               unterstützte Marken, Gerätetypen und Grenzen
├── install.sh              Installation für Fedora, Ubuntu und Debian
├── requirements.txt        Python-Pakete (für pip)
├── diagnose.py             Fehlersuche im Terminal oder über Menü → Konten
├── data/
│   └── io.github.TuyaLED.desktop   Eintrag im Anwendungsmenü
└── tuya_led/               das Programm (Python-Paket)
    ├── __init__.py         macht den Ordner zum Python-Paket
    ├── __main__.py         Start mit „python3 -m tuya_led“
    │
    │   Oberfläche
    ├── app.py              Hauptfenster, Geräte-, Lampen- und Gruppenseiten, Konten-Dialog,
    │                       Diagnosefenster
    ├── widgets.py          gezeichnete Bausteine des Designs (Kacheln, Helligkeitsring, Schuko-Dosen)
    ├── theme.py            Designs Hell, Dunkel, Gruvbox und CSS „Licht als Material“
    ├── camera_viewer.py    Live-Bild einer Kamera – läuft als eigener Prozess
    ├── camera_sources.py   woher das Kamerabild kommt (Tuya-Cloud-Link, Tapo-RTSP)
    │
    │   Unterbau
    ├── backend.py          gemeinsame Basis aller Hersteller: Lampenzustand, Basisklassen für Lampen
    │                       und Geräte (Befehle sammeln, im Hintergrund senden), Gerätetypen,
    │                       Anzeigetexte, Fabrik für Konten
    ├── devices.py          wählt zu jedem gespeicherten Gerät die passende Klasse
    │                       (auch fürs OpenDeck-Plugin)
    ├── config.py           liest und schreibt die Dateien unter ~/.config/tuya-led/
    ├── keyring_store.py    Kennwörter und Schlüssel im Schlüsselbund (libsecret)
    │
    │   ein Modul je Hersteller
    ├── tuya.py             Tuya / Smart Life: Cloud-Konten, QR-Anmeldung, LAN-Suche,
    │                       lokale Steuerung (tinytuya) mit Cloud-Rückfall
    ├── tuya_scenes.py      Tuya-Szenen: Datenpunkt erkennen, Szenendaten lesen/schreiben,
    │                       mitgelieferte Effekte
    ├── ledvance.py         Ledvance / Osram Smart+ WiFi – baut auf tuya.py auf
    ├── tapo.py             TP-Link Tapo und Kasa (python-kasa), inkl. Lichteffekte und Kamera schwenken
    ├── wiz.py              Philips WiZ (pywizlight)
    ├── xiaomi.py           Xiaomi-Ventilatoren (python-miio, miot-spec.org)
    ├── govee.py            Govee über die LAN-API (UDP, nur Standardbibliothek)
    └── nanoleaf.py         Nanoleaf über die OpenAPI (HTTP, nur Standardbibliothek)
```

**So hängt es zusammen:** Die Oberfläche (`app.py`) kennt nur die Basisklassen aus `backend.py`. Welche Klasse ein Gerät bekommt, entscheidet `devices.py` anhand des Herstellers in `devices.json`. Ein neuer Hersteller braucht deshalb nur ein eigenes Modul, einen Eintrag in `devices.py` und eine Seite im Konten-Dialog.

### Nach der Installation

`install.sh` legt die Dateien nur für deinen Benutzer ab, ohne Root-Rechte:

```
~/.local/
├── bin/tuya-led                              Startbefehl
├── share/applications/io.github.TuyaLED.desktop   Eintrag im Anwendungsmenü
└── share/tuya-led/                           Kopie von tuya_led/ und diagnose.py
    └── python                                gewähltes Python (nutzt auch das OpenDeck-Plugin)

~/.config/tuya-led/                           deine Daten – nie ins Repository
├── account.json                              Konten (inkl. Tapo-Passwort, WiZ-Schlüssel)
├── devices.json                              Geräte, IPs, Local Keys, Tokens, Kamerakonten
├── groups.json                               Gruppen
├── favorites.json                            Favoriten
└── colours.json                              gemerkte Farben
```

Python-Pakete, die pip installiert, landen in `~/.local/lib/python3.x/site-packages/`.

## Fehlersuche

Unter **Menü → Konten → Diagnose ausführen** prüft die App in einem eigenen Fenster installierte Pakete, alle Konten, die Erreichbarkeit von Ledvance-, Xiaomi-, Govee- und Nanoleaf-Geräten und die Tuya-LAN-Suche. Mit dem Kopieren-Knopf lässt sich die Ausgabe weitergeben; sie enthält keine Passwörter, Keys oder Tokens. Im Terminal geht dasselbe mit `python3 ~/.local/share/tuya-led/diagnose.py`.


- **„Über Tuya-Cloud“ statt „Lokal“**: Der LAN-Scan hat das Gerät nicht gefunden. Häufige Gründe: anderes Subnetz/VLAN, Gast-WLAN oder eine Firewall, die UDP 6666/6667 blockiert.
  Dann in der Detailansicht unter *Verbindung* die IP von Hand eintragen. Die IP findest du z. B. in der FRITZ!Box oder in der Tuya-App unter Geräteinformationen.
  Wenn es immer noch nicht klappt, die *Protokollversion* durchprobieren (meist 3.3, neuere Geräte 3.4 oder 3.5).
- **„Nicht erreichbar“**: Ist das Gerät stromlos oder gerade in der Tuya-App geöffnet? Manche Geräte erlauben nur eine lokale Verbindung gleichzeitig.
- **Local Key geändert**: Passiert, wenn ein Gerät in der App neu angelernt wurde. Dann einfach auf ↻ klicken.
- Ausführliche Logs: im Terminal mit `tuya-led` starten.

- **Diagnose**: `python3 ~/.local/share/tuya-led/diagnose.py` prüft Anmeldung, Cloud-Geräte und LAN-Scan einzeln.

## Lizenz

GNU General Public License 3.0 (GPL 3.0), siehe [LICENSE](LICENSE). Realisiert von Andreas Rohr mit Claude AI.
