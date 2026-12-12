"""Reiter „Internet“: Verbindungsstatus, Live-Durchsatz, Adressen, Box-Infos."""

from datetime import datetime, timedelta

from gi.repository import Adw, Gtk

from ..fritzbox import DNS_STATE
from .. import dnsproviders, external

from ..util import (fmt_bits, fmt_bytes, fmt_duration, fmt_rate, de_num,
                    q_ds_power, q_us_power, q_errors, worst, QUALITY_TEXT)
from ..widgets import (Page, RateGraph, clear_box, group, info_row, legend, stat_tile,
                       status_card, tile_row, DOWN_COLOR, UP_COLOR)

ACCESS_TYPES = {
    "cable": "Kabel (DOCSIS)", "docsis": "Kabel (DOCSIS)", "dsl": "DSL",
    "fiber": "Glasfaser", "ethernet": "Ethernet / externes Modem", "lte": "Mobilfunk (LTE/5G)",
    "umts": "Mobilfunk",
}
STATUS = {"Connected": "Verbunden", "Connecting": "Verbindung wird aufgebaut",
          "Disconnected": "Getrennt", "Unconfigured": "Nicht eingerichtet",
          "PendingDisconnect": "Wird getrennt"}


def access_text(raw):
    low = (raw or "").lower()
    for k, v in ACCESS_TYPES.items():
        if k in low:
            return v
    return raw or "–"


def _yes(v, yes="Ja", no="Nein"):
    return "–" if v is None else (yes if v else no)


def dns_groups(c):
    """Gruppen „DNS-Server“ und „DNS over TLS“ für den Reiter Internet."""
    d = c.get("dns") or {}
    servers = d.get("servers") or []
    rows = []
    ordered = sorted(servers, key=lambda x: (not x.get("best"), x.get("version") or 9))
    for srv in ordered:
        dot = srv.get("dot")
        sub = []
        if srv.get("operator"):
            src = srv.get("operator_source", "")
            if src == "liste":
                sub.append(srv["operator"] + (f" ({srv['variant']})" if srv.get("variant") else ""))
            elif src == "reverse-dns-bekannt":
                sub.append(f"{srv['operator']} (laut Reverse-DNS: {srv.get('ptr')})")
            else:
                sub.append(f"Reverse-DNS: {srv['operator']}")
        else:
            sub.append("Betreiber unbekannt")
        if srv.get("version"):
            sub.append(f"IPv{srv['version']}")
        if dot is True:
            sub.append("verschlüsselt (DNS over TLS)")
        elif dot is False:
            sub.append("unverschlüsselt")
        else:
            sub.append("Verschlüsselung von der Box nicht gemeldet")
        state = DNS_STATE.get(srv.get("state", "").lower(), srv.get("state"))
        if state:
            sub.append(state)
        if srv.get("domains"):
            sub.append(f"nur für {srv['domains']}")
        icon = ("channel-secure-symbolic" if dot else
                "channel-insecure-symbolic" if dot is False else "network-server-symbolic")
        value = "DoT" if dot else ("Klartext" if dot is False else "")
        if srv.get("best"):
            value = (value + " · " if value else "") + "Standard"
        rows.append(info_row(srv["addr"], value, subtitle=" · ".join(sub),
                             css="success" if dot else ("accent" if srv.get("best") else "dim-label"),
                             icon=icon))
    if rows:
        desc = "Von der FRITZ!Box aktuell genutzt"
    else:  # Fallback: vom Anbieter per TR-064 gemeldete Server
        desc = "Vom Anbieter zugewiesen – die aktuell genutzten Server liefert die Box nicht"
        if c.get("dns4"):
            rows.append(info_row("IPv4", "\n".join(c["dns4"])))
        if c.get("dns6"):
            rows.append(info_row("IPv6", "\n".join(c["dns6"])))
    out = []
    if rows:
        out.append(group("DNS-Server", description=desc, rows=rows))

    if d.get("dot_enabled") is not None or d.get("dot_names"):
        on = d.get("dot_enabled")
        dot_rows = [info_row("Verschlüsselte Namensauflösung", _yes(on, "Eingeschaltet", "Ausgeschaltet"),
                             css="success" if on else None,
                             icon="channel-secure-symbolic" if on else "channel-insecure-symbolic")]
        names = d.get("dot_names") or []
        shown = [n + (f" ({dnsproviders.by_name(n)})" if dnsproviders.by_name(n) else "") for n in names]
        dot_rows.append(info_row("Auflösungsnamen der DoT-Server", "\n".join(shown) if shown else "–"))
        if d.get("dot_strict") is not None:
            dot_rows.append(info_row("Zertifikatsprüfung erzwingen", _yes(d["dot_strict"])))
        if d.get("dot_fallback") is not None:
            dot_rows.append(info_row("Rückgriff auf unverschlüsseltes DNS",
                                     _yes(d["dot_fallback"], "Erlaubt", "Nicht erlaubt"),
                                     css="warning" if (on and d["dot_fallback"]) else None))
        configured = d.get("configured") or []
        if configured:
            dot_rows.append(info_row("Eingestellte DNS-Server", "\n".join(configured),
                                     subtitle="unter Internet › Zugangsdaten › DNS-Server"))
        out.append(group("DNS over TLS (DoT)", rows=dot_rows))
    return out


