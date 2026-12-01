"""Nanoleaf über die lokale OpenAPI (HTTP, Port 16021) – ohne zusätzliche Pakete.

Unterstützt: Light Panels (Aurora), Canvas, Shapes, Elements, Lines sowie
Essentials mit Matter über WLAN (Firmware 3.0.10+). Nicht: reine Thread-
Essentials, Skylight, Remote.

Koppeln: Den Einschaltknopf am Controller 5–7 Sekunden halten, bis die LEDs
blinken – dann vergibt das Gerät 30 Sekunden lang ein Token (POST /api/v1/new).
Bei Geräten ohne Knopf startet man das Koppeln in der Nanoleaf-App.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

from .backend import Light, log

PORT = 16021
CT_RANGE = (1200, 6500)     # Fallback, falls das Gerät keinen Bereich meldet

MODELS = {"NL22": "Light Panels", "NL29": "Canvas", "NL42": "Shapes Hexagons",
          "NL47": "Shapes Triangles", "NL48": "Shapes Mini Triangles", "NL52": "Elements",
          "NL59": "Lines", "NL45": "Essentials Bulb", "NL55": "Essentials Lightstrip"}


def _url(ip: str, path: str) -> str:
    host = f"[{ip}]" if ":" in ip and not ip.startswith("[") else ip
    return f"http://{host}:{PORT}/api/v1/{path}"


def _call(method: str, url: str, body: dict | None = None, timeout: float = 5.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw) if raw else None


def pair(ip: str) -> str:
    """Token holen. Das Gerät muss im Kopplungsmodus sein (Knopf 5–7 s halten)."""
    try:
        res = _call("POST", _url(ip.strip(), "new"), timeout=6)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise RuntimeError("Das Gerät ist nicht im Kopplungsmodus. Den Einschaltknopf am "
                               "Controller 5–7 Sekunden halten, bis die LEDs blinken, und dann "
                               "innerhalb von 30 Sekunden „Koppeln“ drücken.") from exc
        raise RuntimeError(f"Fehler {exc.code} beim Koppeln") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise RuntimeError(f"Keine Verbindung zu {ip}:{PORT}. Stimmt die IP-Adresse?") from exc
    token = (res or {}).get("auth_token")
    if not token:
        raise RuntimeError("Das Gerät hat kein Token geliefert")
    return token


def probe(ip: str, token: str, name: str = "") -> dict:
    """Gerät mit Token abfragen und für devices.json beschreiben."""
    ip, token = ip.strip(), token.strip()
    try:
        info = _call("GET", _url(ip, f"{token}/"))
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise RuntimeError("Das Token wird nicht (mehr) akzeptiert – bitte neu koppeln.") from exc
        raise RuntimeError(f"Fehler {exc.code} vom Gerät") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise RuntimeError(f"Keine Verbindung zu {ip}:{PORT}") from exc
    model = info.get("model", "")
    serial = (info.get("serialNo") or ip).replace(":", "")
    kind = MODELS.get(model, "Nanoleaf")
    return {"id": f"nanoleaf-{serial.lower()}", "vendor": "nanoleaf", "ip": ip, "key": token,
            "category": "dj", "model": f"{kind} ({model})" if model else kind,
            "name": name.strip() or info.get("name") or f"Nanoleaf {kind}"}


def find(timeout: float = 3.0) -> list[dict]:
    """Nanoleaf-Geräte per mDNS (_nanoleafapi._tcp) suchen – nur wenn zeroconf installiert ist."""
    try:
        from zeroconf import ServiceBrowser, Zeroconf
    except ImportError:
        return []
    found, lock = {}, threading.Lock()

    class Listener:
        def add_service(self, zc, type_, name):
            info = zc.get_service_info(type_, name, timeout=1500)
            if info and info.parsed_addresses():
                with lock:
                    found[name] = {"name": name.split("._")[0], "ip": info.parsed_addresses()[0]}

        def update_service(self, *_a):
            pass

        def remove_service(self, *_a):
            pass

    zc = Zeroconf()
    try:
        ServiceBrowser(zc, "_nanoleafapi._tcp.local.", Listener())
        threading.Event().wait(timeout)
    finally:
        zc.close()
    return list(found.values())


# --------------------------------------------------------------------------- #
# „Konto“: sammelt die gekoppelten Geräte
# --------------------------------------------------------------------------- #
class NanoleafAccount:
    vendor = "nanoleaf"

    def __init__(self, acc: dict):
        self.id = acc.get("id", "")

    def discover(self) -> list[dict]:
        from . import config
        return [dict(info, id=dev_id) for dev_id, info in config.load_devices().items()
                if info.get("account") == self.id]


# --------------------------------------------------------------------------- #
# Panels
# --------------------------------------------------------------------------- #
class NanoleafLight(Light):
    vendor = "nanoleaf"

    def __post_init__(self):
        self._ct = CT_RANGE
        super().__post_init__()

    @property
    def can_local(self) -> bool:
        return bool(self.ip and self.key)

    def _req(self, method, path, body=None):
        return _call(method, _url(self.ip, f"{self.key}/{path}"), body, timeout=4)

    def refresh(self):
        with self._io_lock:
            try:
                self._parse(self._req("GET", "") or {})
                self.state.online, self.state.transport = True, "lokal"
            except Exception as exc:  # noqa: BLE001
                log.info("%s nicht erreichbar: %s", self.name, exc)
                self.state.online, self.state.transport = False, ""
            return self.state

    def _parse(self, info: dict):
        st, s = self.state, info.get("state") or {}
        st.has_white = st.has_colour = True
        st.has_temp = "ct" in s
        st.on = bool((s.get("on") or {}).get("value"))
        st.brightness = max(1, int((s.get("brightness") or {}).get("value", st.brightness)))
        st.hue = int((s.get("hue") or {}).get("value", st.hue)) % 360
        st.sat = int((s.get("sat") or {}).get("value", st.sat))
        st.val = st.brightness
        ct = s.get("ct") or {}
        lo, hi = int(ct.get("min", CT_RANGE[0])), int(ct.get("max", CT_RANGE[1]))
        if hi <= 100 or hi <= lo:      # manche Firmware meldet max=100 – dann Standardbereich
            lo, hi = CT_RANGE
        self._ct = (lo, hi)
        if "value" in ct:
            st.temp = max(0, min(100, round((int(ct["value"]) - lo) * 100 / (hi - lo))))
        eff = info.get("effects") or {}
        self.effects = [e for e in eff.get("effectsList") or [] if isinstance(e, str)]
        mode = s.get("colorMode", "")
        if mode == "effect":
            st.mode, st.effect = "scene", eff.get("select", "")
        elif mode == "hs":
            st.mode = "colour"
        elif mode == "ct":
            st.mode = "white"

    def _send(self, cmd: dict):
        with self._io_lock:
            if not self.can_local:
                raise RuntimeError(f"{self.name}: nicht gekoppelt (IP oder Token fehlt)")
            body, effect = {}, None
            if "on" in cmd:
                body["on"] = {"value": bool(cmd["on"])}
            if cmd.get("on") is False:
                pass
            elif "effect" in cmd:
                effect = cmd["effect"]          # nach dem Einschalten setzen
            elif "colour" in cmd:
                h, s, v = cmd["colour"]
                body.update(hue={"value": int(h) % 360}, sat={"value": int(s)},
                            brightness={"value": max(1, int(v))})
            elif "temp" in cmd or cmd.get("mode") == "white" and self.state.mode != "white":
                lo, hi = self._ct
                body["ct"] = {"value": int(lo + (hi - lo) * cmd.get("temp", self.state.temp) / 100)}
            if "brightness" in cmd and "colour" not in cmd and cmd.get("on") is not False:
                body["brightness"] = {"value": max(1, int(cmd["brightness"]))}
            try:
                if body:
                    self._req("PUT", "state", body)
                if effect:
                    self._req("PUT", "effects", {"select": effect})
            except urllib.error.HTTPError as exc:
                raise RuntimeError(f"{self.name}: Fehler {exc.code} vom Gerät") from exc
            except (urllib.error.URLError, OSError) as exc:
                raise RuntimeError(f"{self.name}: nicht erreichbar") from exc
            self.state.online, self.state.transport = True, "lokal"
