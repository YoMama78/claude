"""Simulierte FRITZ!Box für Tests: TR-064 mit Digest-Auth (Port 49000) und
Weboberfläche mit PBKDF2-Login (Port 8080). Nur für Entwicklung."""
import hashlib, json, os, re, threading, time, urllib.parse

NETCNT_MODE = os.environ.get("MOCK_NETCNT", "old")  # old | html | rest | none
NETCNT_DELAY = float(os.environ.get("MOCK_NETCNT_DELAY", "0"))  # langsame Box simulieren
ACTIVE = {"n": 0, "max": 0}
LOCK = threading.Lock()
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USER, PW = "andy", "geheim"
REALM, NONCE = "F!Box SOAP-Auth", "4B0B4C5DDEADBEEF"
SALT1, SALT2, IT1, IT2 = "a1b2c3d4", "e5f6a7b8", 1000, 50
SID = "abcdef0123456789"

TR64DESC = """<?xml version="1.0"?><root xmlns="urn:dslforum-org:device-1-0"><device><serviceList>
%s</serviceList></device></root>"""
SERVICES = ["DeviceInfo:1", "Hosts:1", "WANCommonInterfaceConfig:1", "WANIPConnection:1",
            "WLANConfiguration:1", "WLANConfiguration:2", "WLANConfiguration:3"]
IGDDESC = """<?xml version="1.0"?><root xmlns="urn:schemas-upnp-org:device-1-0"><device><serviceList>
<service><serviceType>urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1</serviceType>
<controlURL>/igdupnp/control/WANCommonIFC1</controlURL></service></serviceList></device></root>"""

