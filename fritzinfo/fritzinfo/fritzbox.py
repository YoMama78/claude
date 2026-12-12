"""Zugriff auf die FRITZ!Box.

Zwei Schnittstellen werden kombiniert:

* TR-064 (SOAP, Port 49000, Digest-Auth) – offizielle AVM-Schnittstelle für
  Verbindungsdaten, Geräte (Hosts), WLAN und das Ereignisprotokoll.
* Die Weboberfläche (login_sid.lua + data.lua) – für Daten, die es nur dort
  gibt: DOCSIS-Kanalinformationen (page=docInfo) und den Onlinezähler
  (page=netCnt). Ereignisse werden bevorzugt hier geholt, weil sie dort
  Kategorien haben.

Nur Python-Standardbibliothek, damit keine Zusatzpakete nötig sind.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from xml.sax.saxutils import escape

from . import dnsproviders

TR064_PORT = 49000
DSLFORUM = "urn:dslforum-org:service:"
EMPTY_SID = "0" * 16
WEB_TIMEOUT = 45  # Seiten der Weboberfläche (z. B. Onlinezähler) brauchen teils lange


class FritzError(Exception):
    """Allgemeiner Fehler bei der Kommunikation mit der FRITZ!Box."""


class FritzTimeout(FritzError):
    """Die Box hat nicht rechtzeitig geantwortet."""


class AuthError(FritzError):
    """Anmeldung fehlgeschlagen oder fehlende Berechtigung."""


class NotSupported(FritzError):
    """Dienst/Aktion gibt es auf dieser Box bzw. diesem FRITZ!OS nicht."""


def _tag(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _int(v, default=0) -> int:
    try:
        return int(float(str(v).strip().replace(",", ".")))
    except (TypeError, ValueError):
        return default


def _float(v):
    if v is None:
        return None
    try:
        return float(str(v).strip().replace(",", "."))
    except ValueError:
        m = re.search(r"-?\d+(?:[.,]\d+)?", str(v))
        return float(m.group(0).replace(",", ".")) if m else None


def _items(xml_text: str) -> list[dict]:
    """<List><Item><A>1</A>…</Item>…</List> -> Liste von Dicts."""
    root = ET.fromstring(xml_text)
    out = []
    for item in root.iter():
        if _tag(item) == "Item":
            out.append({_tag(c): (c.text or "").strip() for c in item})
    return out


class FritzBox:
    def __init__(self, host: str, user: str, password: str, timeout: float = 10):
        host = (host or "fritz.box").strip()
        host = re.sub(r"^https?://", "", host).rstrip("/")
        self.host = host
        self.user = (user or "").strip()
        self.password = password or ""
        self.timeout = timeout
        self._local = threading.local()
        self._services: dict[str, tuple[str, str]] | None = None
        self._svc_lock = threading.Lock()
        self._sid: str | None = None
        self._sid_lock = threading.Lock()
        self._rate_sample = None
        # Die Weboberfläche verträgt parallele Anfragen schlecht -> nacheinander.
        self._web_lock = threading.Lock()
        self.raw: dict[str, object] = {}  # letzte Rohdaten je Bereich (Diagnose)

    # ------------------------------------------------------------------ HTTP
    @property
    def web_base(self) -> str:
        return f"http://{self.host}"

    @property
    def tr64_base(self) -> str:
        # „fritz.box:8080“ -> nur den Hostnamen für TR-064 verwenden
        host = self.host
        if host.startswith("["):
            host = host[: host.index("]") + 1]
        elif host.count(":") == 1:
            host = host.split(":")[0]
        return f"http://{host}:{TR064_PORT}"

    def _opener(self):
        op = getattr(self._local, "opener", None)
        if op is None or getattr(self._local, "user", None) != (self.user, self.password):
            mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
            mgr.add_password(None, self.tr64_base, self.user, self.password)
            op = urllib.request.build_opener(
                urllib.request.ProxyHandler({}),  # LAN-Gerät: nie über Proxy
                urllib.request.HTTPDigestAuthHandler(mgr),
            )
            self._local.opener = op
            self._local.user = (self.user, self.password)
        return op

    def _request(self, url: str, data: bytes | None = None, headers=None, timeout=None) -> str:
        req = urllib.request.Request(url, data=data, headers=headers or {})
        timeout = timeout or self.timeout
        try:
            with self._opener().open(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace") if e.fp else ""
            if e.code == 401:
                raise AuthError("Benutzername oder Passwort ist falsch.") from None
            if e.code == 500 and "UPnPError" in body:
                code = re.search(r"<errorCode>(\d+)</errorCode>", body)
                desc = re.search(r"<errorDescription>([^<]*)</errorDescription>", body)
                code = int(code.group(1)) if code else 0
                desc = desc.group(1) if desc else "Unbekannter Fehler"
                if code in (401, 602):
                    raise NotSupported(f"Aktion nicht verfügbar ({desc})") from None
                if code == 606:
                    raise AuthError("Dem Benutzer fehlt die nötige Berechtigung "
                                    "(„FRITZ!Box Einstellungen“).") from None
                raise FritzError(f"TR-064-Fehler {code}: {desc}") from None
            raise FritzError(f"HTTP-Fehler {e.code} bei {url}") from None
        except urllib.error.URLError as e:
            if isinstance(e.reason, TimeoutError):
                raise FritzTimeout(f"Keine Antwort von „{self.host}“ innerhalb von {timeout:.0f} s.") from None
            raise FritzError(f"FRITZ!Box unter „{self.host}“ nicht erreichbar: {e.reason}") from None
        except TimeoutError:
            raise FritzTimeout(f"Keine Antwort von „{self.host}“ innerhalb von {timeout:.0f} s.") from None
        except OSError as e:
            raise FritzError(f"Keine Antwort von „{self.host}“: {e}") from None

    # --------------------------------------------------------------- TR-064
    def _load_services(self):
        with self._svc_lock:
            if self._services is not None:
                return self._services
            services = {}
            for desc in ("tr64desc.xml", "igddesc.xml"):
                try:
                    xml = self._request(f"{self.tr64_base}/{desc}")
                except NotSupported:
                    continue
                except FritzError:
                    if desc == "tr64desc.xml":
                        raise FritzError(
                            f"TR-064 unter {self.tr64_base} nicht erreichbar. Ist "
                            "„Zugriff für Anwendungen zulassen“ (Heimnetz › Netzwerk › "
                            "Netzwerkeinstellungen) aktiviert?") from None
                    continue
                root = ET.fromstring(xml)
                for svc in root.iter():
                    if _tag(svc) != "service":
                        continue
                    fields = {_tag(c): (c.text or "").strip() for c in svc}
                    st, cu = fields.get("serviceType"), fields.get("controlURL")
                    if st and cu and st not in services:
                        services[st] = (self.tr64_base, cu)
            self._services = services
            return services

    def _service_type(self, service: str) -> str:
        return service if service.startswith("urn:") else DSLFORUM + service

    def has(self, service: str) -> bool:
        return self._service_type(service) in self._load_services()

    def call(self, service: str, action: str, **args) -> dict:
        st = self._service_type(service)
        svc = self._load_services().get(st)
        if svc is None:
            raise NotSupported(f"Dienst {service} nicht vorhanden")
        base, control = svc
        arg_xml = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in args.items())
        body = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
            f'<u:{action} xmlns:u="{st}">{arg_xml}</u:{action}>'
            "</s:Body></s:Envelope>"
        ).encode()
        headers = {
            "Content-Type": 'text/xml; charset="utf-8"',
            "SOAPAction": f'"{st}#{action}"',
        }
        xml = self._request(base + control, body, headers)
        root = ET.fromstring(xml)
        for el in root.iter():
            if _tag(el) == f"{action}Response":
                return {_tag(c): (c.text or "").strip() for c in el}
        return {}

    def _try(self, service, action, **args) -> dict:
        try:
            return self.call(service, action, **args)
        except NotSupported:
            return {}

    # ------------------------------------------------------------ Web-Login
    def _http(self, url: str, form: dict | None = None, timeout=None) -> str:
        data = urllib.parse.urlencode(form).encode() if form is not None else None
        headers = {"Content-Type": "application/x-www-form-urlencoded"} if form else {}
        return self._request(url, data, headers, timeout=timeout)

    def users(self) -> list[tuple[str, bool]]:
        root = ET.fromstring(self._http(f"{self.web_base}/login_sid.lua?version=2"))
        return [((u.text or "").strip(), u.get("last") == "1") for u in root.iter("User")]

    def _challenge_response(self, challenge: str) -> str:
        if challenge.startswith("2$"):
            _, it1, salt1, it2, salt2 = challenge.split("$")
            h1 = hashlib.pbkdf2_hmac("sha256", self.password.encode(), bytes.fromhex(salt1), int(it1))
            h2 = hashlib.pbkdf2_hmac("sha256", h1, bytes.fromhex(salt2), int(it2))
            return f"{salt2}${h2.hex()}"
        text = f"{challenge}-{self.password}"
        text = "".join(c if ord(c) < 256 else "." for c in text)
        return f"{challenge}-{hashlib.md5(text.encode('utf-16-le')).hexdigest()}"

    def _login(self) -> str:
        root = ET.fromstring(self._http(f"{self.web_base}/login_sid.lua?version=2"))
        block = _int(root.findtext("BlockTime"))
        if block > 0:
            if block > 15:
                raise AuthError(f"Anmeldung nach Fehlversuchen für {block} Sekunden gesperrt.")
            time.sleep(block)
            root = ET.fromstring(self._http(f"{self.web_base}/login_sid.lua?version=2"))
        if not self.user:
            users = [(u.text or "").strip() for u in root.iter("User")]
            last = [(u.text or "").strip() for u in root.iter("User") if u.get("last") == "1"]
            self.user = (last or users or [""])[0]
        challenge = root.findtext("Challenge") or ""
        root = ET.fromstring(self._http(
            f"{self.web_base}/login_sid.lua?version=2",
            {"username": self.user, "response": self._challenge_response(challenge)},
        ))
        sid = root.findtext("SID") or EMPTY_SID
        if sid == EMPTY_SID:
            raise AuthError("Anmeldung an der Weboberfläche fehlgeschlagen – "
                            "Benutzername oder Passwort prüfen.")
        return sid

    def _session(self, renew=False) -> str:
        with self._sid_lock:
            if renew or not self._sid:
                self._sid = self._login()
            return self._sid

    def data_lua(self, page: str, **params) -> dict:
        """Seite der Weboberfläche als JSON. Anfragen laufen nacheinander, bei
        Zeitüberschreitung wird einmal wiederholt, bei abgelaufener Sitzung neu angemeldet."""
        with self._web_lock:
            last_err = None
            renew = timeouts = 0
            for _attempt in range(4):
                sid = self._session(renew=renew > 0)
                form = {"xhr": "1", "sid": sid, "lang": "de", "page": page,
                        "xhrId": "all", "no_sidrenew": ""}
                form.update({k: str(v) for k, v in params.items()})
                try:
                    text = self._http(f"{self.web_base}/data.lua", form, timeout=WEB_TIMEOUT)
                except FritzTimeout as e:
                    timeouts += 1
                    last_err = e
                    if timeouts > 1:
                        raise FritzTimeout(f"{e} (Seite „{page}“, zweimal versucht)") from None
                    continue
                try:
                    js = json.loads(text)
                except ValueError:  # HTML-Loginseite = Sitzung abgelaufen, oder Seite umgebaut
                    snippet = text.strip()[:2000]
                    self.raw.setdefault("Antworten ohne JSON", {})[page] = snippet or "(leere Antwort)"
                    last_err = "leere Antwort" if not snippet else "HTML statt JSON"
                    renew += 1
                    if renew > 1:
                        break
                    continue
                if isinstance(js, dict):
                    return js
        raise FritzError(f"Die Weboberfläche lieferte für „{page}“ keine Daten ({last_err}).")

    def query_lua(self, paths: dict) -> dict:
        """ctlmgr-Werte über /query.lua (alte, aber weiter unterstützte Schnittstelle;
        nutzt auch fritzconnection, z. B. für CPU-Temperaturen)."""
        with self._web_lock:
            for attempt in range(2):
                sid = self._session(renew=attempt > 0)
                params = {"sid": sid, **paths}
                text = self._request(f"{self.web_base}/query.lua?{urllib.parse.urlencode(params)}",
                                     timeout=WEB_TIMEOUT)
                try:
                    return json.loads(text)
                except ValueError:
                    continue
        raise FritzError("query.lua lieferte kein JSON")

    def _usage_query_lua(self) -> dict:
        fields = ("BytesSentHigh", "BytesSentLow", "BytesReceivedHigh", "BytesReceivedLow",
                  "PhyConnTimeOutgoing", "OutgoingCalls")
        paths = {f"{per}_{f}": f"inetstat:status/{per}/{f}"
                 for per, _ in PERIODS for f in fields}
        js = self.query_lua(paths)
        data = {}
        for per, _ in PERIODS:
            d = {f: js.get(f"{per}_{f}", "") for f in fields}
            if not any(str(d[f]).strip() for f in fields[:4]):
                continue
            secs = _int(d["PhyConnTimeOutgoing"], None)
            data[per] = {
                "BytesSentHigh": d["BytesSentHigh"], "BytesSentLow": d["BytesSentLow"],
                "BytesReceivedHigh": d["BytesReceivedHigh"], "BytesReceivedLow": d["BytesReceivedLow"],
                "OnlineTime": None if secs is None else secs // 60,   # Minuten
                "Connections": d["OutgoingCalls"],
            }
        return {"js": js, "data": data}

    def rest_get(self, path: str):
        """REST-Schnittstelle der neuen Weboberfläche (FRITZ!OS 8, /api/v0/…)."""
        with self._web_lock:
            for attempt in range(2):
                sid = self._session(renew=attempt > 0)
                try:
                    text = self._request(f"{self.web_base}/api/v0/{path.lstrip('/')}",
                                         headers={"AUTHORIZATION": f"AVM-SID {sid}",
                                                  "Accept": "application/json"},
                                         timeout=WEB_TIMEOUT)
                except AuthError:
                    if attempt == 0:
                        continue
                    raise
                try:
                    return json.loads(text)
                except ValueError:
                    raise FritzError(f"/api/v0/{path} lieferte kein JSON") from None
        raise FritzError(f"/api/v0/{path}: Anmeldung abgelehnt")

    # -------------------------------------------------------------- Ablauf
    def connect(self):
        """Prüft Erreichbarkeit und Zugangsdaten (wird beim Verbinden aufgerufen)."""
        if not self.user:
            try:
                users = self.users()
                last = [u for u, is_last in users if is_last]
                self.user = (last or [u for u, _ in users] or [""])[0]
                self._local.opener = None
            except (FritzError, ET.ParseError):
                pass
        self._load_services()
        info = self.call("DeviceInfo:1", "GetInfo")
        return info.get("NewModelName", "FRITZ!Box")

    def _conn_service(self) -> str:
        for svc in ("WANIPConnection:1", "WANPPPConnection:1"):
            if self.has(svc):
                return svc
        raise NotSupported("Keine WAN-Verbindung gefunden")

    # ------------------------------------------------------- Verbindungsdaten
    def get_connection(self) -> dict:
        dev = self.call("DeviceInfo:1", "GetInfo")
        link = self._try("WANCommonInterfaceConfig:1", "GetCommonLinkProperties")
        out = {
            "model": dev.get("NewModelName", ""),
            "firmware": dev.get("NewSoftwareVersion", ""),
            "hardware": dev.get("NewHardwareVersion", ""),
            "serial": dev.get("NewSerialNumber", ""),
            "box_uptime": _int(dev.get("NewUpTime")),
            "access_type": link.get("NewWANAccessType", ""),
            "physical_status": link.get("NewPhysicalLinkStatus", ""),
            "max_down": _int(link.get("NewLayer1DownstreamMaxBitRate")),  # bit/s
            "max_up": _int(link.get("NewLayer1UpstreamMaxBitRate")),
        }
        try:
            conn = self._conn_service()
        except NotSupported:
            conn = None
        if conn:
            st = self._try(conn, "GetStatusInfo")
            out["status"] = st.get("NewConnectionStatus", "")
            out["uptime"] = _int(st.get("NewUptime"))
            out["last_error"] = st.get("NewLastConnectionError", "")
            out["ipv4"] = self._try(conn, "GetExternalIPAddress").get("NewExternalIPAddress", "")
            v6 = self._try(conn, "X_AVM_DE_GetExternalIPv6Address")
            if v6.get("NewExternalIPv6Address"):
                out["ipv6"] = v6["NewExternalIPv6Address"]
            pfx = self._try(conn, "X_AVM_DE_GetIPv6Prefix")
            if pfx.get("NewIPv6Prefix"):
                out["ipv6_prefix"] = f"{pfx['NewIPv6Prefix']}/{pfx.get('NewPrefixLength', '')}"
            dns = self._try(conn, "X_AVM_DE_GetDNSServer")
            out["dns4"] = [v for k, v in sorted(dns.items()) if v and "DNS" in k]
            dns6 = self._try(conn, "X_AVM_DE_GetIPv6DNSServer")
            out["dns6"] = [v for k, v in sorted(dns6.items()) if v and "DNS" in k]
            normalize_addresses(out)
        try:
            out["dns"] = self.get_dns()
        except AuthError:
            raise
        except FritzError as e:
            out["dns"] = {"error": str(e)}
        self.raw["Verbindung"] = out
        return out

    def get_dns(self) -> dict:
        """Aktuell genutzte DNS-Server und DNS over TLS über query.lua (ctlmgr-Module
        dnsserver, dnscfg, ipv6). Nicht dokumentiert, daher tolerant ausgewertet."""
        js = self.query_lua({
            "servers": "dnsserver:status/dnsserver/list(addr,domains,dot,state)",
            "dot_enabled": "dnscfg:settings/dns_over_tls_enabled",
            "dot_fqdns": "dnscfg:settings/dns_over_tls_fqdns",
            "dot_strict": "dnscfg:settings/dns_over_tls_strict",
            "dot_fallback": "dnscfg:settings/dns_over_tls_udp_fallback",
            "v4_first": "dnscfg:settings/ipv4_firstdns",
            "v4_second": "dnscfg:settings/ipv4_seconddns",
            "v6_first": "ipv6:settings/first_dns",
            "v6_second": "ipv6:settings/second_dns",
        })
        self.raw["DNS"] = js
        result = parse_dns(js)
        # FRITZ!OS 8.25 lässt das Feld „dot“ leer. Die Weboberfläche kennt die
        # Kennzeichnung aber (Online-Monitor) – passende Seiten durchsuchen.
        if any(srv["dot"] is None for srv in result["servers"]):
            flags = self._dns_dot_flags()
            for srv in result["servers"]:
                if srv["dot"] is None and srv["addr"].lower() in flags:
                    srv["dot"] = flags[srv["addr"].lower()]
                    srv["dot_source"] = "weboberfläche"
        apply_dot_duplicates(result)
        # Betreiber: bekannte Anbieter aus der Liste, sonst Reverse-DNS (gecacht)
        if not hasattr(self, "_ptr_cache"):
            self._ptr_cache = {}
        dnsproviders.annotate(result["servers"], self._ptr_cache)
        return result

    def _dns_dot_flags(self) -> dict:
        """addr -> True/False aus Seiten der Weboberfläche, sofern dort vorhanden."""
        tried = getattr(self, "_dns_probe", None)
        if tried is None:
            tried = self._dns_probe = {}
        flags, log = {}, {}
        for name, fetch in (("data.lua?page=netMoni", lambda: self.data_lua("netMoni")),
                            ("data.lua?page=dnsSrv", lambda: self.data_lua("dnsSrv"))):
            if tried.get(name) is False:   # in dieser Sitzung schon ohne Ergebnis
                continue
            try:
                js = fetch()
            except AuthError:
                raise
            except FritzError as e:
                log[name] = str(e)
                tried[name] = False
                continue
            found = find_dot_flags(js)
            log[name] = {"gefunden": found} if found else {"antwort": _shorten(js)}
            tried[name] = bool(found)
            for addr, flag in found.items():
                flags.setdefault(addr, flag)
        if log:
            self.raw["DNS-Quellen"] = log
        return flags

    def get_rates(self) -> dict:
        """Aktueller Durchsatz in Byte/s und Summen seit Verbindungsaufbau."""
        igd = "urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1"
        if self.has(igd):
            try:
                a = self.call(igd, "GetAddonInfos")
                return {
                    "rx_rate": _int(a.get("NewByteReceiveRate")),
                    "tx_rate": _int(a.get("NewByteSendRate")),
                    "rx_total": _int(a.get("NewX_AVM_DE_TotalBytesReceived64")
                                     or a.get("NewTotalBytesReceived")),
                    "tx_total": _int(a.get("NewX_AVM_DE_TotalBytesSent64")
                                     or a.get("NewTotalBytesSent")),
                }
            except FritzError:
                pass
        # Fallback: Zähler über TR-064 und Rate selbst aus der Differenz bilden.
        rx = _int(self._try("WANCommonInterfaceConfig:1", "GetTotalBytesReceived")
                  .get("NewTotalBytesReceived"))
        tx = _int(self._try("WANCommonInterfaceConfig:1", "GetTotalBytesSent")
                  .get("NewTotalBytesSent"))
        now = time.monotonic()
        rx_rate = tx_rate = 0
        if self._rate_sample:
            t0, rx0, tx0 = self._rate_sample
            dt = max(now - t0, 0.001)
            rx_rate = ((rx - rx0) % 2**32) / dt
            tx_rate = ((tx - tx0) % 2**32) / dt
        self._rate_sample = (now, rx, tx)
        return {"rx_rate": rx_rate, "tx_rate": tx_rate, "rx_total": rx, "tx_total": tx}

    # ------------------------------------------------------------- DOCSIS
    def get_docsis(self) -> dict:
        js = self.data_lua("docInfo")
        self.raw["DOCSIS"] = js
        return parse_docsis(js.get("data", js))

    # ------------------------------------------------------------- Geräte
    def get_hosts(self) -> dict:
        hosts: list[dict] = []
        try:
            path = self.call("Hosts:1", "X_AVM-DE_GetHostListPath")["NewX_AVM-DE_HostListPath"]
            hosts = _items(self._request(self.tr64_base + path))
        except (NotSupported, KeyError):
            n = _int(self.call("Hosts:1", "GetHostNumberOfEntries").get("NewHostNumberOfEntries"))
            for i in range(n):
                e = self.call("Hosts:1", "GetGenericHostEntry", NewIndex=i)
                hosts.append({k.removeprefix("New"): v for k, v in e.items()})

        # WLAN: Zuordnung Gerät -> Funknetz pro WLANConfiguration über
        # GetTotalAssociations/GetGenericAssociatedDeviceInfo (wie fritzconnection).
        # Die Geräteliste (X_AVM-DE_GetWLANDeviceListPath) enthält bei neueren FRITZ!OS
        # alle WLAN-Geräte, egal über welchen Dienst man sie abruft – sie liefert daher
        # nur Zusatzwerte, nicht die Zuordnung.
        wlans, assoc, details, list_loaded = [], {}, {}, False
        for idx in range(1, 5):
            svc = f"WLANConfiguration:{idx}"
            if not self.has(svc):
                continue
            info = self._try(svc, "GetInfo")
            band = _wlan_band(info, idx)
            if not list_loaded:
                list_loaded = True
                try:
                    p = self.call(svc, "X_AVM-DE_GetWLANDeviceListPath")["NewX_AVM-DE_WLANDeviceListPath"]
                    for d in _items(self._request(self.tr64_base + p)):
                        mac = _pick(d, "AssociatedDeviceMACAddress", "MACAddress").upper()
                        if mac:
                            details[mac] = d
                except (KeyError, FritzError, ET.ParseError):
                    pass
            members = []
            total = _int(self._try(svc, "GetTotalAssociations").get("NewTotalAssociations"))
            for i in range(min(total, 128)):
                try:
                    d = self.call(svc, "GetGenericAssociatedDeviceInfo", NewAssociatedDeviceIndex=i)
                except FritzError:
                    break
                members.append({k.removeprefix("New"): v for k, v in d.items()})
            for d in members:
                mac = _pick(d, "AssociatedDeviceMACAddress", "MACAddress").upper()
                if not mac:
                    continue
                m = {**details.get(mac, {}), **{k: v for k, v in d.items() if v not in ("", None)}}
                assoc[mac] = _wlan_device(m, _item_band(m) or band, info.get("NewSSID", ""))
            wlans.append({
                "index": idx, "ssid": info.get("NewSSID", ""), "band": band,
                "enabled": info.get("NewEnable") == "1", "status": info.get("NewStatus", ""),
                "channel": info.get("NewChannel", ""), "standard": info.get("NewStandard", ""),
                "clients": len(members),
            })
        # Fallback: Box kennt GetGenericAssociatedDeviceInfo nicht -> nur Geräteliste,
        # ohne sichere Zuordnung zum Funknetz.
        for mac, d in details.items():
            if mac not in assoc:
                assoc[mac] = _wlan_device(d, _item_band(d), "")

        out = []
        for h in hosts:
            mac = (h.get("MACAddress") or "").upper()
            iface = h.get("InterfaceType", "")
            dev = {
                "name": h.get("X_AVM-DE_FriendlyName") or h.get("HostName") or mac or "Unbekannt",
                "ip": h.get("IPAddress", ""), "mac": mac,
                "active": h.get("Active") == "1",
                "iface": iface,
                "kind": "wlan" if ("802.11" in iface or mac in assoc) else "lan",
                "port": _int(h.get("X_AVM-DE_Port"), None),
                "speed": _int(h.get("X_AVM-DE_Speed"), None),
                "guest": h.get("X_AVM-DE_Guest") == "1",
                "wan_access": h.get("X_AVM-DE_WANAccess", ""),
                "update": h.get("X_AVM-DE_UpdateAvailable") == "1",
                "source": h.get("AddressSource", ""),
            }
            dev.update(assoc.get(mac, {}))
            out.append(dev)
        self.raw["Geräte"] = {"hosts": hosts, "wlan": wlans}
        return {"hosts": out, "wlans": wlans}

    # ---------------------------------------------------------- Ereignisse
    def get_events(self) -> list[dict]:
        # 1. TR-064 X_AVM-DE_GetDeviceLogPath: offiziell, strukturiert mit Gruppe und ID
        #    (so macht es auch fritzconnection).
        try:
            path = self.call("DeviceInfo:1", "X_AVM-DE_GetDeviceLogPath")["NewDeviceLogPath"]
            xml = self._request(self.tr64_base + path)
            events = parse_log_xml(xml)
            if events:
                self.raw["Ereignisse"] = {"quelle": "TR-064 DeviceLogPath", "anzahl": len(events),
                                          "beispiel": xml[:1500]}
                return events
        except (NotSupported, KeyError, ET.ParseError):
            pass
        except AuthError:
            raise
        except FritzError:
            pass
        # 2. Weboberfläche, 3. TR-064 GetDeviceLog (Text ohne Kategorien)
        try:
            js = self.data_lua("log", filter="all")
            self.raw["Ereignisse"] = js
            events = parse_log(js.get("data", js))
            if events:
                return events
        except AuthError:
            raise
        except FritzError:
            pass
        r = self.call("DeviceInfo:1", "GetDeviceLog")
        self.raw["Ereignisse"] = r
        return parse_plain_log(r.get("NewDeviceLog", ""))

    # ------------------------------------------------------------- System
    def get_system(self) -> dict:
        """Hardware-Werte über query.lua (ctlmgr-Modul „cpu“). Die Werte sind Verläufe
        als Kommaliste, der erste Wert ist der aktuellste."""
        keys = {"temp": "cpu:status/StatTemperature", "cpu": "cpu:status/StatCPU",
                "freq": "cpu:status/StatCPUFrequency", "interval": "cpu:status/StatCurrentInterval",
                "ram_free": "cpu:status/StatRAMPhysFree", "ram_cache": "cpu:status/StatRAMCacheUsed",
                "ram_used": "cpu:status/StatRAMStrictlyUsed"}
        js = self.query_lua(keys)
        out = {k: _series(js.get(k)) for k in keys if k != "interval"}
        out["interval"] = _int(js.get("interval"), None)
        out["storage"] = self._storage()
        self.raw["System"] = {"query.lua": js, "speicher": out["storage"],
                              "speicher_versuche": getattr(self, "_storage_log", {})}
        if not any(out[k] for k in ("temp", "cpu", "ram_used", "ram_free")) and not out["storage"]:
            raise NotSupported("Die FRITZ!Box liefert über query.lua keine Hardware-Werte.")
        return out

    def nas_browse(self, path="/") -> dict:
        """FRITZ!NAS-Schnittstelle (/nas/api/data.lua, c=files&a=browse) – liefert
        u. a. diskInfo {used, total, free} in Byte."""
        with self._web_lock:
            for attempt in range(2):
                sid = self._session(renew=attempt > 0)
                text = self._http(f"{self.web_base}/nas/api/data.lua",
                                  {"sid": sid, "c": "files", "a": "browse", "path": path,
                                   "limit": "100", "sorting": "+filename"}, timeout=WEB_TIMEOUT)
                try:
                    js = json.loads(text)
                except ValueError:
                    continue
                err = js.get("error") if isinstance(js, dict) else None
                if err and str(err.get("code", "")) == "5" and attempt == 0:  # keine Sitzung
                    continue
                if err:
                    raise FritzError(f"FRITZ!NAS: {err.get('message') or err}")
                return js
        raise FritzError("FRITZ!NAS lieferte keine gültige Antwort – hat der Benutzer das Recht "
                         "„Zugang zu NAS-Inhalten“?")

    def _storage(self) -> list[dict]:
        out, log = [], {}

        def disk(info, name, kind):
            if not isinstance(info, dict):
                return
            total, used, free = (_int(info.get(k), None) for k in ("total", "used", "free"))
            if used is None and total is not None and free is not None:
                used = total - free
            if free is None and total is not None and used is not None:
                free = total - used
            if total and not any(o["total"] == total and o["used"] == used for o in out):
                out.append({"name": name, "type": kind, "total": total, "used": used, "free": free})

        # 1. FRITZ!NAS (funktioniert auch mit FRITZ!OS 8)
        try:
            root = self.nas_browse("/")
            log["nas /"] = {"diskInfo": root.get("diskInfo"),
                            "ordner": [(d.get("path"), d.get("storageType"))
                                       for d in root.get("directories", [])]}
            dirs = root.get("directories") or []
            kinds = {d.get("storageType") for d in dirs}
            internal = "internal_storage" in kinds or not dirs
            disk(root.get("diskInfo"), "Interner Speicher" if internal else "FRITZ!NAS",
                 "FRITZ!Box" if internal else "")
            for d in dirs:
                st = d.get("storageType") or ""
                if st and st != "internal_storage":
                    try:
                        sub = self.nas_browse(d.get("path") or "/")
                    except FritzError as e:
                        log[f"nas {d.get('path')}"] = str(e)
                        continue
                    log[f"nas {d.get('path')}"] = {"diskInfo": sub.get("diskInfo")}
                    disk(sub.get("diskInfo"), d.get("filename") or d.get("path"),
                         STORAGE_TYPES.get(st, st))
        except FritzError as e:
            log["nas /"] = str(e)
        # 2. ältere FRITZ!OS: ctlmgr über query.lua
        if not out:
            fields = ("name", "type", "capacity", "size", "free", "usedspace", "used", "usable")
            try:
                js = self.query_lua({"parts": "ctlusb:settings/storage-part/list(%s)" % ",".join(fields)})
                log["query.lua ctlusb"] = js
                for p in js.get("parts") if isinstance(js.get("parts"), list) else []:
                    if isinstance(p, dict):
                        disk({"total": _pick(p, "capacity", "size"), "free": p.get("free"),
                              "used": _pick(p, "usedspace", "used")},
                             p.get("name") or "Speicher", p.get("type", ""))
            except FritzError as e:
                log["query.lua ctlusb"] = str(e)
        self._storage_log = log
        return out

    # --------------------------------------------------------- Onlinezähler
    def get_usage(self) -> dict:
        """Onlinezähler. Bis FRITZ!OS 8.2x über data.lua (page=netCnt); neuere Versionen
        laden ihn über /api/v0 – dafür werden bekannte Kandidaten der Reihe nach probiert."""
        tried = {}
        try:
            q = self._usage_query_lua()
            tried["query.lua inetstat:status"] = q["js"]
            result = parse_netcnt(q["data"])
            if result["periods"]:
                result["source"] = "query.lua"
                self.raw["Verbrauch"] = tried
                return result
        except AuthError:
            raise
        except FritzError as e:
            tried["query.lua inetstat:status"] = str(e)
        try:
            js = self.data_lua("netCnt")
            result = parse_netcnt(js.get("data", js))
            tried["data.lua?page=netCnt"] = js
            if result["periods"]:
                self.raw["Verbrauch"] = tried
                return result
        except AuthError:
            raise
        except FritzError as e:
            tried["data.lua?page=netCnt"] = str(e)
        for path in REST_USAGE_PATHS:
            try:
                js = self.rest_get(path)
            except FritzError as e:
                tried[f"/api/v0/{path}"] = str(e)
                continue
            tried[f"/api/v0/{path}"] = js
            result = parse_netcnt(js)
            if result["periods"]:
                result["source"] = f"/api/v0/{path}"
                self.raw["Verbrauch"] = tried
                return result
        self.raw["Verbrauch"] = tried
        raise NotSupported(
            "Dein FRITZ!OS liefert den Onlinezähler nicht mehr über die bisher bekannten "
            "Schnittstellen (FRITZ!OS 8.25 hat das umgestellt). Das Datenvolumen der laufenden "
            "Verbindung unten funktioniert weiterhin. Details: Menü › Rohdaten anzeigen.")


# ====================================================================== Parser
def _ip(value):
    try:
        return ipaddress.ip_address(str(value).strip().split("%")[0])
    except ValueError:
        return None


def _flag(v):
    v = str(v if v is not None else "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    return None


def _shorten(obj, depth=0):
    """Rohdaten für die Diagnose kürzen (große Listen/Strings)."""
    if depth > 6:
        return "…"
    if isinstance(obj, dict):
        return {k: _shorten(v, depth + 1) for k, v in list(obj.items())[:60]}
    if isinstance(obj, list):
        return [_shorten(v, depth + 1) for v in obj[:25]]
    if isinstance(obj, str) and len(obj) > 300:
        return obj[:300] + "…"
    return obj


_DOT_WORDS = ("dot", "tls", "verschlüssel", "encrypt")


def find_dot_flags(obj) -> dict:
    """Durchsucht beliebiges JSON nach Einträgen mit IP-Adresse und DoT-Kennzeichen."""
    out = {}

    def visit(o):
        if isinstance(o, dict):
            addrs = list(dict.fromkeys(v.lower() for v in o.values() if isinstance(v, str) and _ip(v)))
            # Nur Einträge mit genau EINER Adresse zählen. Blöcke mit mehreren Adressen sind
            # Einstellungen (z. B. eingetragene Server + „Rückgriff erlaubt: nein“) – deren
            # Schalter gilt nicht für den einzelnen Server.
            if len(addrs) == 1:
                flag = None
                for k, v in o.items():
                    kl = str(k).lower()
                    if any(w in kl for w in ("dot", "tls", "encrypt", "secure")):
                        f = _flag(v) if not isinstance(v, bool) else v
                        if f is not None:
                            flag = f
                    elif isinstance(v, str) and not _ip(v) and any(w in v.lower() for w in _DOT_WORDS):
                        flag = True
                if flag is not None:
                    for a in addrs:
                        out[a.lower()] = out.get(a.lower(), False) or flag
            for v in o.values():
                visit(v)
        elif isinstance(o, list):
            for v in o:
                visit(v)
        elif isinstance(o, str):  # z. B. „86.54.11.13 (verschlüsselt mit DoT)“
            m = re.match(r"^\s*([0-9a-fA-F:.]+)\s*(?:\((.*)\))?\s*$", o)
            if m and _ip(m.group(1)):
                a = m.group(1).lower()
                dot = any(w in (m.group(2) or "").lower() for w in _DOT_WORDS)
                if m.group(2) is not None or a not in out:
                    out[a] = out.get(a, False) or dot

    visit(obj)
    return out


def apply_dot_duplicates(result: dict) -> dict:
    """Bei aktivem DoT führt die Box eine eingetragene Adresse, die zugleich DoT-Server ist,
    zweimal in der Serverliste: einmal als normalen DNS-Server, einmal als DoT-Server.
    Die Box-Oberfläche zeigt sie dann als „verschlüsselt mit DoT“ – genauso hier."""
    if result.get("dot_enabled"):
        for srv in result["servers"]:
            if srv.get("count", 1) > 1 and srv.get("dot") is not True:
                srv["dot"] = True
                srv["dot_source"] = "doppelt gelistet"
    return result


DNS_STATE = {"best": "aktuell genutzt für Standardanfragen", "enabled": "",
             "1": "", "active": "", "disabled": "deaktiviert", "0": "deaktiviert",
             "unreachable": "nicht erreichbar", "failed": "gestört"}


def parse_dns(js: dict) -> dict:
    servers = []
    for e in js.get("servers") if isinstance(js.get("servers"), list) else []:
        if not isinstance(e, dict):
            continue
        addr = str(e.get("addr") or "").strip()
        ip = _ip(addr)
        if not addr:
            continue
        entry = {"addr": addr, "version": ip.version if ip else None,
                 "dot": _flag(e.get("dot")), "state": str(e.get("state") or "").strip(),
                 "domains": str(e.get("domains") or "").strip()}
        entry["best"] = entry["state"].lower() == "best"
        entry["count"] = 1
        same = next((x for x in servers if x["addr"].lower() == addr.lower()
                     and x["domains"] == entry["domains"]), None)
        if same:  # doppelte Einträge zusammenfassen (z. B. als DNS- und als DoT-Server)
            same["count"] += 1
            same["best"] = same["best"] or entry["best"]
            if entry["dot"] is not None:
                same["dot"] = bool(same["dot"]) or entry["dot"]
            continue
        servers.append(entry)
    fqdns = [x.strip() for x in re.split(r"[\s,;]+", str(js.get("dot_fqdns") or "")) if x.strip()]
    configured = [str(js.get(k) or "").strip() for k in ("v4_first", "v4_second", "v6_first", "v6_second")]
    return {
        "servers": servers,
        "dot_enabled": _flag(js.get("dot_enabled")),
        "dot_names": fqdns,
        "dot_strict": _flag(js.get("dot_strict")),
        "dot_fallback": _flag(js.get("dot_fallback")),
        "configured": [c for c in configured if c and c not in ("0.0.0.0", "::")],
    }


# Carrier-NAT und private Bereiche (RFC 6598, RFC 1918)
NON_PUBLIC_V4 = ("100.64.0.0/10", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")


def normalize_addresses(out: dict) -> dict:
    """Adressen nach ihrem tatsächlichen Typ einsortieren.

    Bei DS-Lite (z. B. Vodafone-Kabel) hat die Box keine eigene öffentliche IPv4-Adresse;
    TR-064 liefert in NewExternalIPAddress dann die IPv6-Adresse oder 0.0.0.0."""
    ip4 = _ip(out.get("ipv4"))
    if ip4 is not None and ip4.version == 6:
        out.setdefault("ipv6", "")
        if not out["ipv6"]:
            out["ipv6"] = str(ip4)
        ip4 = None
    if ip4 is not None and ip4.is_unspecified:
        ip4 = None
    out["ipv4"] = str(ip4) if ip4 else ""
    if ip4 is None:
        out["ipv4_mode"] = "none"          # vermutlich DS-Lite
    elif any(ip4 in ipaddress.ip_network(n) for n in NON_PUBLIC_V4):
        out["ipv4_mode"] = "cgnat"         # nur Adresse im Netz des Anbieters
    else:
        out["ipv4_mode"] = "public"
    dns = list(dict.fromkeys((out.get("dns4") or []) + (out.get("dns6") or [])))
    out["dns4"] = [d for d in dns if (_ip(d) and _ip(d).version == 4)]
    out["dns6"] = [d for d in dns if (_ip(d) and _ip(d).version == 6)]
    return out


def _series(v) -> list:
    """„54,53,53,…“ -> [54.0, 53.0, …] (erster Wert = aktuellster)."""
    if v in (None, "", "er"):
        return []
    out = []
    for x in str(v).split(","):
        f = _float(x)
        if f is not None:
            out.append(f)
    return out


def _pick(d: dict, *keys, default=""):
    for k in keys:
        if d.get(k) not in (None, ""):
            return d[k]
    return default


BANDS = {"2400": "2,4 GHz", "2.4": "2,4 GHz", "2,4": "2,4 GHz", "5000": "5 GHz", "5": "5 GHz",
         "6000": "6 GHz", "6": "6 GHz"}


def _band_text(v):
    v = str(v or "").strip().lower().replace("ghz", "").replace("mhz", "").strip()
    return BANDS.get(v)


def _item_band(d: dict):
    """Frequenzband aus einem Geräte-Eintrag, falls die Box es dort mitliefert."""
    for k, v in d.items():
        if ("band" in k.lower() or "frequency" in k.lower()) and _band_text(v):
            return _band_text(v)
    return None


def _wlan_device(d: dict, band, ssid) -> dict:
    return {
        "signal": _int(_pick(d, "X_AVM-DE_SignalStrength", "SignalStrength"), None),
        "wlan_speed": _int(_pick(d, "X_AVM-DE_Speed", "Speed"), None),
        "standard": _pick(d, "X_AVM-DE_Standard", "Standard", "X_AVM-DE_AssociatedDeviceStandard"),
        "band": band or "", "ssid": ssid,
        "channel_width": _pick(d, "X_AVM-DE_ChannelWidth", "ChannelWidth"),
    }


def _wlan_band(info: dict, idx: int) -> str:
    for k, v in info.items():
        if "FrequencyBand" in k and _band_text(v):   # „unknown“ z. B. beim Gastzugang
            return _band_text(v)
    ch = _int(info.get("NewChannel"))
    if ch:
        return "2,4 GHz" if ch <= 14 else "5 GHz"
    return {1: "2,4 GHz", 2: "5 GHz"}.get(idx, "")


# Zielfeld -> mögliche Schlüssel im JSON (in absteigender Priorität). Ältere
# FRITZ!OS-Versionen nennen die Modulation „type“ und haben zusätzlich „channel“.
DOCSIS_FIELDS = {
    "id": ("channelID", "channelId", "channel"),
    "freq": ("frequency",),
    "power": ("powerLevel",),
    "modulation": ("modulation", "type"),
    "mse": ("mse",), "mer": ("mer",), "latency": ("latency",),
    "corr": ("corrErrors",), "noncorr": ("nonCorrErrors",),
    "multiplex": ("multiplex",), "fft": ("fft",), "plc": ("plc",),
}


def parse_docsis(data: dict) -> dict:
    out = {"ds": [], "us": []}
    for key, direction in (("channelDs", "ds"), ("channelUs", "us")):
        block = data.get(key) or {}
        groups = block.items() if isinstance(block, dict) else [("docsis30", block)]
        for ver_key, channels in groups:
            if not isinstance(channels, list):
                continue
            version = "3.1" if "31" in ver_key else "3.0"
            for ch in channels:
                if not isinstance(ch, dict):
                    continue
                n = {"version": version}
                used = set()
                for target, keys in DOCSIS_FIELDS.items():
                    for k in keys:
                        if ch.get(k) not in (None, ""):
                            n[target] = ch[k]
                            used.add(k)
                            break
                n["extra"] = {k: v for k, v in ch.items() if k not in used}
                for f in ("power", "mse", "mer", "latency"):
                    if f in n:
                        n[f] = _float(n[f])
                for f in ("corr", "noncorr"):
                    if f in n:
                        n[f] = _int(n[f])
                if "freq" in n:
                    n["freq_mhz"] = _freq_mhz(n["freq"])
                if isinstance(n.get("modulation"), str) and re.fullmatch(r"\d+K", n["modulation"]):
                    n["modulation"] = f"{int(n['modulation'][:-1]) * 1024}QAM"
                out[direction].append(n)
        out[direction].sort(key=lambda c: (c.get("freq_mhz") or 0, str(c.get("id"))))
    return out


def _freq_mhz(v):
    f = _float(v)
    if f is None:
        return None
    if f > 1e5:  # Hz
        return f / 1e6
    return f


LOG_GROUPS = {
    "sys": "System", "net": "Internet", "fon": "Telefonie", "wlan": "WLAN",
    "usb": "USB", "lan": "Netzwerk", "dect": "DECT", "smart": "Smart Home",
}


def _parse_dt(date: str, tm: str):
    for fmt in ("%d.%m.%y %H:%M:%S", "%d.%m.%Y %H:%M:%S", "%d.%m.%y %H:%M"):
        try:
            return datetime.strptime(f"{date} {tm}".strip(), fmt)
        except ValueError:
            continue
    return None


def parse_log(data) -> list[dict]:
    entries = data.get("log") if isinstance(data, dict) else data
    if isinstance(entries, dict):
        entries = entries.get("log") or entries.get("entries") or list(entries.values())
    out = []
    for e in entries or []:
        if isinstance(e, dict):
            date, tm, msg = e.get("date", ""), e.get("time", ""), e.get("msg") or e.get("text", "")
            group, code = e.get("group", ""), e.get("id", e.get("code", ""))
        elif isinstance(e, (list, tuple)) and len(e) >= 3:
            date, tm, msg = e[0], e[1], e[2]
            code = e[3] if len(e) > 3 else ""
            group = e[4] if len(e) > 4 else ""
        else:
            continue
        group = str(group or "")
        out.append({"dt": _parse_dt(str(date), str(tm)), "date": str(date), "time": str(tm),
                    "text": str(msg), "group": group,
                    "category": LOG_GROUPS.get(group, group.capitalize() or "System"),
                    "code": str(code)})
    return out


def parse_log_xml(xml_text: str) -> list[dict]:
    """<DeviceLog><Event><id/><group/><date/><time/><msg/></Event>…</DeviceLog>"""
    root = ET.fromstring(xml_text)
    out = []
    for ev in root.iter():
        if _tag(ev) != "Event":
            continue
        f = {_tag(c): (c.text or "").strip() for c in ev}
        group = f.get("group", "")
        out.append({"dt": _parse_dt(f.get("date", ""), f.get("time", "")), "date": f.get("date", ""),
                    "time": f.get("time", ""), "text": f.get("msg", ""), "group": group,
                    "category": LOG_GROUPS.get(group, group.capitalize() or guess_category(f.get("msg", ""))),
                    "code": f.get("id", "")})
    return out


_LOG_LINE = re.compile(r"^(\d{2}\.\d{2}\.\d{2,4})\s+(\d{2}:\d{2}(?::\d{2})?)\s+(.*)$")


def parse_plain_log(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        m = _LOG_LINE.match(line.strip())
        if not m:
            if out and line.strip():
                out[-1]["text"] += " " + line.strip()
            continue
        date, tm, msg = m.groups()
        out.append({"dt": _parse_dt(date, tm), "date": date, "time": tm, "text": msg,
                    "group": "", "category": guess_category(msg), "code": ""})
    return out


def guess_category(msg: str) -> str:
    m = msg.lower()
    if any(w in m for w in ("wlan", "wi-fi", "wifi")):
        return "WLAN"
    if any(w in m for w in ("internet", "docsis", "kabel", "ipv6", "ipv4", "dns", "pppoe", "cable")):
        return "Internet"
    if any(w in m for w in ("telefon", "anruf", "rufnummer", "sip", "dect")):
        return "Telefonie"
    if "usb" in m:
        return "USB"
    return "System"


STORAGE_TYPES = {"internal_storage": "FRITZ!Box", "usb_storage": "USB-Speicher",
                 "usb": "USB-Speicher", "online_storage": "Online-Speicher",
                 "webdav": "Online-Speicher"}

# Mögliche REST-Pfade des Onlinezählers ab FRITZ!OS 8.25 (nicht dokumentiert).
REST_USAGE_PATHS = ["generic/netcnt", "generic/netCnt", "generic/inetstat",
                    "generic/onlinecounter", "monitor/counter", "netcnt"]

PERIODS = [
    ("Today", "Heute"), ("Yesterday", "Gestern"), ("ThisWeek", "Aktuelle Woche"),
    ("ThisMonth", "Aktueller Monat"), ("LastMonth", "Vormonat"),
]


def _bytes(d: dict, name: str):
    hi, lo = d.get(f"{name}High"), d.get(f"{name}Low")
    if hi is not None or lo is not None:
        return _int(hi) * 2**32 + _int(lo)
    return None


def _is_period(d) -> bool:
    keys = [str(x).lower() for x in d]
    return any(k.startswith("bytessent") for k in keys) or (
        any("sent" in k or k in ("tx", "upload") for k in keys)
        and any("rec" in k or k in ("rx", "download") for k in keys))


def _find_periods(obj, found: dict):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, dict) and _is_period(v):
                found.setdefault(k, v)
            else:
                _find_periods(v, found)
    elif isinstance(obj, list):
        for v in obj:
            _find_periods(v, found)


def parse_netcnt(data) -> dict:
    found: dict = {}
    _find_periods(data, found)
    rows = []
    labels = {k.lower(): label for k, label in PERIODS}
    rank = {k.lower(): i for i, (k, _) in enumerate(PERIODS)}
    keys = sorted(found, key=lambda k: rank.get(k.lower(), 99))
    order = [(k, labels.get(k.lower(), k)) for k in keys]
    for key, label in order:
        d = found[key]
        rx, tx = _bytes(d, "BytesReceived"), _bytes(d, "BytesSent")
        if rx is None and tx is None:  # anderes Format: erstes passendes Zahlenfeld
            for k, v in d.items():
                kl = k.lower()
                if rx is None and ("rec" in kl or kl in ("rx", "download")):
                    rx = _int(v, None)
                if tx is None and ("sent" in kl or kl in ("tx", "upload")):
                    tx = _int(v, None)
        online = None
        for k, v in d.items():
            if "time" in k.lower():
                online = v
        conns = None
        for k, v in d.items():
            if "conn" in k.lower():
                conns = _int(v, None)
        rows.append({"key": key, "label": label, "rx": rx or 0, "tx": tx or 0,
                     "online": online, "connections": conns})
    return {"periods": rows}
