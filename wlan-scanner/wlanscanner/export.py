"""Export der gesammelten Netze als CSV (Semikolon, für LibreOffice und Excel)."""

import csv
from datetime import datetime

CSV_FIELDS = (
    ("SSID", lambda r: r.net.ssid), ("BSSID", lambda r: r.net.bssid.upper()), ("Hersteller", lambda r: r.net.vendor),
    ("Band (GHz)", lambda r: r.net.band.replace(".", ",")), ("Kanal", lambda r: r.net.channel),
    ("Frequenz (MHz)", lambda r: r.net.freq), ("Kanalbreite (MHz)", lambda r: r.net.width),
    ("Mitte (MHz)", lambda r: r.net.center), ("Signal (dBm)", lambda r: round(r.net.signal)),
    ("Signal geschätzt", lambda r: "ja" if r.net.signal_estimated else "nein"),
    ("Minimum (dBm)", lambda r: round(r.min)), ("Maximum (dBm)", lambda r: round(r.max)),
    ("Durchschnitt (dBm)", lambda r: str(round(r.avg, 1)).replace(".", ",")),
    ("Sicherheit", lambda r: r.net.security), ("Anmeldung", lambda r: r.net.auth),
    ("Verschlüsselung", lambda r: r.net.ciphers), ("PMF", lambda r: r.net.pmf), ("Standard", lambda r: r.net.standard),
    ("Max. Datenrate", lambda r: r.net.rate), ("Geräte", lambda r: "" if r.net.stations is None else r.net.stations),
    ("Auslastung (%)", lambda r: "" if r.net.utilization is None else r.net.utilization),
    ("Land", lambda r: r.net.country), ("WPS-Gerät", lambda r: r.net.wps_device), ("Modus", lambda r: r.net.mode),
    ("Verbunden", lambda r: "ja" if r.net.in_use else ""),
    ("Zuerst gesehen", lambda r: datetime.fromtimestamp(r.first_seen).isoformat(sep=" ", timespec="seconds")),
    ("Zuletzt gesehen", lambda r: datetime.fromtimestamp(r.last_seen).isoformat(sep=" ", timespec="seconds")),
)


def write_csv(path, recs):
    """CSV mit Semikolon und BOM – öffnet sich so direkt richtig in LibreOffice und Excel."""
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow([name for name, _ in CSV_FIELDS])
        for r in recs:
            w.writerow([get(r) for _, get in CSV_FIELDS])