ACTIONS = {
    ("DeviceInfo", "GetInfo"): {"NewModelName": "FRITZ!Box 6591 Cable", "NewSoftwareVersion": "161.08.03",
                                "NewSerialNumber": "MOCK1", "NewUpTime": "500000", "NewHardwareVersion": "FRITZ!Box 6591 Cable"},
    ("DeviceInfo", "X_AVM-DE_GetDeviceLogPath"): {"NewDeviceLogPath": "/devicelog.lua?sid=x"},
    ("DeviceInfo", "GetDeviceLog"): {"NewDeviceLog": "11.12.26 14:00:01 Internetverbindung wurde erfolgreich hergestellt.\n11.12.26 13:58:44 WLAN-Gerät angemeldet."},
    ("WANCommonInterfaceConfig", "GetCommonLinkProperties"): {"NewWANAccessType": "X_AVM-DE_Cable",
        "NewLayer1UpstreamMaxBitRate": "50000000", "NewLayer1DownstreamMaxBitRate": "1000000000", "NewPhysicalLinkStatus": "Up"},
    ("WANIPConnection", "GetStatusInfo"): {"NewConnectionStatus": "Connected", "NewUptime": "4000", "NewLastConnectionError": "ERROR_NONE"},
    ("WANIPConnection", "GetExternalIPAddress"): {"NewExternalIPAddress": os.environ.get("MOCK_IPV4", "203.0.113.7")},
    ("WANIPConnection", "X_AVM_DE_GetExternalIPv6Address"): {"NewExternalIPv6Address": "2001:db8::1", "NewPrefixLength": "64"},
    ("WANIPConnection", "X_AVM_DE_GetIPv6Prefix"): {"NewIPv6Prefix": "2001:db8:1::", "NewPrefixLength": "56"},
    ("WANIPConnection", "X_AVM_DE_GetDNSServer"): {"NewIPv4DNSServer1": "1.1.1.1", "NewIPv4DNSServer2": "9.9.9.9"},
    ("Hosts", "X_AVM-DE_GetHostListPath"): {"NewX_AVM-DE_HostListPath": "/devicehostlist.lua?sid=x"},
    ("WLANConfiguration", "GetInfo"): {"NewEnable": "1", "NewStatus": "Up", "NewSSID": "Mock & <WLAN>", "NewChannel": "36", "NewStandard": "ax"},
    ("WLANConfiguration", "X_AVM-DE_GetWLANDeviceListPath"): {"NewX_AVM-DE_WLANDeviceListPath": "/wlandevicelist.lua?sid=x"},
    ("WANCommonInterfaceConfig", "GetAddonInfos"): {"NewByteSendRate": "125000", "NewByteReceiveRate": "6250000",
        "NewX_AVM_DE_TotalBytesSent64": "123456789", "NewX_AVM_DE_TotalBytesReceived64": "9876543210"},
}
HOSTS = """<?xml version="1.0"?><List><Item><Index>1</Index><IPAddress>192.168.178.20</IPAddress><MACAddress>AA:BB:CC:00:00:01</MACAddress><Active>1</Active><HostName>pc</HostName><InterfaceType>Ethernet</InterfaceType><X_AVM-DE_Port>2</X_AVM-DE_Port><X_AVM-DE_Speed>1000</X_AVM-DE_Speed><X_AVM-DE_WANAccess>granted</X_AVM-DE_WANAccess></Item>
<Item><Index>2</Index><IPAddress>192.168.178.50</IPAddress><MACAddress>aa:bb:cc:00:00:02</MACAddress><Active>1</Active><HostName>handy &amp; co</HostName><InterfaceType>802.11</InterfaceType><X_AVM-DE_Port>0</X_AVM-DE_Port><X_AVM-DE_Speed>0</X_AVM-DE_Speed></Item>
<Item><Index>3</Index><IPAddress>192.168.178.51</IPAddress><MACAddress>AA:BB:CC:00:00:03</MACAddress><Active>1</Active><HostName>laptop</HostName><InterfaceType>802.11</InterfaceType></Item>
<Item><Index>4</Index><IPAddress>192.168.179.21</IPAddress><MACAddress>AA:BB:CC:00:00:04</MACAddress><Active>1</Active><HostName>TAPO P110 Gast</HostName><InterfaceType>802.11</InterfaceType><X_AVM-DE_Guest>1</X_AVM-DE_Guest></Item></List>"""
WLANDEV = """<?xml version="1.0"?><List>""" + "".join(
    f"<Item><AssociatedDeviceMACAddress>{m}</AssociatedDeviceMACAddress><X_AVM-DE_SignalStrength>{s}</X_AVM-DE_SignalStrength><X_AVM-DE_Speed>{v}</X_AVM-DE_Speed><X_AVM-DE_ChannelWidth>{w}</X_AVM-DE_ChannelWidth></Item>"
    for m, s, v, w in (("AA:BB:CC:00:00:02", 67, 144, 20), ("AA:BB:CC:00:00:03", 81, 1201, 80), ("AA:BB:CC:00:00:04", 73, 1, 20))) + "</List>"
DOCINFO = {"pid": "docInfo", "data": {"channelUs": {"docsis30": [{"powerLevel": "43.5", "type": "64QAM", "channel": 1, "multiplex": "ATDMA", "channelID": 3, "frequency": "51.000"}],
    "docsis31": [{"powerLevel": "40.0", "type": "4K", "channel": 2, "channelID": 9, "frequency": "29.8 - 64.8"}]},
    "channelDs": {"docsis30": [{"type": "256QAM", "corrErrors": 12, "mse": "-37.6", "powerLevel": "5.4", "channel": 1, "nonCorrErrors": 0, "latency": 0.32, "channelID": 10, "frequency": "602.000"}],
    "docsis31": [{"powerLevel": "7.1", "type": "4K", "channel": 2, "channelID": 33, "plc": "758", "mer": "42", "frequency": "751 - 942", "nonCorrErrors": 3}]}}}
LOG = {"data": {"log": [{"date": "11.12.26", "time": "14:01:02", "msg": "Kabel-Verbindung neu synchronisiert.", "group": "net", "id": 10},
                         ["11.12.26", "13:00:00", "System gestartet", 5, "sys"]]}}
NETCNT = {"data": {"Today": {"BytesSentHigh": "0", "BytesSentLow": "1500000000", "BytesReceivedHigh": "3", "BytesReceivedLow": "100"},
                   "Yesterday": {"BytesSentHigh": "1", "BytesSentLow": "0", "BytesReceivedHigh": "10", "BytesReceivedLow": "0"}}}