class ConnectionPage(Page):
    def __init__(self):
        super().__init__(error_icon="network-offline-symbolic")
        self.conn = None
        self.docsis = None

        self.status_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.content.append(self.status_holder)

        # Live-Durchsatz (bleibt bestehen, wird alle 2 s gefüttert)
        self.t_down = stat_tile("Download jetzt", "–", icon="go-down-symbolic")
        self.t_up = stat_tile("Upload jetzt", "–", icon="go-up-symbolic")
        self.t_rx = stat_tile("Empfangen (Sitzung)", "–")
        self.t_tx = stat_tile("Gesendet (Sitzung)", "–")
        self.graph = RateGraph()
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"])
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=12,
                        margin_bottom=10, margin_start=8, margin_end=12)
        inner.append(self.graph)
        card.append(inner)
        live = group("Live-Durchsatz", suffix=legend([("Download", DOWN_COLOR), ("Upload", UP_COLOR)]))
        live.add(tile_row([self.t_down, self.t_up, self.t_rx, self.t_tx], 2, 4))
        spacer = Gtk.Box(height_request=12)
        live.add(spacer)
        live.add(card)
        self.content.append(live)

        self.details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        self.content.append(self.details)
        # „Aus Sicht des Internets“ – bleibt über Aktualisierungen hinweg bestehen
        self.external_enabled = False
        self.external = None
        self.on_external_toggle = None    # callback(bool)
        self.on_external_refresh = None   # callback()
        self.ext_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.docsis_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.content.append(self.docsis_holder)

    # ------------------------------------------------------------------
    def update(self, conn):
        self.conn = conn
        clear_box(self.status_holder)
        clear_box(self.details)
        c = conn
        online = c.get("status") == "Connected"
        since = ""
        if c.get("uptime"):
            start = datetime.now() - timedelta(seconds=c["uptime"])
            since = f"Online seit {fmt_duration(c['uptime'])} (seit {start:%d.%m.%Y, %H:%M} Uhr)"
        addr_hint = (f"IPv4 {c['ipv4']}" if c.get("ipv4")
                     else (f"IPv6 {c['ipv6']}" if c.get("ipv6") else ""))
        sub = " · ".join(x for x in (since, addr_hint) if x)
        self.status_holder.append(status_card(
            "fritz-internet-symbolic" if online else "network-offline-symbolic",
            f"{STATUS.get(c.get('status'), c.get('status') or 'Status unbekannt')} – "
            f"{access_text(c.get('access_type'))}",
            sub or None, "success" if online else "error"))

        line = [
            info_row("Zugangsart", access_text(c.get("access_type")), icon="fritz-docsis-symbolic"),
            info_row("Leitung", "Synchronisiert" if c.get("physical_status") == "Up"
                     else (c.get("physical_status") or "–"),
                     css="success" if c.get("physical_status") == "Up" else "warning"),
            info_row("Geschwindigkeit Download", fmt_bits(c.get("max_down")),
                     subtitle="bereitgestellte Datenrate", icon="go-down-symbolic"),
            info_row("Geschwindigkeit Upload", fmt_bits(c.get("max_up")),
                     subtitle="bereitgestellte Datenrate", icon="go-up-symbolic"),
            info_row("Verbindungsdauer", fmt_duration(c.get("uptime"))),
        ]
        if c.get("last_error") and c["last_error"] not in ("ERROR_NONE", ""):
            line.append(info_row("Letzter Verbindungsfehler", c["last_error"], css="warning"))
        self.details.append(group("Internetanschluss", rows=line))

        mode = c.get("ipv4_mode", "public" if c.get("ipv4") else "none")
        if mode == "public":
            addr = [info_row("Öffentliche IPv4-Adresse", c["ipv4"])]
        elif mode == "cgnat":
            addr = [info_row("IPv4-Adresse", c["ipv4"],
                             subtitle="nicht öffentlich – Adresse im Netz des Anbieters (Carrier-NAT)")]
        else:
            addr = [info_row("Öffentliche IPv4-Adresse", "Keine eigene",
                             subtitle="vermutlich DS-Lite: IPv4 läuft über einen Tunnel des Anbieters, "
                                      "erreichbar von außen ist nur IPv6")]
        if c.get("ipv6"):
            addr.append(info_row("IPv6-Adresse", c["ipv6"]))
        if c.get("ipv6_prefix"):
            addr.append(info_row("IPv6-Präfix", c["ipv6_prefix"]))
        self.details.append(group("Adressen", rows=addr))
        self.details.append(self.ext_holder)
        self._render_external()
        for g in dns_groups(c):
            self.details.append(g)

        box = [
            info_row("Modell", c.get("model")),
            info_row("FRITZ!OS", c.get("firmware")),
            info_row("Laufzeit seit Neustart", fmt_duration(c.get("box_uptime"))),
        ]
        if c.get("serial"):
            box.append(info_row("Seriennummer", c["serial"]))
        self.details.append(group("FRITZ!Box", rows=box))
        self._render_docsis()
        self.show_content()

    # ------------------------------------------------ Aus Sicht des Internets
    def set_external_enabled(self, on):
        self.external_enabled = on
        if not on:
            self.external = None
        self._render_external()

    def set_external(self, ext):
        self.external = ext
        self._render_external()

    def _render_external(self):
        clear_box(self.ext_holder)
        desc = ("Mit diesen Adressen kommt dieser Rechner bei Webseiten an. Dafür fragt die App "
                f"den Dienst {external.SERVICE} – er erfährt dabei deine Adressen.")
        switch = Adw.SwitchRow(title=f"Abfrage über {external.SERVICE}", active=self.external_enabled)
        switch.connect("notify::active",
                       lambda r, _p: self.on_external_toggle and self.on_external_toggle(r.get_active()))
        if not self.external_enabled:
            self.ext_holder.append(group("Aus Sicht des Internets", description=desc, rows=[switch]))
            return
        btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Erneut abfragen",
                         valign=Gtk.Align.CENTER)
        btn.add_css_class("flat")
        btn.connect("clicked", lambda *_: self.on_external_refresh and self.on_external_refresh())
        ext = self.external
        rows = []
        if ext is None:
            rows.append(info_row("Wird abgefragt …", ""))
        else:
            hints = external.describe(ext, self.conn)
            for v in (4, 6):
                key = f"ipv{v}"
                if ext.get(key):
                    rows.append(info_row(f"IPv{v}", ext[key], subtitle=hints.get(key)))
                else:
                    rows.append(info_row(f"IPv{v}", "–", css="dim-label",
                                         subtitle=ext.get("errors", {}).get(key, "nicht ermittelt")))
            desc += f" Abgefragt um {ext['time']:%H:%M:%S} Uhr."
        rows.append(switch)
        self.ext_holder.append(group("Aus Sicht des Internets", description=desc, rows=rows,
                                     suffix=btn))

    def set_docsis(self, docsis):
        self.docsis = docsis
        self._render_docsis()

    def _render_docsis(self):
        clear_box(self.docsis_holder)
        d = self.docsis
        if not d or not (d["ds"] or d["us"]):
            return
        ds, us = d["ds"], d["us"]

        def count(chs):
            parts = []
            for ver in ("3.0", "3.1"):
                n = sum(1 for c in chs if c["version"] == ver)
                if n:
                    parts.append(f"{n}× {ver}")
            return " + ".join(parts) or "–"

        dsp = [c["power"] for c in ds if c.get("power") is not None]
        usp = [c["power"] for c in us if c.get("power") is not None]
        nonc = sum(c.get("noncorr") or 0 for c in ds)
        q = worst(*(q_ds_power(p) for p in dsp), *(q_us_power(p) for p in usp), q_errors(nonc))
        rows = [
            info_row("Gesamtbewertung", QUALITY_TEXT.get(q, "–"), css=q,
                     subtitle="nach üblichen Richtwerten für Kabelanschlüsse"),
            info_row("Downstream-Kanäle", count(ds)),
            info_row("Upstream-Kanäle", count(us)),
        ]
        if dsp:
            rows.append(info_row("Downstream-Pegel", f"{de_num(min(dsp))} … {de_num(max(dsp))} dBmV",
                                 css=worst(*(q_ds_power(p) for p in dsp))))
        if usp:
            rows.append(info_row("Upstream-Pegel", f"{de_num(min(usp))} … {de_num(max(usp))} dBmV",
                                 css=worst(*(q_us_power(p) for p in usp))))
        rows.append(info_row("Nicht korrigierbare Fehler", f"{nonc:,}".replace(",", "."),
                             css=q_errors(nonc)))
        self.docsis_holder.append(group("DOCSIS-Kurzübersicht",
                                        description="Details im Reiter „DOCSIS“", rows=rows))

    # ------------------------------------------------------------------
    def push_rates(self, r):
        rx_bits, tx_bits = (r.get("rx_rate") or 0) * 8, (r.get("tx_rate") or 0) * 8
        self.graph.push(rx_bits, tx_bits)
        self.t_down.value_label.set_label(fmt_rate(r.get("rx_rate")))
        self.t_up.value_label.set_label(fmt_rate(r.get("tx_rate")))
        self.t_rx.value_label.set_label(fmt_bytes(r.get("rx_total")))
        self.t_tx.value_label.set_label(fmt_bytes(r.get("tx_total")))