def H(s):
    return hashlib.md5(s.encode()).hexdigest()


class TR64(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="text/xml", extra=None):
        b = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/tr64desc.xml":
            svc = "".join(f"<service><serviceType>urn:dslforum-org:service:{s}</serviceType><controlURL>/upnp/control/{s.split(':')[0].lower()}{s.split(':')[1]}</controlURL></service>" for s in SERVICES)
            return self._send(200, TR64DESC % svc)
        if self.path == "/igddesc.xml":
            return self._send(200, IGDDESC)
        if self.path.startswith("/devicehostlist.lua"):
            return self._send(200, HOSTS)
        if self.path.startswith("/devicelog.lua"):
            return self._send(200, '<?xml version="1.0"?><DeviceLog><Event><id>23</id><group>net</group><date>11.12.26</date><time>20:59:01</time><msg>Internetverbindung &amp; IPv6 hergestellt.</msg></Event><Event><id>501</id><group>wlan</group><date>11.12.26</date><time>20:10:00</time><msg>WLAN-Gerät angemeldet.</msg></Event></DeviceLog>')
        if self.path.startswith("/wlandevicelist.lua"):
            return self._send(200, WLANDEV)
        self._send(404, "")

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        st, action = self.headers["SOAPAction"].strip('"').split("#")
        igd = "igdupnp" in self.path
        if not igd:
            auth = self.headers.get("Authorization", "")
            if not auth.startswith("Digest"):
                return self._send(401, "", extra={"WWW-Authenticate": f'Digest realm="{REALM}", nonce="{NONCE}", algorithm=MD5, qop="auth"'})
            f = dict(re.findall(r'(\w+)="?([^",]*)"?', auth))
            ha1 = H(f"{f['username']}:{REALM}:{PW}")
            ha2 = H(f"POST:{f['uri']}")
            exp = H(f"{ha1}:{NONCE}:{f['nc']}:{f['cnonce']}:{f['qop']}:{ha2}")
            if f["username"] != USER or f["response"] != exp:
                return self._send(401, "", extra={"WWW-Authenticate": f'Digest realm="{REALM}", nonce="{NONCE}", algorithm=MD5, qop="auth"'})
        svc = st.split(":")[-2]
        res = ACTIONS.get((svc, action))
        if svc == "WLANConfiguration":  # wie echte Box: drei Funknetze, Geräteliste global
            n = int(st.split(":")[-1])
            nets = {1: ("Andys WLAN", "1", "2400"), 2: ("Andys WLAN", "36", "5000"),
                    3: ("FRITZ! Gastzugang", "1", "unknown")}
            members = {1: [("AA:BB:CC:00:00:02", "67", "144")], 2: [("AA:BB:CC:00:00:03", "81", "1201")],
                       3: [("AA:BB:CC:00:00:04", "73", "1")]}
            if action == "GetInfo":
                ssid, ch, band = nets[n]
                res = {"NewEnable": "1", "NewStatus": "Up", "NewSSID": ssid, "NewChannel": ch,
                       "NewStandard": "ax", "NewX_AVM-DE_FrequencyBand": band}
            elif action == "GetTotalAssociations":
                res = {"NewTotalAssociations": str(len(members[n]))}
            elif action == "GetGenericAssociatedDeviceInfo":
                i = int(re.search(r"<NewAssociatedDeviceIndex>(\d+)<", body).group(1))
                if i >= len(members[n]):
                    return self._send(500, "<s:Envelope><s:Body><s:Fault><detail><UPnPError><errorCode>713</errorCode><errorDescription>SpecifiedArrayIndexInvalid</errorDescription></UPnPError></detail></s:Fault></s:Body></s:Envelope>")
                mac, sig, spd = members[n][i]
                res = {"NewAssociatedDeviceMACAddress": mac, "NewAssociatedDeviceIPAddress": "",
                       "NewAssociatedDeviceAuthState": "1", "NewX_AVM-DE_SignalStrength": sig,
                       "NewX_AVM-DE_Speed": spd}
        if res is None:
            return self._send(500, "<s:Envelope><s:Body><s:Fault><detail><UPnPError><errorCode>401</errorCode><errorDescription>Invalid Action</errorDescription></UPnPError></detail></s:Fault></s:Body></s:Envelope>")
        inner = "".join(f"<{k}>{v.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')}</{k}>" for k, v in res.items())
        self._send(200, f'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body><u:{action}Response xmlns:u="{st}">{inner}</u:{action}Response></s:Body></s:Envelope>')


class Web(TR64):
    def do_GET(self):
        if self.path.startswith("/query.lua"):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
            if q.pop("sid", None) != SID:
                return self._send(403, "")
            vals = {"Today": (0, 1_500_000_000, 1, 300_000_000, 52_200, 1),
                    "ThisMonth": (5, 0, 40, 0, 950_000, 3)} if NETCNT_MODE == "query" else {}
            names = ["BytesSentHigh", "BytesSentLow", "BytesReceivedHigh", "BytesReceivedLow",
                     "PhyConnTimeOutgoing", "OutgoingCalls"]
            out = {}
            cpu = {"cpu:status/StatTemperature": "61,60,60,59,62,64,63,61,58,57,57,58",
                   "cpu:status/StatCPU": "12,8,30,22,9,7,15,11,10,6,5,9",
                   "cpu:status/StatCPUFrequency": "1500", "cpu:status/StatCurrentInterval": "300",
                   "cpu:status/StatRAMPhysFree": "31,32,30,31,33,32,31,30,31,32,31,30",
                   "cpu:status/StatRAMCacheUsed": "29,28,30,29,28,28,29,30,29,28,29,30",
                   "cpu:status/StatRAMStrictlyUsed": "40,40,40,40,39,40,40,40,40,40,40,40",
                   "ctlusb:settings/internalflash_enabled": "1"}
            for alias, path in list(q.items()):
                if path in cpu:
                    out[alias] = cpu[path]
                    q.pop(alias)
                elif path.startswith("dnsserver:status/dnsserver/list"):
                    # wie FRITZ!OS 8.25: Feld „dot“ leer, state enabled/best, doppelte Einträge
                    out[alias] = [{"_node": f"dnsserver{i}", "addr": a, "domains": "", "dot": "", "state": st}
                                  for i, (a, st) in enumerate((("2a09::", "enabled"), ("86.54.11.13", "enabled"),
                                                               ("45.11.45.11", "enabled"), ("86.54.11.13", "enabled"),
                                                               ("2a10:50c0::ad2:ff", "best"), ("94.140.14.14", "enabled"), ("192.0.2.53", "enabled")))]
                    q.pop(alias)
                elif path.startswith(("dnscfg:", "ipv6:settings/")):
                    out[alias] = {"dnscfg:settings/dns_over_tls_enabled": "1",
                                  "dnscfg:settings/dns_over_tls_fqdns": "noads.joindns4.eu,dns.adguard-dns.com,dot.sb",
                                  "dnscfg:settings/dns_over_tls_strict": "1",
                                  "dnscfg:settings/dns_over_tls_udp_fallback": "0",
                                  "dnscfg:settings/ipv4_firstdns": "1.1.1.1",
                                  "dnscfg:settings/ipv4_seconddns": "0.0.0.0",
                                  "ipv6:settings/first_dns": "2606:4700:4700::1111",
                                  "ipv6:settings/second_dns": ""}.get(path, "")
                    q.pop(alias)
                elif path.startswith("ctlusb:settings/storage-part/list"):
                    out[alias] = [{"name": "Interner Speicher", "type": "", "capacity": "512000000",
                                   "free": "400000000", "size": "", "usedspace": "", "used": "", "usable": ""}]
                    q.pop(alias)
            for alias, path in q.items():
                per, field = path.split("/")[1:3]
                v = vals.get(per)
                out[alias] = str(v[names.index(field)]) if v else ""
            return self._send(200, json.dumps(out), "application/json")
        if self.path.startswith("/api/v0/"):
            if self.headers.get("AUTHORIZATION") != f"AVM-SID {SID}":
                return self._send(401, "")
            if NETCNT_MODE == "rest" and self.path == "/api/v0/generic/inetstat":
                return self._send(200, json.dumps({"today": {"bytesReceived": 5_000_000_000, "bytesSent": 400_000_000},
                                                   "thisMonth": {"bytesReceived": 90_000_000_000, "bytesSent": 7_000_000_000}}), "application/json")
            return self._send(404, '{"error":"bad path"}', "application/json")
        if self.path.startswith("/login_sid.lua"):
            return self._send(200, f"<SessionInfo><SID>{'0'*16}</SID><Challenge>2${IT1}${SALT1}${IT2}${SALT2}</Challenge><BlockTime>0</BlockTime><Users><User last=\"1\">{USER}</User><User>admin</User></Users></SessionInfo>")
        self._send(404, "")

    def do_POST(self):
        form = dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode(), keep_blank_values=True))
        if self.path.startswith("/login_sid.lua"):
            h1 = hashlib.pbkdf2_hmac("sha256", PW.encode(), bytes.fromhex(SALT1), IT1)
            h2 = hashlib.pbkdf2_hmac("sha256", h1, bytes.fromhex(SALT2), IT2)
            ok = form.get("username") == USER and form.get("response") == f"{SALT2}${h2.hex()}"
            return self._send(200, f"<SessionInfo><SID>{SID if ok else '0'*16}</SID><Challenge>x</Challenge><BlockTime>0</BlockTime></SessionInfo>")
        if self.path == "/nas/api/data.lua":
            if form.get("sid") != SID:
                return self._send(200, json.dumps({"error": {"code": "5", "message": "no session"}}), "application/json")
            if form.get("path") == "/USB-Stick":
                return self._send(200, json.dumps({"diskInfo": {"used": 51_800_000_000, "total": 64_000_000_000, "free": 12_200_000_000}, "files": [], "directories": []}), "application/json")
            return self._send(200, json.dumps({"diskInfo": {"used": 120_000_000, "total": 450_000_000, "free": 330_000_000},
                "files": [], "directories": [{"path": "/FRITZ", "storageType": "internal_storage", "filename": "FRITZ"},
                                             {"path": "/USB-Stick", "storageType": "usb_storage", "filename": "USB-Stick"}]}), "application/json")
        if self.path == "/data.lua":
            if form.get("sid") != SID:
                return self._send(200, "<!DOCTYPE html><html>login</html>", "text/html")
            with LOCK:
                ACTIVE["n"] += 1
                ACTIVE["max"] = max(ACTIVE["max"], ACTIVE["n"])
            try:
                if form.get("page") == "netCnt" and NETCNT_DELAY:
                    time.sleep(NETCNT_DELAY)
                elif form.get("page") != "netCnt":
                    time.sleep(0.3)
            finally:
                with LOCK:
                    ACTIVE["n"] -= 1
            if form.get("page") == "maxpar":
                return self._send(200, json.dumps({"max": ACTIVE["max"]}), "application/json")
            if form.get("page") == "netCnt" and NETCNT_MODE != "old":
                return self._send(200, "", "text/html")  # wie FRITZ!OS 8.25
            if form.get("page") == "netMoni":  # angenommenes Format, nur zum Testen
                return self._send(200, json.dumps({"data": {"dns": ["2a09::", "45.11.45.11",
                    "86.54.11.13 (verschlüsselt mit DoT)", "2a10:50c0::ad2:ff (aktuell genutzt für Standardanfragen - verschlüsselt mit DoT)",
                    "94.140.14.14 (verschlüsselt mit DoT)"]}}), "application/json")
            page = {"docInfo": DOCINFO, "log": LOG, "netCnt": NETCNT}.get(form.get("page"))
            return self._send(200, json.dumps(page or {"data": {}}), "application/json")
        self._send(404, "")


if __name__ == "__main__":
    for port, h in ((49000, TR64), (8080, Web)):
        srv = ThreadingHTTPServer(("127.0.0.1", port), h)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("mock läuft", flush=True)
    threading.Event().wait()
